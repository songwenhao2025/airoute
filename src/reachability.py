"""Reachability module — connectivity checks, path finding, connectivity matrix."""

import networkx as nx
import pandas as pd


def is_reachable(graph: nx.DiGraph, origin: str, destination: str) -> bool:
    """Check if destination is reachable from origin."""
    if origin not in graph or destination not in graph:
        return False
    return nx.has_path(graph, origin, destination)


def find_path(graph: nx.DiGraph, origin: str, destination: str) -> list[str] | None:
    """Find one feasible path (shortest by hops) from origin to destination.

    Returns None if not reachable.
    """
    if origin not in graph or destination not in graph:
        return None
    try:
        return nx.shortest_path(graph, origin, destination)
    except nx.NetworkXNoPath:
        return None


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


def generate_connectivity_matrix(graph: nx.DiGraph, nodes_df: pd.DataFrame) -> pd.DataFrame:
    """Generate an N×N connectivity matrix for all enabled nodes.

    Entry (i, j) = 1 if node_j is reachable from node_i, else 0.
    """
    enabled_nodes = sorted(graph.nodes())

    data = {}
    for src in enabled_nodes:
        data[src] = {}
        for dst in enabled_nodes:
            data[src][dst] = 1 if is_reachable(graph, src, dst) else 0

    return pd.DataFrame.from_dict(data, orient="index", columns=enabled_nodes)
