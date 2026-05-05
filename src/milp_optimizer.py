"""MILP optimizer — path-based routing optimization using OR-Tools.

Models the path selection problem as a linear program:
  min  sum(cost_p * flow_p)
  s.t. sum(flow_p for p in paths(od)) = demand_od   for each OD
       sum(flow_p for p using edge e) <= capacity_e  for each edge
       flow_p >= 0
"""

from ortools.linear_solver import pywraplp
import pandas as pd


def _parse_path(path_str: str) -> list[str]:
    """Parse 'A -> B -> C' back to ['A', 'B', 'C']."""
    return [n.strip() for n in path_str.split("->")]


def _path_uses_edges(path_str: str) -> list[tuple[str, str]]:
    """Return list of (from, to) edge tuples used by a path."""
    nodes = _parse_path(path_str)
    return [(nodes[i], nodes[i + 1]) for i in range(len(nodes) - 1)]


def solve_path_based_milp(
    candidate_paths_df: pd.DataFrame,
    od_df: pd.DataFrame,
    edges_df: pd.DataFrame,
    objective: str = "cost",
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Solve the path-based MILP routing optimization.

    Returns:
        od_result: DataFrame with OD-level allocation summary
        path_result: DataFrame with path-level flow allocation
        edge_util: DataFrame with edge utilization rates
    """
    if candidate_paths_df.empty:
        raise ValueError("No candidate paths provided")

    # Build mapping: od_id -> list of path_ids
    od_path_ids: dict[str, list[str]] = {}
    path_info: dict[tuple[str, str], dict] = {}
    for _, row in candidate_paths_df.iterrows():
        od_id = row["od_id"]
        path_id = row["path_id"]
        od_path_ids.setdefault(od_id, []).append(path_id)
        path_info[(od_id, path_id)] = {
            "path": row["path"],
            "total_cost": row["total_cost"],
            "total_travel_time": row["total_travel_time"],
        }

    # Build edge capacity map
    edge_capacity: dict[tuple[str, str], float] = {}
    for _, row in edges_df.iterrows():
        if row.get("enabled", 1) == 1:
            edge_capacity[(row["from_node"], row["to_node"])] = row.get("capacity", float("inf"))

    # Build edge -> list of (od_id, path_id) mapping
    edge_users: dict[tuple[str, str], list[tuple[str, str]]] = {}
    for (od_id, path_id), info in path_info.items():
        for edge in _path_uses_edges(info["path"]):
            edge_users.setdefault(edge, []).append((od_id, path_id))

    # Create solver
    solver = pywraplp.Solver.CreateSolver("GLOP")
    if not solver:
        raise RuntimeError("Failed to create OR-Tools solver (GLOP not available)")

    # Decision variables: continuous flow on each path
    flow_vars: dict[tuple[str, str], pywraplp.Variable] = {}
    for (od_id, path_id) in path_info:
        var = solver.NumVar(0, solver.infinity(), f"x_{od_id}_{path_id}")
        flow_vars[(od_id, path_id)] = var

    # Constraint 1: demand satisfaction
    od_demand = dict(zip(od_df["od_id"], od_df["demand"]))
    for od_id, pids in od_path_ids.items():
        solver.Add(
            sum(flow_vars[(od_id, pid)] for pid in pids) == od_demand.get(od_id, 0)
        )

    # Constraint 2: edge capacity
    for edge, users in edge_users.items():
        cap = edge_capacity.get(edge, float("inf"))
        if cap < float("inf"):
            solver.Add(
                sum(flow_vars[key] for key in users) <= cap
            )

    # Objective: minimize total cost
    weight_col = "total_cost" if objective == "cost" else "total_travel_time"
    solver.Minimize(
        sum(
            info[weight_col] * flow_vars[key]
            for key, info in path_info.items()
        )
    )

    status = solver.Solve()

    if status != pywraplp.Solver.OPTIMAL:
        raise RuntimeError(f"MILP did not find optimal solution, status={status}")

    # --- Extract results ---

    # Path-level results
    path_rows = []
    for (od_id, path_id), info in path_info.items():
        flow = flow_vars[(od_id, path_id)].solution_value()
        path_rows.append({
            "od_id": od_id,
            "path_id": path_id,
            "path": info["path"],
            "allocated_flow": round(flow, 4),
            "unit_cost": info["total_cost"],
            "total_cost": round(flow * info["total_cost"], 4),
        })
    path_result = pd.DataFrame(path_rows)

    # OD-level results
    od_rows = []
    for _, od_row in od_df.iterrows():
        od_id = od_row["od_id"]
        allocated = path_result[path_result["od_id"] == od_id]["allocated_flow"].sum()
        od_rows.append({
            "od_id": od_id,
            "origin": od_row["origin"],
            "destination": od_row["destination"],
            "demand": od_row["demand"],
            "allocated_demand": round(allocated, 4),
            "status": "fulfilled" if abs(allocated - od_row["demand"]) < 1e-6 else "partial",
        })
    od_result = pd.DataFrame(od_rows)

    # Edge utilization
    edge_rows = []
    for edge, cap in edge_capacity.items():
        used = sum(
            flow_vars[key].solution_value()
            for key in edge_users.get(edge, [])
        )
        edge_rows.append({
            "from_node": edge[0],
            "to_node": edge[1],
            "capacity": cap,
            "used_capacity": round(used, 4),
            "utilization_rate": round(used / cap, 4) if cap > 0 else 0,
        })
    edge_util = pd.DataFrame(edge_rows)

    return od_result, path_result, edge_util
