"""Dekhbal.ai — Database Persistence Unit Tests

Phase 9 (Plan Part 8 & Part 14):
  - Test: "PostgreSQL/SQLite persistence — DB-তে সঠিক row তৈরি হচ্ছে কি না"
  - Verify tables: cameras, zones, incidents, events, alerts
  - Verify relationships, foreign keys, and status updates
"""

import asyncio
import os
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from campusshield.database.connection import init_db, drop_db, close_db
from campusshield.database.models import Base
from campusshield.database.repository import (
    CameraRepository,
    ZoneRepository,
    IncidentRepository,
    EventRepository,
    AlertRepository,
)
from campusshield.events.incident import Incident, IncidentStatus


TEST_DB_URL = "sqlite+aiosqlite:///:memory:"


async def test_database_persistence():
    """Phase 9 সম্পূর্ণ ডাটাবেজ ইন্টিগ্রেশন ও রো পারসিস্টেন্স পরীক্ষা"""
    # মেমোরিতে টেস্ট ইঞ্জিন তৈরি
    test_engine = create_async_engine(TEST_DB_URL, echo=False)
    test_session_maker = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    # ১. টেবিল তৈরি পরীক্ষা
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with test_session_maker() as session:
        # ─── ২. Camera Persistence পরীক্ষা ─────────────────────
        cam = await CameraRepository.create_or_update(
            session=session,
            camera_id="cam_main",
            name="Main Gate CCTV",
            source_type="mp4",
            source_uri="output/sample_test.mp4",
        )
        assert cam.id == "cam_main"
        assert cam.name == "Main Gate CCTV"

        retrieved_cam = await CameraRepository.get_by_id(session, "cam_main")
        assert retrieved_cam is not None
        assert retrieved_cam.source_type == "mp4"

        # ─── ৩. Zone Persistence পরীক্ষা ───────────────────────
        polygon_pts = [[480, 500], [810, 500], [810, 1080], [480, 1080]]
        zone = await ZoneRepository.create(
            session=session,
            zone_id="zone_loading_bay",
            name="Loading Bay Restricted",
            polygon=polygon_pts,
            zone_type="restricted",
            severity="high",
            camera_id="cam_main",
        )
        assert zone.id == "zone_loading_bay"
        assert zone.polygon == polygon_pts

        all_zones = await ZoneRepository.get_all(session, camera_id="cam_main")
        assert len(all_zones) == 1
        assert all_zones[0].name == "Loading Bay Restricted"

        # ─── ৪. Incident Persistence & Update পরীক্ষা ───────────
        inc_domain = Incident(
            incident_id="inc_fall_99",
            event_type="fall_detected",
            rule_name="FallRule",
            severity="critical",
            status=IncidentStatus.OPEN,
            track_id=1,
            start_time=1700000000.0,
            last_seen_time=1700000005.0,
            start_frame=10,
            last_frame=25,
            confidence=0.92,
            bbox=(100, 200, 300, 400),
            metadata={"torso_angle": 75.0, "floor_time": 4.5},
        )
        inc_record = await IncidentRepository.save_or_update(
            session=session,
            incident=inc_domain,
            camera_id="cam_main",
            ai_summary="একজন ব্যক্তি মাটিতে পড়ে আছেন — সম্ভাব্য মেডিকেল ইমার্জেন্সি।",
        )
        assert inc_record.id == "inc_fall_99"
        assert inc_record.status == "open"
        assert inc_record.severity == "critical"
        assert inc_record.bbox == [100, 200, 300, 400]
        assert inc_record.ai_summary is not None

        # স্ট্যাটাস আপডেট পরীক্ষা (OPEN -> RESOLVED)
        updated_inc = await IncidentRepository.update_status(
            session=session,
            incident_id="inc_fall_99",
            new_status="RESOLVED",
        )
        assert updated_inc is not None
        assert updated_inc.status == "resolved"
        assert updated_inc.closed_at is not None

        # ─── ৫. Event Persistence পরীক্ষা ──────────────────────
        ev = await EventRepository.create(
            session=session,
            event_id="ev_001",
            event_type="fall_detected",
            rule_name="FallRule",
            severity="critical",
            confidence=0.95,
            camera_id="cam_main",
            zone_id="zone_loading_bay",
            incident_id="inc_fall_99",
            track_id=1,
            frame_index=15,
            evidence={"torso_angle": 72.0},
        )
        assert ev.id == "ev_001"
        assert ev.incident_id == "inc_fall_99"

        recent_events = await EventRepository.get_recent(session, limit=10)
        assert len(recent_events) == 1
        assert recent_events[0].track_id == 1

        # ─── ৬. Alert Persistence পরীক্ষা ──────────────────────
        alert = await AlertRepository.create(
            session=session,
            incident_id="inc_fall_99",
            channel="dashboard",
        )
        assert alert.incident_id == "inc_fall_99"
        assert alert.acknowledged is False

        alerts = await AlertRepository.get_by_incident(session, "inc_fall_99")
        assert len(alerts) == 1
        assert alerts[0].channel == "dashboard"

        # ─── ৭. Summary Analytics পরীক্ষা ───────────────────────
        stats = await IncidentRepository.get_summary_stats(session)
        assert stats["total_incidents"] == 1
        assert stats["resolved_incidents"] == 1
        assert stats["active_incidents"] == 0
        assert stats["by_severity"]["critical"] == 1

    await test_engine.dispose()
    print("✅ All Database Persistence Unit Tests Passed Successfully!")


if __name__ == "__main__":
    asyncio.run(test_database_persistence())
