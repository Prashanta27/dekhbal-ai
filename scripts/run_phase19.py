#!/usr/bin/env python3
"""Dekhbal.ai — Phase 19 Verification Script (Visual Zone Editor & Camera Fleet Health Watchdog)

Checks:
1. SingleCameraPipeline health watchdog state transitions (STOPPED, INITIALIZING, ONLINE, DEGRADED, OFFLINE)
2. Clean raw frame snapshot encoding & native resolution metadata (get_latest_raw_snapshot)
3. FastAPI /api/cameras/health, /api/cameras/{id}/snapshot, /api/cameras/{id}/restart
4. Custom polygon zone submission from Visual Zone Editor (POST /api/cameras/{id}/zones -> custom)
"""

import sys
import time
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
from campusshield.cv.multi_camera import SingleCameraPipeline


def test_camera_health_state_machine() -> bool:
    """ধাপ ১: ক্যামেরা হেলথ ওয়াচডগ স্টেট মেশিন ও র-ফ্রেম স্ন্যাপশট পরীক্ষা"""
    logger.info("\n[ধাপ ১] ক্যামেরা হেলথ ওয়াচডগ ও র-স্ন্যাপশট পরীক্ষা...")

    pipe = SingleCameraPipeline(
        camera_id="cam_health_test",
        name="Health Watchdog Unit",
        source_uri="output/sample_test.mp4",
    )

    # ১. স্টপড অবস্থা
    assert pipe.get_health_detail()["health_status"] == "STOPPED"

    # ২. রানিং কিন্তু ফ্রেম আসেনি -> INITIALIZING
    pipe._is_running = True
    pipe._stream_started_at = time.time()
    assert pipe.get_health_detail()["health_status"] == "INITIALIZING"

    # ৩. সাম্প্রতিক ফ্রেম + র-ফ্রেম -> ONLINE ও পরিষ্কার JPEG স্ন্যাপশট
    dummy_frame = np.zeros((720, 1280, 3), dtype=np.uint8)
    dummy_frame[:] = (30, 40, 50)
    pipe._latest_raw_frame = dummy_frame
    pipe._frame_resolution = (1280, 720)
    pipe._last_frame_at = time.time()
    pipe._fps = 12.5
    h_online = pipe.get_health_detail(stall_threshold_sec=10.0)
    assert h_online["health_status"] == "ONLINE"
    assert h_online["resolution"] == {"width": 1280, "height": 720}

    snap_bytes, (w, h) = pipe.get_latest_raw_snapshot()
    assert snap_bytes is not None and len(snap_bytes) > 1000
    assert (w, h) == (1280, 720)

    # ৪. ফ্রেম ৬ সেকেন্ড পুরনো -> DEGRADED
    pipe._last_frame_at = time.time() - 6.0
    assert pipe.get_health_detail(stall_threshold_sec=10.0)["health_status"] == "DEGRADED"

    # ৫. ফ্রেম ১২ সেকেন্ড পুরনো বা ৩+ ত্রুটি -> OFFLINE
    pipe._last_frame_at = time.time() - 12.0
    assert pipe.get_health_detail(stall_threshold_sec=10.0)["health_status"] == "OFFLINE"

    pipe.clip_recorder.close()
    logger.info("  ✓ হেলথ স্টেট মেশিন (STOPPED/INITIALIZING/ONLINE/DEGRADED/OFFLINE) ও 1280x720 র-স্ন্যাপশট সফল")
    return True


def test_fastapi_phase19_endpoints() -> bool:
    """ধাপ ২: FastAPI Fleet Health, Snapshot, Restart এবং Custom Visual Polygon API পরীক্ষা"""
    logger.info("\n[ধাপ ২] FastAPI Phase 19 এন্ডপয়েন্টস পরীক্ষা...")

    client = TestClient(app)

    # ক) GET /api/cameras/health
    r_health = client.get("/api/cameras/health")
    assert r_health.status_code == 200, r_health.text
    hd = r_health.json()
    assert "summary" in hd and "cameras" in hd
    assert hd["summary"]["total"] >= 3
    logger.info(f"  ✓ GET /api/cameras/health সফল ({hd['summary']['total']}টি ক্যামেরা পর্যবেক্ষণে)")

    # খ) GET /api/cameras/cam_001/snapshot
    r_snap = client.get("/api/cameras/cam_001/snapshot")
    assert r_snap.status_code == 200, r_snap.text
    assert r_snap.headers.get("content-type") == "image/jpeg"
    assert "x-frame-width" in r_snap.headers and "x-frame-height" in r_snap.headers
    assert len(r_snap.content) > 1000
    logger.info(
        f"  ✓ GET /api/cameras/cam_001/snapshot সফল "
        f"({r_snap.headers['x-frame-width']}x{r_snap.headers['x-frame-height']}, {len(r_snap.content)} bytes)"
    )

    # গ) Visual Canvas Custom Polygon জোন সেভ ও ক্লিয়ার
    custom_poly = [[120, 180], [500, 180], [520, 440], [100, 440]]
    r_zone = client.post(
        "/api/cameras/cam_001/zones",
        json={
            "is_active": True,
            "zone_preset": "custom",
            "name": "Visual Canvas Drawn Bay",
            "severity": "critical",
            "polygon": custom_poly,
        },
    )
    assert r_zone.status_code == 200, r_zone.text
    zd = r_zone.json()
    assert zd["is_zone_active"] is True
    assert zd["zones"][0]["name"] == "Visual Canvas Drawn Bay"
    assert zd["zones"][0]["polygon"] == [tuple(p) for p in custom_poly] or zd["zones"][0]["polygon"] == custom_poly

    # পরিষ্কার অবস্থায় ফিরিয়ে আনা
    r_clear = client.delete("/api/cameras/cam_001/zones")
    assert r_clear.status_code == 200 and r_clear.json()["is_zone_active"] is False
    logger.info("  ✓ Visual Canvas Custom Polygon সেভ ও ক্লিয়ারিং সফল")

    # ঘ) POST /api/cameras/cam_001/restart
    r_restart = client.post("/api/cameras/cam_001/restart")
    assert r_restart.status_code == 200, r_restart.text
    assert r_restart.json()["status"] == "success"
    worker.stop()
    logger.info("  ✓ POST /api/cameras/cam_001/restart সফল")

    return True


def main() -> None:
    logger.info("=" * 72)
    logger.info("  Dekhbal.ai — Phase 19: Visual Zone Editor & Camera Fleet Health")
    logger.info("=" * 72)

    try:
        assert test_camera_health_state_machine() is True
        assert test_fastapi_phase19_endpoints() is True

        logger.success(
            "\n🎉 PHASE 19 সম্পূর্ণভাবে ভেরিফাইড ও প্রোডাকশন-রেডি! "
            "(Visual Polygon Canvas + Camera Health Watchdog + Fleet Management)"
        )
        sys.exit(0)
    except AssertionError as e:
        logger.error(f"\n❌ Phase 19 ভেরিফিকেশন ব্যর্থ: {e}")
        sys.exit(1)
    except Exception as ex:
        logger.error(f"\n❌ অপ্রত্যাশিত ত্রুটি: {ex}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
