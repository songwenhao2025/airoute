"""MILP optimizer — path-based routing optimization using OR-Tools.

Models the path selection problem:
  min  sum(cost_p * x_p) + alpha * sum(fixed_cost_e * y_e)
  s.t. sum(x_p for p in paths(od)) = demand_od         (demand satisfaction)
       sum(x_p for p using edge e) <= capacity_e        (edge capacity)
       sum(x_p for p using node v) <= transfer_cap_v    (node capacity, optional)
       flow_on_edge_e <= big_m * y_e                    (edge opening logic)
       flow_on_edge_e >= min_load_e * y_e               (min load, optional)
       x_p >= 0, y_e in {0,1}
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


def _path_internal_nodes(path_str: str) -> list[str]:
    """Return intermediate (transit) nodes on a path, excluding origin and destination."""
    nodes = _parse_path(path_str)
    return nodes[1:-1] if len(nodes) > 2 else []


def solve_path_based_milp(
    candidate_paths_df: pd.DataFrame,
    od_df: pd.DataFrame,
    edges_df: pd.DataFrame,
    nodes_df: pd.DataFrame,
    objective: str = "total_cost",
    enable_fixed_cost: bool = False,
    enable_min_load: bool = False,
    enable_node_capacity: bool = False,
    allow_partial_fulfillment: bool = False,
    big_m: float = 100000,
    weights: dict | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame,
           pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Solve the path-based MILP routing optimization.

    Returns:
        od_result:       OD-level allocation summary
        path_result:     Path-level flow allocation
        edge_util:       Edge utilization rates
        node_util:       Node utilization rates
        opened_lines:    Which edges are opened
        infeasible_od:   Reasons why ODs could not be served
    """
    weights = weights or {}
    infeasible_rows = []

    if candidate_paths_df.empty:
        # All ODs are infeasible due to no candidate paths
        for _, od_row in od_df.iterrows():
            infeasible_rows.append({
                "od_id": od_row["od_id"],
                "infeasible_reason": "no_candidate_paths",
                "detail": "No feasible candidate paths found after filtering",
            })
        return _empty_results(od_df, edges_df, nodes_df, pd.DataFrame(infeasible_rows))

    # --- Build index structures ---
    # od_id -> list of path_ids
    od_path_ids: dict[str, list[str]] = {}
    # (od_id, path_id) -> info dict
    path_info: dict[tuple[str, str], dict] = {}
    for _, row in candidate_paths_df.iterrows():
        od_id = row["od_id"]
        path_id = row["path_id"]
        od_path_ids.setdefault(od_id, []).append(path_id)
        path_info[(od_id, path_id)] = {
            "path": row["path"],
            "total_cost_all_in": row.get("total_cost_all_in", row.get("total_cost", 0)),
            "total_time": row.get("total_time", 0),
        }

    # Edge capacity map (from original edges)
    edge_capacity: dict[tuple[str, str], float] = {}
    edge_fixed_cost: dict[tuple[str, str], float] = {}
    edge_min_load: dict[tuple[str, str], float] = {}
    edge_arc_id: dict[tuple[str, str], str] = {}
    for _, row in edges_df.iterrows():
        if row.get("enabled", 1) == 1:
            key = (row["from_node"], row["to_node"])
            edge_capacity[key] = row.get("capacity", float("inf"))
            edge_fixed_cost[key] = row.get("fixed_cost", 0)
            edge_min_load[key] = row.get("min_load", 0)
            edge_arc_id[key] = row.get("arc_id", f"{row['from_node']}->{row['to_node']}")

    # Node transfer capacity map
    node_capacity: dict[str, float] = {}
    if enable_node_capacity:
        enabled_nodes = nodes_df[nodes_df["enabled"] == 1]
        for _, row in enabled_nodes.iterrows():
            cap = row.get("transfer_capacity")
            if cap is not None and pd.notna(cap) and cap > 0:
                node_capacity[row["node_id"]] = float(cap)

    # Build edge -> list of (od_id, path_id) mapping
    edge_users: dict[tuple[str, str], list[tuple[str, str]]] = {}
    for (od_id, path_id), info in path_info.items():
        for edge in _path_uses_edges(info["path"]):
            edge_users.setdefault(edge, []).append((od_id, path_id))

    # Build node -> list of (od_id, path_id) mapping (internal nodes only)
    node_users: dict[str, list[tuple[str, str]]] = {}
    if enable_node_capacity and node_capacity:
        for (od_id, path_id), info in path_info.items():
            for node in _path_internal_nodes(info["path"]):
                node_users.setdefault(node, []).append((od_id, path_id))

    # --- Create solver ---
    use_milp = enable_fixed_cost
    solver_name = "CBC" if use_milp else "GLOP"
    solver = pywraplp.Solver.CreateSolver(solver_name)
    if not solver:
        # Fallback: try CBC if MILP needed, otherwise GLOP
        if use_milp:
            solver = pywraplp.Solver.CreateSolver("GLOP")
            if not solver:
                raise RuntimeError("Failed to create OR-Tools solver (CBC and GLOP unavailable)")
        else:
            raise RuntimeError("Failed to create OR-Tools solver")

    # --- Decision variables ---
    # Variable 1: flow on each path (continuous >= 0)
    flow_vars: dict[tuple[str, str], pywraplp.Variable] = {}
    for (od_id, path_id) in path_info:
        var = solver.NumVar(0, solver.infinity(), f"x_{od_id}_{path_id}")
        flow_vars[(od_id, path_id)] = var

    # Variable 2: edge opening (binary) — only if fixed cost enabled
    edge_open_vars: dict[tuple[str, str], pywraplp.Variable] = {}
    if enable_fixed_cost:
        for edge in edge_capacity:
            var = solver.BoolVar(f"y_{edge[0]}_{edge[1]}")
            edge_open_vars[edge] = var

    # Variable 3: unserved demand (continuous >= 0) — only if partial fulfillment allowed
    unserved_vars: dict[str, pywraplp.Variable] = {}
    if allow_partial_fulfillment:
        for od_id in od_path_ids:
            var = solver.NumVar(0, solver.infinity(), f"unserved_{od_id}")
            unserved_vars[od_id] = var

    # --- Constraint 1: OD demand satisfaction ---
    od_demand = dict(zip(od_df["od_id"], od_df["demand"]))
    for od_id, pids in od_path_ids.items():
        demand = od_demand.get(od_id, 0)
        if allow_partial_fulfillment:
            solver.Add(
                sum(flow_vars[(od_id, pid)] for pid in pids)
                + unserved_vars[od_id] == demand
            )
        else:
            solver.Add(
                sum(flow_vars[(od_id, pid)] for pid in pids) == demand
            )

    # --- Constraint 2: Edge capacity ---
    for edge, users in edge_users.items():
        cap = edge_capacity.get(edge, float("inf"))
        if cap < float("inf"):
            solver.Add(sum(flow_vars[key] for key in users) <= cap)

    # --- Constraint 3: Node capacity (internal nodes only) ---
    if enable_node_capacity and node_capacity:
        for node, cap in node_capacity.items():
            users = node_users.get(node, [])
            if users:
                solver.Add(sum(flow_vars[key] for key in users) <= cap)

    # --- Constraint 4: Edge opening logic (flow <= big_m * y_e) ---
    if enable_fixed_cost:
        for edge, users in edge_users.items():
            if edge in edge_open_vars:
                solver.Add(
                    sum(flow_vars[key] for key in users)
                    <= big_m * edge_open_vars[edge]
                )

    # --- Constraint 5: Minimum load (flow >= min_load * y_e) ---
    if enable_min_load and enable_fixed_cost:
        for edge, users in edge_users.items():
            ml = edge_min_load.get(edge, 0)
            if ml > 0 and edge in edge_open_vars:
                solver.Add(
                    sum(flow_vars[key] for key in users)
                    >= ml * edge_open_vars[edge]
                )

    # --- Objective ---
    cost_weight = weights.get("transport_cost_weight", 1.0)
    fixed_weight = weights.get("fixed_cost_weight", 1.0)

    obj_terms = []
    # Transport cost
    for (od_id, path_id), info in path_info.items():
        obj_terms.append(
            cost_weight * info["total_cost_all_in"] * flow_vars[(od_id, path_id)]
        )
    # Fixed cost
    if enable_fixed_cost:
        for edge, var in edge_open_vars.items():
            fc = edge_fixed_cost.get(edge, 0)
            if fc > 0:
                obj_terms.append(fixed_weight * fc * var)
    # Unserved demand penalty
    if allow_partial_fulfillment:
        penalty = weights.get("sla_penalty_weight", 1000.0)
        for od_id, var in unserved_vars.items():
            obj_terms.append(penalty * var)

    solver.Minimize(sum(obj_terms))

    # --- Solve ---
    status = solver.Solve()

    # --- Extract results ---
    if status not in (pywraplp.Solver.OPTIMAL, pywraplp.Solver.FEASIBLE):
        # Infeasible or error — report all ODs with candidate paths as infeasible
        for od_id in od_path_ids:
            infeasible_rows.append({
                "od_id": od_id,
                "infeasible_reason": "optimization_infeasible",
                "detail": "MILP/LP solver could not find a feasible solution",
            })
        return _empty_results(od_df, edges_df, nodes_df, pd.DataFrame(infeasible_rows))

    # Path-level results
    path_rows = []
    for (od_id, path_id), info in path_info.items():
        flow = flow_vars[(od_id, path_id)].solution_value()
        path_rows.append({
            "od_id": od_id,
            "path_id": path_id,
            "path": info["path"],
            "allocated_flow": round(flow, 4),
            "unit_cost": info["total_cost_all_in"],
            "total_cost": round(flow * info["total_cost_all_in"], 4),
            "total_time": info["total_time"],
            "transship_count": len(_parse_path(info["path"])) - 2,
        })
    path_result = pd.DataFrame(path_rows)

    # OD-level results
    od_rows = []
    for _, od_row in od_df.iterrows():
        od_id = od_row["od_id"]
        demand = od_row["demand"]
        od_paths = path_result[path_result["od_id"] == od_id]
        allocated = od_paths["allocated_flow"].sum()
        unserved = round(demand - allocated, 4)

        # Weighted average cost and time
        total_flow_allocated = od_paths["allocated_flow"].sum()
        if total_flow_allocated > 1e-6:
            avg_cost = round(
                (od_paths["allocated_flow"] * od_paths["unit_cost"]).sum() / total_flow_allocated, 4
            )
            avg_time = round(
                (od_paths["allocated_flow"] * od_paths["total_time"]).sum() / total_flow_allocated, 4
            )
        else:
            avg_cost = 0.0
            avg_time = 0.0

        if abs(unserved) < 1e-6:
            status_str = "full_allocated"
        elif allocated > 1e-6:
            status_str = "partial"
        else:
            status_str = "infeasible"

        od_rows.append({
            "od_id": od_id,
            "origin": od_row["origin"],
            "destination": od_row["destination"],
            "demand": demand,
            "allocated_demand": round(allocated, 4),
            "unserved_demand": max(unserved, 0),
            "average_cost": avg_cost,
            "average_time": avg_time,
            "status": status_str,
        })

        if status_str == "infeasible":
            infeasible_rows.append({
                "od_id": od_id,
                "infeasible_reason": "no_feasible_allocation",
                "detail": f"Demand={demand}, but solver allocated 0 flow",
            })

    od_result = pd.DataFrame(od_rows)

    # Check ODs that had no candidate paths at all
    ods_with_candidates = set(od_path_ids.keys())
    all_od_ids = set(od_df["od_id"])
    for od_id in all_od_ids - ods_with_candidates:
        od_row = od_df[od_df["od_id"] == od_id].iloc[0]
        infeasible_rows.append({
            "od_id": od_id,
            "infeasible_reason": "no_candidate_paths",
            "detail": f"No feasible candidate paths found for {od_row['origin']}->{od_row['destination']}",
        })

    # Edge utilization
    edge_rows = []
    for edge, cap in edge_capacity.items():
        used = sum(
            flow_vars[key].solution_value()
            for key in edge_users.get(edge, [])
        )
        opened = False
        if enable_fixed_cost and edge in edge_open_vars:
            opened = edge_open_vars[edge].solution_value() > 0.5
        else:
            opened = used > 1e-6

        edge_rows.append({
            "arc_id": edge_arc_id.get(edge, f"{edge[0]}->{edge[1]}"),
            "from_node": edge[0],
            "to_node": edge[1],
            "capacity": cap,
            "used_capacity": round(used, 4),
            "utilization_rate": round(used / cap, 4) if cap > 0 and cap < float("inf") else 0,
            "opened": int(opened),
        })
    edge_util = pd.DataFrame(edge_rows)

    # Node utilization
    node_rows = []
    for _, nrow in nodes_df[nodes_df["enabled"] == 1].iterrows():
        nid = nrow["node_id"]
        cap = node_capacity.get(nid, 0)
        used = sum(
            flow_vars[key].solution_value()
            for key in node_users.get(nid, [])
        )
        node_rows.append({
            "node_id": nid,
            "transfer_capacity": cap if cap > 0 else 0,
            "used_transfer": round(used, 4),
            "utilization_rate": round(used / cap, 4) if cap > 0 else 0,
        })
    node_util = pd.DataFrame(node_rows)

    # Opened lines
    opened_rows = []
    for _, erow in edge_util.iterrows():
        opened_rows.append({
            "arc_id": erow["arc_id"],
            "opened": erow["opened"],
            "fixed_cost": edge_fixed_cost.get((erow["from_node"], erow["to_node"]), 0),
            "total_flow": erow["used_capacity"],
        })
    opened_lines = pd.DataFrame(opened_rows)

    infeasible_od = pd.DataFrame(infeasible_rows)

    return od_result, path_result, edge_util, node_util, opened_lines, infeasible_od


def _empty_results(
    od_df: pd.DataFrame, edges_df: pd.DataFrame, nodes_df: pd.DataFrame,
    infeasible_od: pd.DataFrame,
) -> tuple:
    """Return empty result DataFrames when no candidate paths exist."""
    od_result = od_df[["od_id", "origin", "destination", "demand"]].copy()
    od_result["allocated_demand"] = 0.0
    od_result["unserved_demand"] = od_result["demand"]
    od_result["average_cost"] = 0.0
    od_result["average_time"] = 0.0
    od_result["status"] = "infeasible"

    path_result = pd.DataFrame(columns=[
        "od_id", "path_id", "path", "allocated_flow",
        "unit_cost", "total_cost", "total_time", "transship_count",
    ])

    edge_rows = []
    for _, row in edges_df[edges_df["enabled"] == 1].iterrows():
        edge_rows.append({
            "arc_id": row.get("arc_id", f"{row['from_node']}->{row['to_node']}"),
            "from_node": row["from_node"],
            "to_node": row["to_node"],
            "capacity": row.get("capacity", float("inf")),
            "used_capacity": 0,
            "utilization_rate": 0,
            "opened": 0,
        })
    edge_util = pd.DataFrame(edge_rows)

    node_rows = []
    for _, row in nodes_df[nodes_df["enabled"] == 1].iterrows():
        node_rows.append({
            "node_id": row["node_id"],
            "transfer_capacity": row.get("transfer_capacity", 0),
            "used_transfer": 0,
            "utilization_rate": 0,
        })
    node_util = pd.DataFrame(node_rows)
    opened_lines = edge_util[["arc_id", "opened", "total_flow"]].copy() if "total_flow" in edge_util.columns else pd.DataFrame(
        columns=["arc_id", "opened", "fixed_cost", "total_flow"]
    )

    return od_result, path_result, edge_util, node_util, opened_lines, infeasible_od
