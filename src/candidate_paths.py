"""Candidate path generation — K shortest simple paths with constraint support.

Generates K candidate paths per OD using Yen's algorithm (via networkx.shortest_simple_paths)
and filters them against business constraints defined in path_filters.
"""

import networkx as nx
import pandas as pd
from path_filters import filter_path


def _parse_list_field(val: str | float | None, sep: str = "|") -> list[str]:
    """Parse a pipe-separated string into a list, handling NaN/empty."""
    if pd.isna(val) or not val:
        return []
    return [s.strip() for s in str(val).split(sep) if s.strip()]


def _parse_arc_list(val: str | float | None) -> list[tuple[str, str]]:
    """Parse 'A->B|C->D' into [(A,B), (C,D)]."""
    if pd.isna(val) or not val:
        return []
    edges = []
    for part in str(val).split("|"):
        part = part.strip()
        if "->" in part:
            parts = part.split("->")
            if len(parts) == 2:
                edges.append((parts[0].strip(), parts[1].strip()))
    return edges


def _compute_path_attributes(graph: nx.DiGraph, path: list[str]) -> dict:
    """Compute all path metrics including handling time/cost for intermediate nodes."""
    hop_count = len(path) - 1
    total_line_time = 0.0
    total_line_cost = 0.0
    handling_time = 0.0
    handling_cost = 0.0

    for i in range(len(path) - 1):
        edge_data = graph[path[i]][path[i + 1]]
        total_line_time += edge_data.get("travel_time", 0)
        total_line_cost += edge_data.get("cost", 0)

    for node in path[1:-1]:
        node_data = graph.nodes.get(node, {})
        handling_time += node_data.get("handling_time", 0)
        handling_cost += node_data.get("handling_cost", 0)

    return {
        "hop_count": hop_count,
        "transship_count": max(hop_count - 1, 0),
        "total_line_travel_time": total_line_time,
        "total_line_cost": total_line_cost,
        "total_handling_time": handling_time,
        "total_handling_cost": handling_cost,
        "total_time": total_line_time + handling_time,
        "total_cost_all_in": total_line_cost + handling_cost,
    }


def generate_k_candidate_paths(
    graph: nx.DiGraph,
    origin: str,
    destination: str,
    k: int = 5,
    weight: str = "travel_time",
    max_hops: int | None = None,
    max_total_time: float | None = None,
    forbidden_nodes: list[str] | None = None,
    forbidden_edges: list[tuple[str, str]] | None = None,
    must_pass_nodes: list[str] | None = None,
    product_type: str | None = None,
    max_transship: int | None = None,
    enable_sla: bool = True,
    enable_product: bool = True,
    enable_forbidden: bool = True,
    enable_must_pass: bool = True,
) -> list[dict]:
    """Generate up to K candidate paths from origin to destination.

    Uses Yen's algorithm via networkx.shortest_simple_paths.
    Applies constraint filtering via path_filters module.
    """
    # Build a subgraph excluding forbidden nodes and edges
    sub = graph.copy()
    if forbidden_nodes:
        for n in forbidden_nodes:
            if n in sub:
                sub.remove_node(n)
    if forbidden_edges:
        sub.remove_edges_from(forbidden_edges)

    if origin not in sub or destination not in sub:
        return []

    candidates = []
    path_id = 0
    for path in nx.shortest_simple_paths(sub, origin, destination, weight=weight):
        # Hard skip: hop limit
        if max_hops is not None and len(path) - 1 > max_hops:
            continue

        # Compute attributes
        attrs = _compute_path_attributes(graph, path)

        # Apply all filters
        feasibility = filter_path(
            path=path,
            total_time=attrs["total_time"],
            graph=graph,
            product_type=product_type,
            max_transship=max_transship,
            sla_time=max_total_time,
            forbidden_nodes=forbidden_nodes,
            forbidden_edges=forbidden_edges,
            must_pass_nodes=must_pass_nodes,
            enable_sla=enable_sla,
            enable_product=enable_product,
            enable_forbidden=enable_forbidden,
            enable_must_pass=enable_must_pass,
        )

        if not feasibility["is_feasible"]:
            continue

        path_id += 1
        candidates.append({
            "path_id": f"P{path_id}",
            "path": path,
            **attrs,
            "feasible_sla": feasibility["feasible_sla"],
            "feasible_product": feasibility["feasible_product"],
        })

        if len(candidates) >= k:
            break

    return candidates


def batch_generate_candidate_paths(
    graph: nx.DiGraph,
    od_df: pd.DataFrame,
    k: int = 5,
    weight: str = "travel_time",
    max_hops: int | None = None,
    enable_sla: bool = True,
    enable_product: bool = True,
    enable_forbidden: bool = True,
    enable_must_pass: bool = True,
) -> pd.DataFrame:
    """Generate candidate paths for all OD pairs.

    Reads per-OD constraint fields (forbidden_nodes, forbidden_arcs, max_transship,
    product_type, must_pass_nodes, sla_time) from the OD DataFrame.

    Returns a DataFrame with one row per candidate path.
    """
    all_results = []
    for _, row in od_df.iterrows():
        od_id = row["od_id"]
        origin = row["origin"]
        dest = row["destination"]

        # Per-OD constraint overrides
        od_max_time = row.get("sla_time") if enable_sla else None
        od_product = row.get("product_type") if enable_product else None
        od_max_transship = row.get("max_transship")
        if pd.isna(od_max_transship):
            od_max_transship = max_hops - 1 if max_hops else None

        od_forbidden_nodes = _parse_list_field(row.get("forbidden_nodes")) if enable_forbidden else None
        od_forbidden_arcs = _parse_arc_list(row.get("forbidden_arcs")) if enable_forbidden else None
        od_must_pass = _parse_list_field(row.get("must_pass_nodes")) if enable_must_pass else None

        paths = generate_k_candidate_paths(
            graph, origin, dest,
            k=k, weight=weight,
            max_hops=max_hops,
            max_total_time=od_max_time,
            forbidden_nodes=od_forbidden_nodes,
            forbidden_edges=od_forbidden_arcs,
            must_pass_nodes=od_must_pass,
            product_type=od_product,
            max_transship=od_max_transship,
            enable_sla=enable_sla,
            enable_product=enable_product,
            enable_forbidden=enable_forbidden,
            enable_must_pass=enable_must_pass,
        )
        for p in paths:
            all_results.append({
                "od_id": od_id,
                "origin": origin,
                "destination": dest,
                "path_id": p["path_id"],
                "path": " -> ".join(p["path"]),
                "hop_count": p["hop_count"],
                "transship_count": p["transship_count"],
                "total_line_travel_time": p["total_line_travel_time"],
                "total_line_cost": p["total_line_cost"],
                "total_handling_time": p["total_handling_time"],
                "total_handling_cost": p["total_handling_cost"],
                "total_time": p["total_time"],
                "total_cost_all_in": p["total_cost_all_in"],
                "feasible_sla": p["feasible_sla"],
                "feasible_product": p["feasible_product"],
            })

    return pd.DataFrame(all_results)
