"""Graph builder — creates a networkx DiGraph from nodes/edges DataFrames."""

import networkx as nx
import pandas as pd


def build_graph(nodes_df: pd.DataFrame, edges_df: pd.DataFrame) -> nx.DiGraph:
    """Build a directed graph from nodes and edges DataFrames.

    Only enabled=1 nodes and edges are included.
    Edge attributes: travel_time, cost, capacity, line_type.
    """
    G = nx.DiGraph()

    # Add enabled nodes
    enabled_nodes = nodes_df[nodes_df["enabled"] == 1]
    for _, row in enabled_nodes.iterrows():
        attrs = {"node_name": row.get("node_name", ""), "node_type": row.get("node_type", "")}
        G.add_node(row["node_id"], **attrs)

    # Add enabled edges with attributes
    enabled_edges = edges_df[edges_df["enabled"] == 1]
    for _, row in enabled_edges.iterrows():
        G.add_edge(
            row["from_node"],
            row["to_node"],
            travel_time=row.get("travel_time", 0),
            cost=row.get("cost", 0),
            capacity=row.get("capacity", float("inf")),
            line_type=row.get("line_type", ""),
        )

    return G
