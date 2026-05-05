"""Reachability module — connectivity checks, path finding, connectivity matrix."""

import networkx as nx
import pandas as pd

#Reachability checks
def is_reachable(graph: nx.DiGraph, origin: str, destination: str) -> bool:
    """Check if destination is reachable from origin."""
    if origin not in graph or destination not in graph:
        return False
    return nx.has_path(graph, origin, destination)

#路径寻找
def find_path(graph: nx.DiGraph, origin: str, destination: str) -> list[str] | None:
    """Find one feasible path (shortest by hops) from origin to destination.

    Returns None if not reachable.
    """
    if origin not in graph or destination not in graph:
        return None
    try:
        #Dijkstra 最短路径算法
        return nx.shortest_path(graph, origin, destination)
    except nx.NetworkXNoPath:
        return None

#Batch reachability checks
def batch_reachability(graph: nx.DiGraph, od_df: pd.DataFrame) -> pd.DataFrame:
    """Compute reachability for a batch of OD pairs.

    Returns DataFrame with columns: od_id, origin, destination, reachable, path
    """
    results = []
    for _, row in od_df.iterrows():
        od_id = row["od_id"]
        origin = row["origin"]
        dest = row["destination"]
        reachable = is_reachable(graph, origin, dest)
        path = find_path(graph, origin, dest)
        results.append({
            "od_id": od_id,
            "origin": origin,
            "destination": dest,
            "reachable": reachable,
            "path": " -> ".join(path) if path else "",
        })
    return pd.DataFrame(results)

#生成所有可用节点的 N×N 连通可达性矩阵
def generate_connectivity_matrix(graph: nx.DiGraph, nodes_df: pd.DataFrame) -> pd.DataFrame:
    """
    生成所有启用节点的 N×N 连通可达矩阵
    矩阵元素 (i, j) = 1 表示从节点 i 可以到达节点 j，否则为 0
    参数:
        graph: networkx 有向图 (DiGraph)
        nodes_df: 节点信息 DataFrame，包含是否启用的标记（这里按图中存在的节点视为启用）
    返回:
        N×N 可达矩阵 DataFrame，行=起点，列=终点
    """
    enabled_nodes = sorted(graph.nodes())

    data = {}
    for src in enabled_nodes:
        data[src] = {}
        for dst in enabled_nodes:
            data[src][dst] = 1 if is_reachable(graph, src, dst) else 0

    return pd.DataFrame.from_dict(data, orient="index", columns=enabled_nodes)
