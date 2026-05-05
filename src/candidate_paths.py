"""Candidate path generation — K shortest simple paths with constraint support."""

import networkx as nx
import pandas as pd

# 为每个 OD 生成 K 条候选路径，用于后续 MILP 选路
def generate_k_candidate_paths(
    # 输入参数
    graph: nx.DiGraph,
    origin: str,
    destination: str,
    # k 条候选路径
    k: int = 3,

    # 权重函数，默认 travel_time
    weight: str = "travel_time",
    # 最大跳数
    max_hops: int | None = None,
    # 最大总时间
    max_total_time: float | None = None,
    # 禁止经过的节点
    forbidden_nodes: list[str] | None = None,
    # 禁止经过的边
    forbidden_edges: list[tuple[str, str]] | None = None,
) -> list[dict]:
    """Generate up to K candidate paths from origin to destination.

    Uses Yen's algorithm via networkx.shortest_simple_paths.
    Supports hop limit, time limit, forbidden nodes/edges filtering.
    """
    # Build a subgraph excluding forbidden nodes and edges
    sub = graph.copy()
    # 移除禁止经过的节点和边
    if forbidden_nodes:
        sub.remove_nodes_from(forbidden_nodes)
        # 移除禁止经过的边
    if forbidden_edges:
        sub.remove_edges_from(forbidden_edges)

    if origin not in sub or destination not in sub:
        return []

    candidates = []
    path_id = 0
    for path in nx.shortest_simple_paths(sub, origin, destination, weight=weight):
        # Hop constraint
        if max_hops is not None and len(path) - 1 > max_hops:
            continue

        # Compute metrics
        hop_count = len(path) - 1
        total_time = 0.0
        total_cost = 0.0
        for i in range(len(path) - 1):
            edge_data = sub[path[i]][path[i + 1]]
            total_time += edge_data.get("travel_time", 0)
            total_cost += edge_data.get("cost", 0)

        # Time constraint
        if max_total_time is not None and total_time > max_total_time:
            continue

        path_id += 1
        candidates.append({
            "path_id": f"P{path_id}",
            "path": path,
            "hop_count": hop_count,
            "total_travel_time": total_time,
            "total_cost": total_cost,
        })

        if len(candidates) >= k:
            break

    return candidates


def batch_generate_candidate_paths(
    graph: nx.DiGraph,
    od_df: pd.DataFrame,
    k: int = 3,
    weight: str = "travel_time",
    max_hops: int | None = None,
    max_total_time: float | None = None,
    forbidden_nodes: list[str] | None = None,
    forbidden_edges: list[tuple[str, str]] | None = None,
    # 输入参数
) -> pd.DataFrame:
    """Generate candidate paths for all OD pairs.

    Returns a DataFrame with one row per candidate path.
    """
    all_results = []
    for _, row in od_df.iterrows():
        od_id = row["od_id"]
        origin = row["origin"]
        dest = row["destination"]

        # Per-OD overrides (extension point for SLA/product-type constraints)
        od_max_time = row.get("sla_time", max_total_time)

        paths = generate_k_candidate_paths(
            graph, origin, dest, k=k, weight=weight,
            max_hops=max_hops,
            max_total_time=od_max_time,
            forbidden_nodes=forbidden_nodes,
            forbidden_edges=forbidden_edges,
        )
        for p in paths:
            all_results.append({
                "od_id": od_id,
                "origin": origin,
                "destination": dest,
                "path_id": p["path_id"],
                "path": " -> ".join(p["path"]),
                "hop_count": p["hop_count"],
                "total_travel_time": p["total_travel_time"],
                "total_cost": p["total_cost"],
            })

    return pd.DataFrame(all_results)
