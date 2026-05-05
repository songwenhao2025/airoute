"""Utility functions."""

import os


def ensure_dir(path: str) -> None:
    """Create directory if it doesn't exist."""
    os.makedirs(path, exist_ok=True)


def path_to_str(path: list[str]) -> str:
    """Convert a path list to a readable string like 'A -> B -> C'."""
    return " -> ".join(path)
