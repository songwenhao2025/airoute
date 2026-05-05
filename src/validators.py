"""Data validation module — checks integrity of nodes, edges, and OD data."""

import pandas as pd


class ValidationError(Exception):
    """Raised when data validation fails."""
    pass


def validate_nodes(df: pd.DataFrame) -> None:
    """Validate nodes DataFrame."""
    required_cols = {"node_id", "enabled"}
    missing = required_cols - set(df.columns)
    if missing:
        raise ValidationError(f"Nodes missing columns: {missing}")

    if df["node_id"].isna().any():
        raise ValidationError("node_id contains null values")

    if df["node_id"].duplicated().any():
        dupes = df.loc[df["node_id"].duplicated(), "node_id"].tolist()
        raise ValidationError(f"Duplicate node_id: {dupes}")

    if "enabled" in df.columns and not df["enabled"].isin([0, 1]).all():
        raise ValidationError("enabled must be 0 or 1")


def validate_edges(df: pd.DataFrame, node_ids: set) -> None:
    """Validate edges DataFrame against known node IDs."""
    required_cols = {"from_node", "to_node", "enabled"}
    missing = required_cols - set(df.columns)
    if missing:
        raise ValidationError(f"Edges missing columns: {missing}")

    if df["from_node"].isna().any() or df["to_node"].isna().any():
        raise ValidationError("from_node / to_node contains null values")

    invalid_from = set(df["from_node"]) - node_ids
    invalid_to = set(df["to_node"]) - node_ids
    if invalid_from:
        raise ValidationError(f"from_node references unknown nodes: {invalid_from}")
    if invalid_to:
        raise ValidationError(f"to_node references unknown nodes: {invalid_to}")

    if not df["enabled"].isin([0, 1]).all():
        raise ValidationError("enabled must be 0 or 1")

    for col in ["travel_time", "cost", "capacity"]:
        if col in df.columns:
            if (df[col] < 0).any():
                raise ValidationError(f"{col} must be non-negative")


def validate_od(df: pd.DataFrame, node_ids: set) -> None:
    """Validate OD demand DataFrame."""
    required_cols = {"od_id", "origin", "destination", "demand"}
    missing = required_cols - set(df.columns)
    if missing:
        raise ValidationError(f"OD missing columns: {missing}")

    if df["od_id"].duplicated().any():
        dupes = df.loc[df["od_id"].duplicated(), "od_id"].tolist()
        raise ValidationError(f"Duplicate od_id: {dupes}")

    if df["origin"].isna().any() or df["destination"].isna().any():
        raise ValidationError("origin / destination contains null values")

    invalid_origin = set(df["origin"]) - node_ids
    invalid_dest = set(df["destination"]) - node_ids
    if invalid_origin:
        raise ValidationError(f"origin references unknown nodes: {invalid_origin}")
    if invalid_dest:
        raise ValidationError(f"destination references unknown nodes: {invalid_dest}")

    if (df["demand"] <= 0).any():
        raise ValidationError("demand must be > 0")
