"""Shortest path module — supports hops, travel_time, and cost modes."""

import networkx as nx
import pandas as pd


def _compute_path_metrics(graph: nx.DiGraph, path: list[str]) -> dict:
    """Compute hop count, travel time, cost, and handling metrics for a path."""
    hop_count = len(path) - 1
    total_time = 0.0
    total_cost = 0.0
    handling_time = 0.0
    handling_cost = 0.0

    # Sum edge attributes
    for i in range(len(path) - 1):
        edge_data = graph[path[i]][path[i + 1]]
        total_time += edge_data.get("travel_time", 0)
        total_cost += edge_data.get("cost", 0)

    # Sum handling attributes for intermediate nodes (exclude origin and destination)
    for node in path[1:-1]:
        node_data = graph.nodes.get(node, {})
        handling_time += node_data.get("handling_time", 0)
        handling_cost += node_data.get("handling_cost", 0)

    total_all_time = total_time + handling_time
    total_all_cost = total_cost + handling_cost

    return {
        "hop_count": hop_count,
        "total_travel_time": total_time,
        "total_cost": total_cost,
        "total_handling_time": handling_time,
        "total_handling_cost": handling_cost,
        "total_time": total_all_time,
        "total_cost_all_in": total_all_cost,
    }


def find_shortest_path_by_hops(
    graph: nx.DiGraph, origin: str, destination: str
) -> dict:
    """Find the path with minimum number of hops."""
    try:
        path = nx.shortest_path(graph, origin, destination)
        metrics = _compute_path_metrics(graph, path)
        return {
            "origin": origin,
            "destination": destination,
            "path": path,
            "reachable": True,
            "shortest_mode": "hops",
            **metrics,
        }
    except nx.NetworkXNoPath:
        return {
            "origin": origin,
            "destination": destination,
            "path": [],
            "reachable": False,
            "shortest_mode": "hops",
            "hop_count": -1,
            "total_travel_time": -1,
            "total_cost": -1,
            "total_handling_time": -1,
            "total_handling_cost": -1,
            "total_time": -1,
            "total_cost_all_in": -1,
        }


def find_shortest_path_by_weight(
    graph: nx.DiGraph, origin: str, destination: str, weight: str = "travel_time"
) -> dict:
    """Find the path minimizing the given edge weight (travel_time or cost)."""
    try:
        path = nx.dijkstra_path(graph, origin, destination, weight=weight)
        metrics = _compute_path_metrics(graph, path)
        return {
            "origin": origin,
            "destination": destination,
            "path": path,
            "reachable": True,
            "shortest_mode": weight,
            **metrics,
        }
    except nx.NetworkXNoPath:
        return {
            "origin": origin,
            "destination": destination,
            "path": [],
            "reachable": False,
            "shortest_mode": weight,
            "hop_count": -1,
            "total_travel_time": -1,
            "total_cost": -1,
            "total_handling_time": -1,
            "total_handling_cost": -1,
            "total_time": -1,
            "total_cost_all_in": -1,
        }


def batch_shortest_paths(
    graph: nx.DiGraph, od_df: pd.DataFrame, mode: str = "travel_time"
) -> pd.DataFrame:
    """Compute shortest paths for all OD pairs.

    mode: "hops" | "travel_time" | "cost"
    """
    results = []
    for _, row in od_df.iterrows():
        if mode == "hops":
            res = find_shortest_path_by_hops(graph, row["origin"], row["destination"])
        else:
            res = find_shortest_path_by_weight(
                graph, row["origin"], row["destination"], weight=mode
            )
        res["od_id"] = row["od_id"]
        res["path"] = " -> ".join(res["path"])
        results.append(res)

    cols = [
        "od_id", "origin", "destination", "path", "reachable",
        "hop_count", "total_travel_time", "total_cost",
        "total_handling_time", "total_handling_cost",
        "total_time", "total_cost_all_in", "shortest_mode",
    ]
    return pd.DataFrame(results)[cols]
