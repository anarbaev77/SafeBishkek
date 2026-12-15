"""SafeBishkek database package (Issue #6).

Backend API routes are intentionally NOT imported here to avoid a circular
import while Issue #4 is being migrated to API Contract v1.2.
"""

from .models import Base, HazardRecord, ModerationLog, ReportRecord, RoadSegment, SegmentRisk
from .repository import (
    DuplicateHazardError,
    HazardNotFoundError,
    HazardRepository,
    InvalidModerationTransitionError,
)
from .session import get_session, make_session_factory

__all__ = [
    "Base", "HazardRecord", "ModerationLog", "ReportRecord", "RoadSegment",
    "SegmentRisk", "HazardRepository", "DuplicateHazardError",
    "HazardNotFoundError", "InvalidModerationTransitionError",
    "get_session", "make_session_factory",
]
