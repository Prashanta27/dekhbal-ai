#!/usr/bin/env python3
"""Dekhbal.ai — Phase 15 Verification Script (LLM-Powered AI Incident Reports)

Plan Part 14 (Phase 15):
- Offline Deterministic AI Incident Report Generator (Bengali & Explainable CV facts)
- Structured diagnostic metrics (Torso angle, velocity, aspect ratio, polygon coords)
- SOP Action Checklist & Compliance/Risk scoring
- Multi-provider architecture (Offline, OpenAI/Ollama-compatible, Mock fallback)
- Resilient graceful fallback on LLM network timeout or connection error
- Database persistence of AI reports and metadata
- FastAPI REST & Markdown export endpoints (/incidents/{id}/report, /generate-report, /markdown)
"""

import argparse
import asyncio
import sys
import time
from pathlib import Path

from fastapi.testclient import TestClient
from loguru import logger

# Windows কনসোলে UTF-8 এনকোডিং ফিক্স
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

# Project root path
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

from campusshield.config.settings import settings
from campusshield.events.incident import Incident, IncidentStatus
from campusshield.reports.schema import IncidentReport, ReportMetric
from campusshield.reports.providers import (
    OfflineReportProvider,
    OpenAICompatibleProvider,
    MockReportProvider,
)
from campusshield.reports.generator import IncidentReportGenerator
from campusshield.database.connection import async_session_maker, init_db
from campusshield.database.repository import IncidentRepository
from campusshield.api.app import app, worker


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Dekhbal.ai — Phase 15: LLM-Powered AI Incident Reports Verification",
    )
    return parser.parse_args()


def test_offline_report_generator() -> bool:
    """ধাপ ১: অফলাইন এক্সপার্ট ডিটারমিনিস্টিক AI রিপোর্ট ইঞ্জিন পরীক্ষা"""
    logger.info("\n[ধাপ ১] অফলাইন এক্সপার্ট AI রিপোর্ট ইঞ্জিন পরীক্ষা...")

    provider = OfflineReportProvider()

    # ১. Fall Incident টেস্ট
    fall_inc = Incident(
        incident_id="fall_test_001",
        event_type="fall_detected",
        severity="critical",
        status=IncidentStatus.OPEN,
        track_id=4,
        start_time=time.time() - 4.5,
        last_seen_time=time.time(),
        confidence=0.94,
        metadata={
            "torso_angle": 74.8,
            "vertical_velocity": 62.4,
            "bbox_aspect_ratio": 1.65,
        },
    )
    fall_inc.camera_id = "cam_003"

    rep_fall = provider.generate_report(fall_inc, camera_name="North Corridor / Stairs")
    assert rep_fall.incident_id == "fall_test_001"
    assert "পতন" in rep_fall.title or "Fall" in rep_fall.title
    assert "মেডিকেল" in rep_fall.summary or "মাটিতে" in rep_fall.summary
    assert rep_fall.risk_score >= 0.8
    assert len(rep_fall.metrics) >= 4
    assert len(rep_fall.recommended_actions) >= 3

    # মার্কডাউন ফরম্যাট টেস্ট
    md = rep_fall.to_markdown()
    assert "# 📋 Dekhbal.ai — ইনসিডেন্ট রিপোর্ট" in md
    assert "Diagnostic Metrics" in md
    assert "Standard Operating Procedure" in md
    logger.info("  ✓ Fall Incident অফলাইন রিপোর্ট সফলভাবে তৈরি ও ফরম্যাট হয়েছে")

    # ২. Restricted Intrusion Incident টেস্ট
    zone_inc = Incident(
        incident_id="zone_test_002",
        event_type="restricted_entry",
        severity="high",
        status=IncidentStatus.OPEN,
        track_id=7,
        start_time=time.time() - 3.2,
        last_seen_time=time.time(),
        confidence=0.91,
        metadata={
            "zone_id": "danger_chemical_bay",
            "zone_name": "Hazardous Chemical Storage",
            "foot_position": (340, 420),
        },
    )
    zone_inc.camera_id = "cam_002"

    rep_zone = provider.generate_report(zone_inc, camera_name="Chemical Lab / Danger Bay")
    assert rep_zone.incident_id == "zone_test_002"
    assert "লঙ্ঘন" in rep_zone.title or "প্রবেশ" in rep_zone.title
    assert "Hazardous Chemical Storage" in rep_zone.summary or "Hazardous Chemical Storage" in rep_zone.narrative
    assert rep_zone.risk_score >= 0.7
    logger.info("  ✓ Zone Intrusion অফলাইন রিপোর্ট সফলভাবে তৈরি ও ফরম্যাট হয়েছে")

    return True


def test_llm_providers_and_fallback() -> bool:
    """ধাপ ২: মাল্টি-প্রোভাইডার সুইচিং এবং নেটওয়ার্ক ফেইলিওরে স্বয়ংক্রিয় অফলাইন ফলব্যাক পরীক্ষা"""
    logger.info("\n[ধাপ ২] LLM প্রোভাইডার ও অটোমেটিক ফলব্যাক আর্কিটেকচার পরীক্ষা...")

    generator = IncidentReportGenerator()

    # ক) মক প্রোভাইডার টেস্ট
    test_inc = Incident(
        incident_id="mock_inc_001",
        event_type="fall_detected",
        severity="critical",
        track_id=2,
    )
    generator.register_provider("mock", MockReportProvider())
    mock_rep = generator.generate(test_inc, provider_name="mock", force_regenerate=True)
    assert mock_rep.provider == "mock"
    assert mock_rep.model_name == "mock-safety-model"
    logger.info("  ✓ MockReportProvider সফলভাবে ভেরিফাইড")

    # খ) আনরিচেবল LLM API তে ফলব্যাক টেস্ট (Network/Timeout Resilience)
    unreachable_client = OpenAICompatibleProvider(
        api_base="http://127.0.0.1:54321/v1",  # অবাস্তব পোর্ট
        model="llama3-nonexistent",
        timeout_seconds=1.5,
    )
    fb_rep = unreachable_client.generate_report(test_inc, camera_name="Courtyard")
    assert fb_rep is not None
    assert fb_rep.provider == "offline-fallback"
    assert len(fb_rep.recommended_actions) > 0
    logger.info("  ✓ LLM কানেকশন ফেইলিওর ও টাইমআউটে স্বয়ংক্রিয় অফলাইন ফলব্যাক সফলভাবে কার্যকর")

    return True


def test_database_and_worker_integration() -> bool:
    """ধাপ ৩: ডাটাবেজ পারসিসটেন্স এবং ওয়ার্কার ইভেন্ট ইন্টিগ্রেশন পরীক্ষা"""
    logger.info("\n[ধাপ ৩] ডাটাবেজ পারসিসটেন্স ও ওয়ার্কার ইন্টিগ্রেশন পরীক্ষা...")

    # ডাটাবেজ প্রস্তুত
    async def _db_test():
        await init_db()
        async with async_session_maker() as session:
            inc = Incident(
                incident_id="db_rep_inc_001",
                event_type="fall_detected",
                severity="critical",
                track_id=9,
                start_time=time.time() - 5.0,
                last_seen_time=time.time(),
                metadata={"torso_angle": 78.0, "vertical_velocity": 65.0},
            )
            inc.camera_id = "cam_001"

            # ওয়ার্কার সামারি তৈরি
            summary = worker._generate_ai_summary(inc)
            assert len(summary) > 20, "AI সামারি খালি"

            # ডাটাবেজে সংরক্ষণ
            saved = await IncidentRepository.save_or_update(
                session=session,
                incident=inc,
                camera_id="cam_001",
                ai_summary=summary,
            )
            assert saved is not None
            assert saved.ai_summary == summary
            assert "ai_report" in saved.metadata_json

            # পুনরায় পড়া
            fetched = await IncidentRepository.get_by_id(session, "db_rep_inc_001")
            assert fetched is not None
            assert fetched.metadata_json["ai_report"]["risk_score"] > 0.7

    asyncio.run(_db_test())
    logger.info("  ✓ ডাটাবেজে এআই রিপোর্ট ও সামারি পারসিসটেন্স সফল")
    return True


def test_fastapi_report_endpoints() -> bool:
    """ধাপ ৪: FastAPI AI রিপোর্ট এন্ডপয়েন্টস ভেরিফিকেশন (/report, /generate-report, /markdown)"""
    logger.info("\n[ধাপ ৪] FastAPI AI রিপোর্ট এন্ডপয়েন্টস ভেরিফিকেশন...")

    client = TestClient(app)

    # ক) GET /incidents/{id}/report
    res_get = client.get("/incidents/db_rep_inc_001/report")
    assert res_get.status_code == 200, f"GET report failed: {res_get.text}"
    rep_data = res_get.json()
    assert rep_data["incident_id"] == "db_rep_inc_001"
    assert "title" in rep_data and len(rep_data["title"]) > 0
    assert "summary" in rep_data and len(rep_data["summary"]) > 0
    assert len(rep_data["recommended_actions"]) >= 3
    logger.info("  ✓ GET /incidents/{id}/report সফল (পূর্ণাঙ্গ স্ট্রাকচার্ড JSON)")

    # খ) POST /incidents/{id}/generate-report
    res_post = client.post("/incidents/db_rep_inc_001/generate-report?provider=offline")
    assert res_post.status_code == 200, f"POST generate-report failed: {res_post.text}"
    regen_data = res_post.json()
    assert regen_data["incident_id"] == "db_rep_inc_001"
    logger.info("  ✓ POST /incidents/{id}/generate-report সফল (অন-ডিমান্ড পুনর্জন্ম)")

    # গ) GET /incidents/{id}/report/markdown
    res_md = client.get("/incidents/db_rep_inc_001/report/markdown")
    assert res_md.status_code == 200, f"GET markdown failed: {res_md.text}"
    assert "text/plain" in res_md.headers.get("content-type", "")
    md_content = res_md.text
    assert "# 📋 Dekhbal.ai — ইনসিডেন্ট রিপোর্ট #db_rep_inc_001" in md_content
    assert "Standard Operating Procedure" in md_content
    logger.info("  ✓ GET /incidents/{id}/report/markdown সফল (প্রিন্ট/ডাউনলোড উপযোগী)")

    return True


def main():
    logger.info("=" * 70)
    logger.info("  Dekhbal.ai — Phase 15: LLM-Powered AI Incident Reports")
    logger.info("=" * 70)

    try:
        assert test_offline_report_generator() is True
        assert test_llm_providers_and_fallback() is True
        assert test_database_and_worker_integration() is True
        assert test_fastapi_report_endpoints() is True

        logger.success("\n🎉 PHASE 15 সফলভাবে সম্পূর্ণ ও ভেরিফাইড হয়েছে! (LLM Reports + Resilient Fallback + Diagnostic Metrics + SOP Checklist + Export)")
        sys.exit(0)
    except AssertionError as e:
        logger.error(f"\n❌ Phase 15 ভেরিফিকেশন ব্যর্থ: {e}")
        sys.exit(1)
    except Exception as ex:
        logger.error(f"\n❌ অপ্রত্যাশিত ত্রুটি: {ex}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
