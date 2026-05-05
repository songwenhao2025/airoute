"""Data models and constants used across modules."""

from dataclasses import dataclass, field


@dataclass
class PathInfo:
    """Represents a path with its computed attributes."""
    path: list[str]
    hop_count: int = 0
    total_travel_time: float = 0.0
    total_cost: float = 0.0
    total_handling_time: float = 0.0
    total_handling_cost: float = 0.0
    total_time: float = 0.0
    total_cost_all_in: float = 0.0

    def __post_init__(self):
        if self.hop_count == 0 and len(self.path) > 0:
            self.hop_count = len(self.path) - 1
        self.total_time = self.total_travel_time + self.total_handling_time
        self.total_cost_all_in = self.total_cost + self.total_handling_cost


@dataclass
class CandidatePath(PathInfo):
    """A candidate path for MILP selection, tagged with OD info."""
    od_id: str = ""
    path_id: str = ""
    transship_count: int = 0
    feasible_sla: bool = True
    feasible_product: bool = True

    def __post_init__(self):
        super().__post_init__()
        if self.transship_count == 0 and self.hop_count > 0:
            self.transship_count = max(self.hop_count - 1, 0)
