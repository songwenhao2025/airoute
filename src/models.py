"""Data models and constants used across modules."""

from dataclasses import dataclass, field


@dataclass
class PathInfo:
    """Represents a path with its computed attributes."""
    path: list[str]
    hop_count: int
    total_travel_time: float
    total_cost: float

    def __post_init__(self):
        self.hop_count = len(self.path) - 1


@dataclass
class CandidatePath(PathInfo):
    """A candidate path for MILP selection, tagged with OD info."""
    od_id: str = ""
    path_id: str = ""
