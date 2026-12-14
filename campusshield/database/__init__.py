"""Dekhbal.ai — Database Module (Phase 9)

PostgreSQL & SQLite async persistence layer via SQLAlchemy 2.0
"""

from campusshield.database.connection import (
    async_session_maker,
    close_db,
    drop_db,
    engine,
    get_db,
    init_db,
)
from campusshield.database.models import (
    AlertModel,
    Base,
    CameraModel,
    EventModel,
    IncidentModel,
    ZoneModel,
)
from campusshield.database.repository import (
    AlertRepository,
    CameraRepository,
    EventRepository,
    IncidentRepository,
    ZoneRepository,
)

__all__ = [
    "engine",
    "async_session_maker",
    "init_db",
    "drop_db",
    "close_db",
    "get_db",
    "Base",
    "CameraModel",
    "ZoneModel",
    "IncidentModel",
    "EventModel",
    "AlertModel",
    "CameraRepository",
    "ZoneRepository",
    "IncidentRepository",
    "EventRepository",
    "AlertRepository",
]
