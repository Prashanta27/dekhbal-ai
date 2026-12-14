#!/usr/bin/env python3
"""Dekhbal.ai — Phase 8 Test & Server Script (FastAPI Backend + Worker + Stream)

Plan Part 10 & 14 (Phase 8):
  - FastAPI সার্ভার চালু করা (Uvicorn)
  - ব্যাকগ্রাউন্ডে CV Pipeline Worker (Detection, Tracking, Pose, EventEngine) সচল থাকা
  - /health, /cameras, /zones, /events, /incidents, /analytics/summary এন্ডপয়েন্ট রেসপন্স করা
  - /video_feed দিয়ে লাইভ MJPEG অ্যানোটেটেড ভিডিও স্ট্রিমিং পরীক্ষা

ব্যবহার:
  # ১. সম্পূর্ণ স্বয়ংক্রিয় টেস্ট (End-to-end API & Streaming ভেরিফিকেশন):
  python scripts/run_phase8.py

  # ২. লাইভ ব্যাকএন্ড সার্ভার চালু রাখা (পোস্টম্যান বা ব্রাউজারে টেস্টের জন্য):
  python scripts/run_phase8.py --server
"""

import argparse
import shutil
import sys
import threading
import time
from pathlib import Path

import httpx
import uvicorn
from loguru import logger

# Windows কনসোলে UTF-8 এনকোডিং ফিক্স
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

# Project root path
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

from campusshield.api.app import app, worker
from campusshield.config.settings import settings


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Dekhbal.ai — Phase 8: FastAPI Wiring & Background Video Worker",
    )
    parser.add_argument(
        "--server",
        action="store_true",
        help="সার্ভার একটানা চালু রাখো (পোস্টম্যান/ব্রাউজার টেস্টের জন্য)",
    )
    parser.add_argument(
        "--host",
        type=str,
        default=settings.api.host,
        help="FastAPI হোস্ট (ডিফল্ট 127.0.0.1)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=settings.api.port,
        help="FastAPI পোর্ট (ডিফল্ট 8000)",
    )
    parser.add_argument(
        "--source",
        type=str,
        default=None,
        help="ভিডিও সোর্স পাথ (None হলে settings.api.default_source)",
    )
    parser.add_argument(
        "--test-duration",
        type=float,
        default=12.0,
        help="টেস্ট চলাকালে ওয়ার্কার চলার সময় (সেকেন্ডে)",
    )
    return parser.parse_args()


class UvicornServerThread(threading.Thread):
    """ব্যাকগ্রাউন্ড থ্রেডে Uvicorn সার্ভার পরিচালনা"""

    def __init__(self, host: str, port: int):
        super().__init__(name="Uvicorn-Server-Thread", daemon=True)
        self.host = host
        self.port = port
        config = uvicorn.Config(
            app=app,
            host=self.host,
            port=self.port,
            log_level="warning",
            loop="asyncio",
        )
        self.server = uvicorn.Server(config)

    def run(self):
        self.server.run()

    def stop(self):
        self.server.should_exit = True


def run_phase8_verification(host: str, port: int, source: str | None, test_duration: float) -> bool:
    """Phase 8 এন্ড-টু-এন্ড অটোমেটেড ভেরিফিকেশন টেস্ট"""
    logger.info("=" * 65)
    logger.info("  Dekhbal.ai — Phase 8: FastAPI Backend & Live Streaming")
    logger.info("=" * 65)

    if source:
        worker.source_uri = source

    base_url = f"http://{host}:{port}"
    logger.info(f"১. Uvicorn ব্যাকগ্রাউন্ড সার্ভার চালু হচ্ছে: {base_url}")
    server_thread = UvicornServerThread(host=host, port=port)
    server_thread.start()

    # সার্ভার প্রস্তুত হওয়া পর্যন্ত অপেক্ষা
    time.sleep(2.0)

    client = httpx.Client(base_url=base_url, timeout=10.0)
    all_tests_passed = True

    try:
        # ─── Test 1: GET /health ─────────────────────────────
        logger.info("\n[Test 1] GET /health পরীক্ষা...")
        resp = client.get("/health")
        assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
        health_data = resp.json()
        logger.info(f"  ✓ Status: {health_data.get('status')}")
        logger.info(f"  ✓ Version: {health_data.get('version')}")
        logger.info(f"  ✓ Worker Running: {health_data.get('worker_running')}")
        assert health_data.get("status") == "ok"

        # ─── Test 2: CV Worker ফ্রেম প্রসেসিং ──────────────────
        logger.info(f"\n[Test 2] CV পাইপলাইন ওয়ার্কারকে {test_duration:.0f} সেকেন্ড ফ্রেম প্রসেস করতে দেওয়া হচ্ছে...")
        start_wait = time.time()
        while time.time() - start_wait < test_duration:
            time.sleep(1.0)
            h = client.get("/health").json()
            sys.stdout.write(f"\r  Frames processed: {h.get('frames_processed', 0)} | FPS: {h.get('fps', 0.0):.1f} | Active Tracks: {h.get('active_tracks', 0)}")
            sys.stdout.flush()
        print()

        h_after = client.get("/health").json()
        frames_proc = h_after.get("frames_processed", 0)
        logger.info(f"  ✓ মোট প্রসেস হওয়া ফ্রেম: {frames_proc}")
        assert frames_proc > 0, "কোনো ফ্রেম প্রসেস হয়নি!"

        # ─── Test 3: GET /cameras ────────────────────────────
        logger.info("\n[Test 3] GET /cameras পরীক্ষা...")
        resp = client.get("/cameras")
        assert resp.status_code == 200
        cameras = resp.json()
        logger.info(f"  ✓ ক্যামেরা সংখ্যা: {len(cameras)} ({cameras[0]['name']})")
        assert len(cameras) >= 1

        # ─── Test 4: GET /zones & POST /zones ────────────────
        logger.info("\n[Test 4] GET /zones ও POST /zones পরীক্ষা...")
        resp = client.get("/zones")
        assert resp.status_code == 200
        initial_zones = resp.json()
        logger.info(f"  ✓ প্রারম্ভিক জোন সংখ্যা: {len(initial_zones)}")

        # নতুন জোন যোগ করা (Dynamic Zone Creation)
        new_zone_payload = {
            "name": "Warehouse Loading Dock",
            "polygon": [[100, 100], [400, 100], [400, 400], [100, 400]],
            "zone_type": "restricted",
            "severity": "critical",
            "debounce_frames": 3,
        }
        post_resp = client.post("/zones", json=new_zone_payload)
        assert post_resp.status_code == 201
        created_zone = post_resp.json()
        logger.info(f"  ✓ নতুন জোন তৈরি সফল: '{created_zone['name']}' (ID: {created_zone['zone_id']})")

        resp_after_zone = client.get("/zones")
        assert len(resp_after_zone.json()) == len(initial_zones) + 1

        # ─── Test 5: GET /events ─────────────────────────────
        logger.info("\n[Test 5] GET /events পরীক্ষা...")
        resp = client.get("/events?limit=10")
        assert resp.status_code == 200
        events = resp.json()
        logger.info(f"  ✓ কাঁচা ইভেন্ট রেকর্ড সংখ্যা: {len(events)}")

        # ─── Test 6: GET /incidents ──────────────────────────
        logger.info("\n[Test 6] GET /incidents পরীক্ষা...")
        resp = client.get("/incidents")
        assert resp.status_code == 200
        incidents = resp.json()
        logger.info(f"  ✓ ইনসিডেন্ট সংখ্যা: {len(incidents)}")
        if incidents:
            sample_inc = incidents[0]
            logger.info(f"  ✓ সাম্প্রতিক ইনসিডেন্ট #{sample_inc['incident_id']}: {sample_inc['event_type']} ({sample_inc['severity']})")
            logger.info(f"  ✓ AI Summary: {sample_inc.get('ai_summary')}")

            # PATCH /incidents/{id} স্ট্যাটাস আপডেট পরীক্ষা
            logger.info(f"  ✓ PATCH /incidents/{sample_inc['incident_id']} স্ট্যাটাস আপডেট পরীক্ষা...")
            patch_resp = client.patch(
                f"/incidents/{sample_inc['incident_id']}",
                json={"status": "RESOLVED"},
            )
            assert patch_resp.status_code == 200
            assert patch_resp.json()["status"] == "RESOLVED"
            logger.info(f"  ✓ ইনসিডেন্ট #{sample_inc['incident_id']} সফলভাবে RESOLVED করা হয়েছে")

        # ─── Test 7: GET /analytics/summary ──────────────────
        logger.info("\n[Test 7] GET /analytics/summary পরীক্ষা...")
        resp = client.get("/analytics/summary")
        assert resp.status_code == 200
        analytics = resp.json()
        logger.info(f"  ✓ Total Incidents: {analytics['total_incidents']}")
        logger.info(f"  ✓ Active: {analytics['active_incidents']}, Resolved: {analytics['resolved_incidents']}")
        logger.info(f"  ✓ By Severity: {analytics['by_severity']}")
        logger.info(f"  ✓ By Type: {analytics['by_type']}")

        # ─── Test 8: GET /video_feed (MJPEG Stream) ──────────
        logger.info("\n[Test 8] GET /video_feed লাইভ MJPEG স্ট্রিমিং পরীক্ষা...")
        output_dir = project_root / "output"
        output_dir.mkdir(exist_ok=True)
        sample_img_path = output_dir / "phase8_stream_sample.jpg"

        # Streaming request
        with client.stream("GET", "/video_feed") as stream_resp:
            assert stream_resp.status_code == 200
            c_type = stream_resp.headers.get("content-type", "")
            logger.info(f"  ✓ Content-Type: {c_type}")
            assert "multipart/x-mixed-replace" in c_type

            # বাফার থেকে ফ্রেম খোঁজা
            chunk_buffer = b""
            jpeg_found = False

            for chunk in stream_resp.iter_bytes():
                chunk_buffer += chunk
                # JPEG স্টার্ট ও এন্ড মার্কার
                start_idx = chunk_buffer.find(b"\xff\xd8")
                end_idx = chunk_buffer.find(b"\xff\xd9")
                if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
                    jpeg_bytes = chunk_buffer[start_idx : end_idx + 2]
                    with open(sample_img_path, "wb") as f:
                        f.write(jpeg_bytes)
                    logger.info(f"  ✓ লাইভ স্ট্রিম থেকে ফ্রেম সফলভাবে ডিকোড ও সেভ হয়েছে ({len(jpeg_bytes):,} bytes)")
                    logger.info(f"  ✓ সেভ পাথ: {sample_img_path}")
                    jpeg_found = True
                    break

            assert jpeg_found, "MJPEG স্ট্রিম থেকে কোনো ভ্যালিড JPEG ফ্রেম পাওয়া যায়নি!"

            # Brain artifact ফোল্ডারে কপি করা
            artifact_dir = Path(r"C:\Users\HP\.gemini\antigravity\brain\cb594974-ae0a-40fe-a114-dbe39d386f07")
            if artifact_dir.exists() and sample_img_path.exists():
                artifact_dest = artifact_dir / "phase8_stream_sample.jpg"
                shutil.copy(sample_img_path, artifact_dest)
                logger.info(f"  ✓ Brain Artifact-এ ফ্রেম যুক্ত হয়েছে: {artifact_dest.name}")

    except Exception as e:
        logger.error(f"❌ টেস্ট ব্যর্থ হয়েছে: {e}", exc_info=True)
        all_tests_passed = False
    finally:
        client.close()
        logger.info("\nসার্ভার বন্ধ করা হচ্ছে...")
        server_thread.stop()
        time.sleep(1.0)

    return all_tests_passed


def main():
    args = parse_args()

    if args.server:
        # লাইভ সার্ভার মোড
        logger.info(f"Dekhbal.ai — লাইভ FastAPI সার্ভার শুরু হচ্ছে http://{args.host}:{args.port}")
        logger.info("Docs দেখতে ভিজিট করুন: http://127.0.0.1:8000/docs")
        logger.info("Live Video Feed: http://127.0.0.1:8000/video_feed")
        if args.source:
            worker.source_uri = args.source
        uvicorn.run(app, host=args.host, port=args.port, log_level="info")
    else:
        # স্বয়ংক্রিয় টেস্ট মোড
        success = run_phase8_verification(
            host=args.host,
            port=args.port,
            source=args.source,
            test_duration=args.test_duration,
        )
        if success:
            logger.success("\n🎉 PHASE 8 সফলভাবে সম্পূর্ণ ও ভেরিফাইড হয়েছে! (FastAPI + CV Worker + MJPEG Feed)")
            sys.exit(0)
        else:
            logger.error("\n❌ PHASE 8 টেস্টে ত্রুটি পাওয়া গেছে।")
            sys.exit(1)


if __name__ == "__main__":
    main()
