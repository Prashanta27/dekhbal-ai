#!/usr/bin/env python3
"""Dekhbal.ai — Phase 22 Verification Script
(Spatial Motion Heatmap Analytics & After-Hours Curfew Escalation)

Checks:
1. MotionHeatmapTracker: grid accumulation, decay, normalized hotspots, JET overlay & reset
2. CurfewManager: overnight wraparound windows, weekday filtering, severity escalation & OfflineReportProvider tag
3. FastAPI /api/analytics/heatmap*, /api/security/curfew endpoints via TestClient
"""

import datetime
import sys
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient
from loguru import logger

# Windows কনসোলে UTF-8 এনকোডিং ফিক্স
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

from campusshield.api.app import app, worker
from campusshield.cv.detector import Detection, FrameDetections
from campusshield.cv.heatmap import MotionHeatmapTracker
from campusshield.events.incident import Incident
from campusshield.reports.providers import OfflineReportProvider
from campusshield.security.curfew import CurfewManager


def test_motion_heatmap_tracker() -> bool:
    """ধাপ ১: MotionHeatmapTracker গ্রিড, হটস্পট, ওভারলে এবং রিসেট"""
    logger.info("\n[ধাপ ১] MotionHeatmapTracker স্পেশাল অ্যানালিটিক্স পরীক্ষা...")

    hm = MotionHeatmapTracker(cols=16, rows=12, decay_factor=0.99, overlay_enabled=False)
    det_center = Detection(bbox=(280, 200, 360, 280), confidence=0.92, track_id=1)  # ~(320, 240)
    det_edge = Detection(bbox=(10, 10, 50, 90), confidence=0.88, track_id=2)       # ~(30, 50)

    # কেন্দ্রে বেশি ট্রাফিক এবং কোণায় কম ট্রাফিক যোগ
    for _ in range(5):
        hm.update(FrameDetections(detections=[det_center]), frame_width=640, frame_height=480)
    hm.update(FrameDetections(detections=[det_edge]), frame_width=640, frame_height=480)

    snap = hm.get_snapshot(top_k=3)
    assert snap["cols"] == 16 and snap["rows"] == 12
    assert snap["total_samples"] == 6
    assert snap["area_coverage_pct"] > 0.0
    assert len(snap["hotspots"]) >= 1
    assert snap["hotspots"][0]["intensity"] == 1.0

    # overlay_enabled=False -> ফ্রেম অপরিবর্তিত
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    assert np.array_equal(hm.render_overlay(frame), frame)

    # overlay_enabled=True -> হটস্পট অঞ্চলে JET কালারম্যাপ ব্লেন্ড হবে
    hm.set_overlay(enabled=True, alpha=0.45)
    blended = hm.render_overlay(frame)
    assert not np.array_equal(blended, frame)
    assert np.any(blended[220:260, 300:340] > 0)

    # রিসেট -> সব সেল শূন্য
    hm.reset()
    snap_after = hm.get_snapshot()
    assert snap_after["total_samples"] == 0
    assert snap_after["hotspots"] == []

    logger.success("  ✓ MotionHeatmapTracker গ্রিড, হটস্পট ও JET ওভারলে সঠিক ✅")
    return True


def test_curfew_manager_and_report() -> bool:
    """ধাপ ২: CurfewManager রাত-পেরোনো শিডিউল, Severity এসক্যালেশন ও রিপোর্ট ট্যাগ"""
    logger.info("\n[ধাপ ২] CurfewManager ও আফটার-আওয়ার্স এসক্যালেশন পরীক্ষা...")

    # সোম-শুক্র [0..4], রাত 22:00 -> সকাল 06:00
    cm = CurfewManager(enabled=True, start_time="22:00", end_time="06:00", active_days=[0, 1, 2, 3, 4])

    mon_night = datetime.datetime(2026, 12, 7, 23, 15)  # Monday 23:15
    tue_early = datetime.datetime(2026, 12, 8, 2, 30)   # Tuesday 02:30 (Monday night wraparound)
    wed_noon = datetime.datetime(2026, 12, 9, 13, 0)    # Wednesday 13:00
    sat_early = datetime.datetime(2026, 12, 12, 3, 0)   # Saturday 03:00 (Friday night wraparound)
    sat_night = datetime.datetime(2026, 12, 12, 23, 0)  # Saturday 23:00 (not in active_days)

    assert cm.is_curfew_active(mon_night) is True
    assert cm.is_curfew_active(tue_early) is True
    assert cm.is_curfew_active(wed_noon) is False
    assert cm.is_curfew_active(sat_early) is True
    assert cm.is_curfew_active(sat_night) is False

    # ইনসিডেন্ট Severity এসক্যালেশন যাচাই (high -> critical)
    inc = Incident(
        incident_id="curfew_001",
        event_type="restricted_entry",
        rule_name="ZoneRule",
        severity="high",
        track_id=4,
        metadata={"zone_name": "Chemical Vault", "zone_id": "z1"},
    )
    escalated = cm.apply_to_incident(inc, now=mon_night)
    assert escalated is True
    assert inc.severity == "critical"
    assert inc.metadata["curfew_active"] is True
    assert inc.metadata["severity_escalated_from"] == "high"

    # OfflineReportProvider কারফিউ ফ্যাক্ট অন্তর্ভুক্তি যাচাই
    rep = OfflineReportProvider().generate_report(inc, camera_name="Lab Vault")
    assert any("কারফিউ" in f for f in rep.observable_facts)

    # বন্ধ থাকলে অপরিবর্তিত
    cm_off = CurfewManager(enabled=False, start_time="22:00", end_time="06:00")
    inc2 = Incident(incident_id="curfew_002", event_type="restricted_entry", severity="high")
    assert cm_off.apply_to_incident(inc2, now=mon_night) is False
    assert inc2.severity == "high"

    logger.success("  ✓ CurfewManager ওভারনাইট উইন্ডো, উইকডে ফিল্টার ও এসক্যালেশন সঠিক ✅")
    return True


def test_phase22_endpoints() -> bool:
    """ধাপ ৩: FastAPI /api/analytics/heatmap* ও /api/security/curfew পরীক্ষা"""
    logger.info("\n[ধাপ ৩] FastAPI Phase 22 Heatmap & Curfew এন্ডপয়েন্ট পরীক্ষা...")

    orig_curfew = worker.curfew_manager.get_config()

    with TestClient(app) as client:
        # ১. Heatmap GET & Overlay PUT & Reset POST
        r_hm = client.get("/api/analytics/heatmap?camera_id=cam_001")
        assert r_hm.status_code == 200, r_hm.text
        hm_data = r_hm.json()
        assert hm_data["camera_id"] == "cam_001"
        assert len(hm_data["grid"]) == hm_data["rows"]

        r_ov = client.put("/api/analytics/heatmap/overlay", json={"enabled": True, "camera_id": "cam_001"})
        assert r_ov.status_code == 200, r_ov.text
        assert r_ov.json()["overlay_enabled"] is True

        r_ov_off = client.put("/api/analytics/heatmap/overlay", json={"enabled": False, "camera_id": "cam_001"})
        assert r_ov_off.status_code == 200

        r_rst = client.post("/api/analytics/heatmap/reset?camera_id=cam_001")
        assert r_rst.status_code == 200 and r_rst.json()["status"] == "reset"

        # ২. Curfew GET & PUT + অবৈধ সময় গার্ড
        r_cg = client.get("/api/security/curfew")
        assert r_cg.status_code == 200, r_cg.text

        r_bad = client.put("/api/security/curfew", json={"enabled": True, "start_time": "25:99"})
        assert r_bad.status_code == 400

        r_cp = client.put(
            "/api/security/curfew",
            json={
                "enabled": True,
                "start_time": "21:30",
                "end_time": "05:30",
                "active_days": [0, 1, 2, 3, 4],
            },
        )
        assert r_cp.status_code == 200, r_cp.text
        upd = r_cp.json()["config"]
        assert upd["enabled"] is True
        assert upd["start_time"] == "21:30"
        assert upd["active_days"] == [0, 1, 2, 3, 4]

        # পূর্বের কারফিউ কনফিগারেশন পুনরুদ্ধার
        r_restore = client.put(
            "/api/security/curfew",
            json={
                "enabled": orig_curfew["enabled"],
                "start_time": orig_curfew["start_time"],
                "end_time": orig_curfew["end_time"],
                "active_days": orig_curfew["active_days"],
            },
        )
        assert r_restore.status_code == 200

    logger.success("  ✓ Phase 22 FastAPI এন্ডপয়েন্ট ও DB পুনরুদ্ধার সফল ✅")
    return True


def main() -> int:
    logger.info("=" * 64)
    logger.info("🚀 Dekhbal.ai — Phase 22 Verification Suite")
    logger.info("=" * 64)

    ok = (
        test_motion_heatmap_tracker()
        and test_curfew_manager_and_report()
        and test_phase22_endpoints()
    )
    if ok:
        logger.success("\n🎉 Phase 22-এর সব পরীক্ষা সফলভাবে পাস করেছে!")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
