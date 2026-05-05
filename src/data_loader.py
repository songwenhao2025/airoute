"""Data loader module — reads CSV files into pandas DataFrames."""

import yaml
import pandas as pd


def load_nodes(file_path: str) -> pd.DataFrame:
    """Load nodes CSV."""
    df = pd.read_csv(file_path, dtype={"node_id": str, "service_products": str})
    return df


def load_edges(file_path: str) -> pd.DataFrame:
    """Load edges CSV."""
    df = pd.read_csv(
        file_path,
        dtype={"from_node": str, "to_node": str, "line_type": str,
               "service_products": str, "arc_id": str},
    )
    return df


def load_od(file_path: str) -> pd.DataFrame:
    """Load OD demand CSV."""
    df = pd.read_csv(
        file_path,
        dtype={"od_id": str, "origin": str, "destination": str,
               "product_type": str, "must_pass_nodes": str,
               "forbidden_nodes": str, "forbidden_arcs": str},
    )
    return df


def load_products(file_path: str) -> pd.DataFrame:
    """Load products CSV."""
    df = pd.read_csv(
        file_path,
        dtype={"product_type": str, "allowed_line_types": str},
    )
    return df


def load_config(config_path: str) -> dict:
    """Load configuration from YAML file."""
    with open(config_path, "r") as f:
        return yaml.safe_load(f)


def load_all(
    nodes_file: str, edges_file: str, od_file: str, products_file: str | None = None
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame | None]:
    """Load all input data and return (nodes_df, edges_df, od_df, products_df)."""
    nodes = load_nodes(nodes_file)
    edges = load_edges(edges_file)
    od = load_od(od_file)
    products = load_products(products_file) if products_file else None
    return nodes, edges, od, products
