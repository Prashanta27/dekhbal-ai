#!/usr/bin/env python3
"""Dekhbal.ai — Phase 9 Verification Script (Database Persistence)

Plan Part 8: Database Design (PostgreSQL / SQLite via SQLAlchemy 2.0)
Plan Part 14: Phase 9 — "DB-তে সঠিক row তৈরি হচ্ছে কি না"
"""

import argparse
import asyncio
import sys
import time
from pathlib import Path

import httpx
from loguru import logger
from sqlalchemy import func, select

# Windows কনসোলে UTF-8 এনকোডিং ফিক্স
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

# Project root path
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

from campusshield.config.settings import settings
from campusshield.database.connection import (
    async_session_maker,
    close_db,
    engine,
    init_db,
)
from campusshield.database.models import (
    AlertModel,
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
from campusshield.events.incident import Incident, IncidentStatus
from scripts.run_phase8 import UvicornServerThread


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Dekhbal.ai — Phase 9: Database Persistence Verification",
    )
    parser.add_argument(
        "--host",
        type=str,
        default=settings.api.host,
        help="FastAPI হোস্ট",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8001,  # আলাদা পোর্ট যাতে কোনো কনফ্লিক্ট না হয়
        help="FastAPI পোর্ট (ডিফল্ট 8001)",
    )
    parser.add_argument(
        "--test-duration",
        type=float,
        default=12.0,
        help="লাইভ ভিডিও প্রসেসিং সময় (সেকেন্ডে)",
    )
    return parser.parse_args()


async def verify_database_persistence(host: str, port: int, test_duration: float) -> bool:
    """Phase 9 ডাটাবেজ পারসিস্টেন্স সম্পূর্ণ যাচাইকরণ"""
    logger.info("=" * 65)
    logger.info("  Dekhbal.ai — Phase 9: Database Persistence Verification")
    logger.info("=" * 65)

    logger.info(f"ডাটাবেজ ইঞ্জিন URL: {settings.db.url.split('@')[-1] if '@' in settings.db.url else settings.db.url}")

    # ১. ডাটাবেজ ইনিশিয়ালাইজেশন
    logger.info("\n[ধাপ ১] ডাটাবেজ টেবিল সিনক্রোনাইজেশন পরীক্ষা...")
    await init_db()

    # ২. সরাসরি রিপোজিটরি ও ডাটাবেজ টেস্ট
    logger.info("\n[ধাপ ২] সরাসরি টেবিল রো ইনসার্ট ও কোয়েরি পরীক্ষা...")
    async with async_session_maker() as session:
        # Camera
        cam = await CameraRepository.create_or_update(
            session=session,
            camera_id="cam_gate_01",
            name="Main Campus Gate 01",
            source_type="mp4",
            source_uri="output/sample_test.mp4",
        )
        logger.info(f"  ✓ Camera রো তৈরি: {cam.name} (ID: {cam.id})")

        # Zone
        poly = [[480, 500], [810, 500], [810, 1080], [480, 1080]]
        zone = await ZoneRepository.create(
            session=session,
            zone_id="zone_bus_bay",
            name="Bus Bay Restricted Zone",
            polygon=poly,
            zone_type="restricted",
            severity="high",
            camera_id="cam_gate_01",
        )
        logger.info(f"  ✓ Zone রো তৈরি: {zone.name} (পয়েন্ট: {len(zone.polygon)}টি)")

        # Incident
        test_incident = Incident(
            incident_id="inc_phase9_test",
            event_type="restricted_entry",
            rule_name="ZoneRule",
            severity="high",
            status=IncidentStatus.OPEN,
            track_id=3,
            start_time=time.time(),
            last_seen_time=time.time(),
            start_frame=5,
            last_frame=15,
            confidence=0.88,
            bbox=(480, 600, 750, 950),
            metadata={"zone_id": "zone_bus_bay"},
        )
        inc_row = await IncidentRepository.save_or_update(
            session=session,
            incident=test_incident,
            camera_id="cam_gate_01",
            ai_summary="ব্যক্তি #3 অনুমতিহীনভাবে Bus Bay-তে প্রবেশ করেছেন।",
        )
        logger.info(f"  ✓ Incident রো তৈরি: #{inc_row.id} | Status: {inc_row.status}")

        # Event
        ev_row = await EventRepository.create(
            session=session,
            event_id="ev_raw_01",
            event_type="restricted_entry",
            rule_name="ZoneRule",
            severity="high",
            confidence=0.90,
            camera_id="cam_gate_01",
            zone_id="zone_bus_bay",
            incident_id="inc_phase9_test",
            track_id=3,
            frame_index=10,
            evidence={"foot_point": [615, 950]},
        )
        logger.info(f"  ✓ Event রো তৈরি: #{ev_row.id} (Foreign Key linked to Incident #{inc_row.id})")

        # Alert
        alert_row = await AlertRepository.create(
            session=session,
            incident_id="inc_phase9_test",
            channel="dashboard",
        )
        logger.info(f"  ✓ Alert রো তৈরি: #{alert_row.id} (Channel: {alert_row.channel})")

        # ৩. ডাটাবেজ কাউন্ট ভেরিফিকেশন (SQL SELECT COUNT(*))
        cam_count = (await session.execute(select(func.count(CameraModel.id)))).scalar_one()
        zone_count = (await session.execute(select(func.count(ZoneModel.id)))).scalar_one()
        inc_count = (await session.execute(select(func.count(IncidentModel.id)))).scalar_one()
        ev_count = (await session.execute(select(func.count(EventModel.id)))).scalar_one()
        alert_count = (await session.execute(select(func.count(AlertModel.id)))).scalar_one()

        logger.info("\n[ধাপ ৩] ডাটাবেজ রো কাউন্ট ভেরিফিকেশন:")
        logger.info(f"  ✓ cameras টেবিল: {cam_count} rows")
        logger.info(f"  ✓ zones টেবিল: {zone_count} rows")
        logger.info(f"  ✓ incidents টেবিল: {inc_count} rows")
        logger.info(f"  ✓ events টেবিল: {ev_count} rows")
        logger.info(f"  ✓ alerts টেবিল: {alert_count} rows")

        assert cam_count >= 1, "Camera row count should be >= 1"
        assert zone_count >= 1, "Zone row count should be >= 1"
        assert inc_count >= 1, "Incident row count should be >= 1"
        assert ev_count >= 1, "Event row count should be >= 1"
        assert alert_count >= 1, "Alert row count should be >= 1"

    # ৪. লাইভ FastAPI সার্ভার + ওয়ার্কার ইন্টিগ্রেশন টেস্ট
    logger.info(f"\n[ধাপ ৪] Uvicorn সার্ভার চালু করে API ও ওয়ার্কার ইন্টিগ্রেশন পরীক্ষা (Port {port})...")
    server_thread = UvicornServerThread(host=host, port=port)
    server_thread.start()
    time.sleep(2.0)

    base_url = f"http://{host}:{port}"
    client = httpx.Client(base_url=base_url, timeout=10.0)

    try:
        # ওয়ার্কার চলাকালে অপেক্ষা
        logger.info(f"  ভিডিও প্রসেসিং চলছে ({test_duration:.0f} সেকেন্ড)...")
        time.sleep(test_duration)

        # GET /incidents চেক (ডাটাবেজ থেকে রিটার্ন করছে কি না)
        resp = client.get("/incidents")
        assert resp.status_code == 200
        incs = resp.json()
        logger.info(f"  ✓ GET /incidents সফল: {len(incs)}টি ইনসিডেন্ট ডাটাবেজে উপস্থিত")

        # GET /zones চেক
        resp_z = client.get("/zones")
        assert resp_z.status_code == 200
        logger.info(f"  ✓ GET /zones সফল: {len(resp_z.json())}টি জোন ডাটাবেজে উপস্থিত")

        # PATCH /incidents/{id} চেক
        patch_resp = client.patch("/incidents/inc_phase9_test", json={"status": "RESOLVED"})
        assert patch_resp.status_code == 200
        assert patch_resp.json()["status"].lower() == "resolved"
        logger.info(f"  ✓ PATCH /incidents/inc_phase9_test সফল: ডাটাবেজ স্ট্যাটাস -> RESOLVED")

        # সরাসরি ডাটাবেজে পুনরায় স্ট্যাটাস চেক
        async with async_session_maker() as session:
            db_inc = await IncidentRepository.get_by_id(session, "inc_phase9_test")
            assert db_inc is not None
            assert db_inc.status == "resolved"
            assert db_inc.closed_at is not None
            logger.info(f"  ✓ সরাসরি DB কোয়েরি নিশ্চিত করেছে: closed_at={db_inc.closed_at}")

        # ড্যাশবোর্ড অ্যানালিটিক্স চেক
        resp_an = client.get("/analytics/summary")
        assert resp_an.status_code == 200
        an_data = resp_an.json()
        logger.info(f"  ✓ GET /analytics/summary সফল: Total={an_data['total_incidents']} | Resolved={an_data['resolved_incidents']}")

    finally:
        client.close()
        server_thread.stop()
        await close_db()

    logger.success("\n🎉 PHASE 9 সফলভাবে সম্পূর্ণ ও ভেরিফাইড হয়েছে! (SQLAlchemy 2.0 + DB Models + CRUD Repositories)")
    return True


def main():
    args = parse_args()
    success = asyncio.run(
        verify_database_persistence(
            host=args.host,
            port=args.port,
            test_duration=args.test_duration,
        )
    )
    if success:
        sys.exit(0)
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()
