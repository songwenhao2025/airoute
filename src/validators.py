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

    # Optional columns: must be non-negative if present
    for col in ["transfer_capacity", "handling_time", "handling_cost"]:
        if col in df.columns and (df[col] < 0).any():
            raise ValidationError(f"{col} must be non-negative")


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

    for col in ["travel_time", "cost", "capacity", "fixed_cost", "min_load"]:
        if col in df.columns and (df[col] < 0).any():
            raise ValidationError(f"{col} must be non-negative")

    # Enabled edges should have travel_time and cost
    enabled_mask = df["enabled"] == 1
    if enabled_mask.any():
        for col in ["travel_time", "cost"]:
            if col in df.columns and df.loc[enabled_mask, col].isna().any():
                raise ValidationError(f"enabled=1 edges must have non-null {col}")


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

    # Optional fields: must be non-negative
    if "sla_time" in df.columns:
        na_mask = df["sla_time"].notna()
        if na_mask.any() and (df.loc[na_mask, "sla_time"] < 0).any():
            raise ValidationError("sla_time must be non-negative")

    if "max_transship" in df.columns:
        na_mask = df["max_transship"].notna()
        if na_mask.any() and (df.loc[na_mask, "max_transship"] < 0).any():
            raise ValidationError("max_transship must be non-negative")


def validate_products(products_df: pd.DataFrame, od_df: pd.DataFrame) -> None:
    """Validate that all product types in OD exist in the products table."""
    if products_df is None or products_df.empty:
        return
    product_types = set(products_df["product_type"])
    od_types = set(od_df["product_type"].dropna().unique())
    missing = od_types - product_types
    if missing:
        raise ValidationError(f"OD product_types not in products table: {missing}")
