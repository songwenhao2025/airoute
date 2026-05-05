"""Graph builder — creates a networkx DiGraph from nodes/edges DataFrames."""

import networkx as nx
import pandas as pd


# Edge attribute columns to carry from DataFrame to graph
_EDGE_ATTRS = [
    "travel_time", "cost", "capacity", "line_type",
    "distance", "min_load", "fixed_cost", "service_products",
    "departure_freq", "vehicle_capacity", "weight",
]

# Node attribute columns to carry from DataFrame to graph
_NODE_ATTRS = [
    "node_name", "node_type", "region",
    "transfer_capacity", "service_products",
    "handling_time", "handling_cost",
    "latitude", "longitude",
]


def build_graph(nodes_df: pd.DataFrame, edges_df: pd.DataFrame) -> nx.DiGraph:
    """Build a directed graph from nodes and edges DataFrames.

    Only enabled=1 nodes and edges are included.
    All known attribute columns are mounted as graph attributes.
    """
    G = nx.DiGraph()

    # Add enabled nodes with attributes
    enabled_nodes = nodes_df[nodes_df["enabled"] == 1]
    for _, row in enabled_nodes.iterrows():
        attrs = {}
        for col in _NODE_ATTRS:
            if col in row:
                val = row[col]
                # Convert NaN to None for cleaner handling
                if pd.notna(val):
                    attrs[col] = val
        G.add_node(row["node_id"], **attrs)

    # Add enabled edges with attributes
    enabled_edges = edges_df[edges_df["enabled"] == 1]
    for _, row in enabled_edges.iterrows():
        attrs = {}
        for col in _EDGE_ATTRS:
            if col in row:
                val = row[col]
                if pd.notna(val):
                    attrs[col] = val
        # Set defaults for essential numeric attrs used in path computation
        attrs.setdefault("travel_time", 0)
        attrs.setdefault("cost", 0)
        attrs.setdefault("capacity", float("inf"))
        G.add_edge(row["from_node"], row["to_node"], **attrs)

    return G
