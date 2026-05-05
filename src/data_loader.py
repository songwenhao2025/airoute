"""Data loader module — reads CSV files into pandas DataFrames."""

import pandas as pd


def load_nodes(file_path: str) -> pd.DataFrame:
    """Load nodes CSV."""
    df = pd.read_csv(file_path, dtype={"node_id": str})
    return df


def load_edges(file_path: str) -> pd.DataFrame:
    """Load edges CSV."""
    df = pd.read_csv(file_path, dtype={"from_node": str, "to_node": str, "line_type": str})
    return df


def load_od(file_path: str) -> pd.DataFrame:
    """Load OD demand CSV."""
    df = pd.read_csv(file_path, dtype={"od_id": str, "origin": str, "destination": str, "product_type": str})
    return df


def load_all(nodes_file: str, edges_file: str, od_file: str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Load all input data and return (nodes_df, edges_df, od_df)."""
    nodes = load_nodes(nodes_file)
    edges = load_edges(edges_file)
    od = load_od(od_file)
    return nodes, edges, od
