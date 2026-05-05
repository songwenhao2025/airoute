"""Utility functions."""

import os


def ensure_dir(path: str) -> None:
    """Create directory if it doesn't exist."""
    os.makedirs(path, exist_ok=True)


def path_to_str(path: list[str]) -> str:
    """Convert a path list to a readable string like 'A -> B -> C'."""
    return " -> ".join(path)


def parse_service_products(val: str | float | None) -> set[str]:
    """Parse pipe-separated product string into a set. Returns empty set if None/NaN."""
    import pandas as pd
    if pd.isna(val) or not val:
        return set()
    return {s.strip() for s in str(val).split("|") if s.strip()}
