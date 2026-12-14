#!/usr/bin/env python3
"""Dekhbal.ai — Phase 11 Verification Script (Incident Clip Saving)

Plan Part 14: Phase 11 — "Incident clip সংরক্ষণ | event trigger হলে ৫-১০ সেকেন্ডের ক্লিপ সেভ হচ্ছে কি না"
- Unit test: ClipRecorder circular buffer, snapshot creation, and MP4 generation
- End-to-End test: Live video processing, automatic clip trigger on incident, database clip_reference persistence, and HTTP video streaming
"""

import argparse
import asyncio
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

import cv2
import httpx
import numpy as np
from loguru import logger
from sqlalchemy import select

# Windows কনসোলে UTF-8 এনকোডিং ফিক্স
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

# Project root path
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

from campusshield.config.settings import settings
from campusshield.database.connection import async_session_maker, close_db, init_db
from campusshield.database.models import IncidentModel
from campusshield.database.repository import IncidentRepository
from campusshield.events.incident import Incident, IncidentStatus
from campusshield.storage.clip_recorder import ClipRecorder
from scripts.run_phase8 import UvicornServerThread


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Dekhbal.ai — Phase 11: Incident Clip Saving Verification",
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
        default=8003,  # আলাদা পোর্ট যাতে কোনো সংঘাত না হয়
        help="FastAPI পোর্ট (ডিফল্ট 8003)",
    )
    parser.add_argument(
        "--test-duration",
        type=float,
        default=12.0,
        help="লাইভ ভিডিও টেস্ট সময় (সেকেন্ডে)",
    )
    return parser.parse_args()


def test_clip_recorder_unit() -> bool:
    """ধাপ ১: ClipRecorder ইউনিটি টেস্ট (সার্কুলার বাফার + MP4 ও স্ন্যাপশট এক্সপোর্ট)"""
    logger.info("\n[ধাপ ১] ClipRecorder ইউনিট টেস্ট পরিচালনা...")
    temp_dir = Path(tempfile.mkdtemp(prefix="cs_clip_test_"))
    clips_dir = temp_dir / "clips"
    snaps_dir = temp_dir / "snaps"

    try:
        recorder = ClipRecorder(
            clips_dir=clips_dir,
            snapshots_dir=snaps_dir,
            pre_buffer_seconds=1.5,
            post_buffer_seconds=1.5,
            fps=15.0,
        )

        h, w = 480, 640
        now = time.time()

        # ১৫টি প্রি-ফ্রেম ফিড করা (বাফারে জমা হবে)
        for i in range(15):
            frame = np.full((h, w, 3), (i * 15, 100, 150), dtype=np.uint8)
            cv2.putText(frame, f"Pre-Frame {i}", (50, 100), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2)
            recorder.add_frame(frame, now + i * 0.06, i)

        # ইনসিডেন্ট তৈরি ও রেকর্ডিং ট্রিগার
        test_inc = Incident(
            incident_id="inc_unit_test_01",
            event_type="fall_detected",
            severity="critical",
            confidence=0.95,
        )

        triggered = recorder.trigger_recording(test_inc, "cam_001")
        assert triggered is True, "Recording should be triggered"
        assert recorder.active_recordings_count == 1

        # ৩০টি পোস্ট-ফ্রেম ফিড করা (সেশন পূর্ণ হয়ে এক্সপোর্ট হবে)
        for i in range(15, 45):
            frame = np.full((h, w, 3), (180, 50, i * 4), dtype=np.uint8)
            cv2.putText(frame, f"Post-Frame {i}", (50, 100), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 255), 2)
            recorder.add_frame(frame, now + i * 0.06, i)

        # এক্সপোর্ট সম্পন্ন হওয়ার জন্য অপেক্ষা
        time.sleep(2.0)
        recorder.flush_active_sessions()

        expected_clip = clips_dir / "inc_unit_test_01.mp4"
        expected_snap = snaps_dir / "inc_unit_test_01.jpg"

        assert expected_clip.exists(), f"Clip file not found: {expected_clip}"
        assert expected_snap.exists(), f"Snapshot file not found: {expected_snap}"

        clip_size = expected_clip.stat().st_size
        snap_size = expected_snap.stat().st_size
        logger.info(f"  ✓ MP4 ক্লিপ তৈরি সফল: {expected_clip.name} ({clip_size} bytes)")
        logger.info(f"  ✓ JPEG স্ন্যাপশট তৈরি সফল: {expected_snap.name} ({snap_size} bytes)")
        assert clip_size > 5000, "MP4 file size should be substantial"
        assert snap_size > 1000, "Snapshot file size should be substantial"

        # OpenCV দিয়ে ক্লিপ ভেরিফিকেশন (ফ্রেম রিড টেস্ট)
        cap = cv2.VideoCapture(str(expected_clip))
        assert cap.isOpened(), "Could not open generated MP4 clip with OpenCV"
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        clip_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        clip_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        cap.release()

        logger.info(f"  ✓ OpenCV ক্লিপ ভেরিফিকেশন: {frame_count} frames, {clip_w}x{clip_h} pixels")
        assert frame_count >= 30, f"Expected at least 30 frames, got {frame_count}"
        assert clip_w == w and clip_h == h, "Dimensions mismatch"

        recorder.close()
        logger.info("  ✓ ClipRecorder ইউনিট টেস্ট সফলভাবে পাস করেছে ✅")
        return True

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


async def verify_phase11_fullstack(host: str, port: int, test_duration: float) -> bool:
    """ধাপ ২: ফুল-স্ট্যাক লাইভ পাইপলাইন ও ক্লিপ স্ট্রিমিং ভেরিফিকেশন"""
    logger.info("=" * 70)
    logger.info("  Dekhbal.ai — Phase 11: Incident Clip Saving Verification")
    logger.info("=" * 70)

    # ১. ইউনিট টেস্ট
    assert test_clip_recorder_unit() is True

    # ২. ডাটাবেজ ইনিশিয়ালাইজেশন
    logger.info("\n[ধাপ ২] ডাটাবেজ ইনিশিয়ালাইজ করা...")
    await init_db()

    # ৩. Uvicorn সার্ভার চালু
    logger.info(f"\n[ধাপ ৩] FastAPI সার্ভার চালু হচ্ছে (http://{host}:{port})...")
    server_thread = UvicornServerThread(host=host, port=port)
    server_thread.start()
    time.sleep(2.5)

    base_url = f"http://{host}:{port}"
    client = httpx.Client(base_url=base_url, timeout=12.0)

    try:
        # ৪. লাইভ ভিডিও প্রসেসিং চলাকালে অপেক্ষা (যাতে ঘটনা ঘটে এবং ক্লিপ রেকর্ড হয়)
        logger.info(f"\n[ধাপ ৪] লাইভ ভিডিও প্রসেসিং ও ক্লিপ রেকর্ডিং পর্যবেক্ষণ ({test_duration}s)...")
        time.sleep(test_duration)

        # ৫. হেলথ এন্ডপয়েন্টে ক্লিপ পরিসংখ্যান চেক
        resp_health = client.get("/health")
        assert resp_health.status_code == 200
        health = resp_health.json()
        logger.info(
            f"  ✓ GET /health: WorkerRunning={health['worker_running']} | "
            f"ClipsSaved={health.get('clips_saved', 0)} | "
            f"SnapshotsSaved={health.get('snapshots_saved', 0)}"
        )

        # ৬. ইনসিডেন্ট তালিকা কোয়েরি
        logger.info("\n[ধাপ ৫] ডাটাবেজ থেকে ইনসিডেন্ট ও ক্লিপ রেফারেন্স পরীক্ষা...")
        live_incs = []
        for _ in range(25):
            resp_inc = client.get("/incidents")
            assert resp_inc.status_code == 200
            incs = resp_inc.json()
            live_incs = [i for i in incs if i["incident_id"] != "inc_phase9_test"]
            if live_incs:
                break
            time.sleep(1.0)

        logger.info(f"  ✓ মোট ইনসিডেন্ট উপলব্ধ: {len(incs)}টি (লাইভ: {len(live_incs)}টি)")
        assert len(live_incs) > 0, "লাইভ ভিডিও প্রসেসিং থেকে কোনো নতুন ইনসিডেন্ট তৈরি হয়নি"

        # ক্লিপ রেফারেন্স প্রাপ্ত ইনসিডেন্ট বাছাই
        target_inc = live_incs[0]
        inc_id = target_inc["incident_id"]
        logger.info(f"  পরীক্ষা করা হচ্ছে লাইভ Incident #{inc_id} (Type: {target_inc['event_type']})...")

        # ক্লিপ এক্সপোর্ট সম্পন্ন হওয়া পর্যন্ত অপেক্ষা (সর্বোচ্চ ১৫ সেকেন্ড)
        clip_path = settings.clip.clips_dir / f"{inc_id}.mp4"
        snap_path = settings.clip.snapshots_dir / f"{inc_id}.jpg"

        for _ in range(30):
            if clip_path.exists() and snap_path.exists():
                break
            time.sleep(0.5)

        logger.info(f"  ✓ লোকাল ডিস্কে ক্লিপ ফাইল: {clip_path} (Exists: {clip_path.exists()})")
        logger.info(f"  ✓ লোকাল ডিস্কে স্ন্যাপশট ফাইল: {snap_path} (Exists: {snap_path.exists()})")
        assert clip_path.exists(), f"ক্লিপ ফাইল ডিস্কে সেভ হয়নি: {clip_path}"
        assert snap_path.exists(), f"স্ন্যাপশট ফাইল ডিস্কে সেভ হয়নি: {snap_path}"

        clip_bytes_len = clip_path.stat().st_size
        snap_bytes_len = snap_path.stat().st_size
        logger.info(f"  ✓ ক্লিপ ফাইলের আকার: {clip_bytes_len / 1024:.1f} KB | স্ন্যাপশট: {snap_bytes_len / 1024:.1f} KB")
        assert clip_bytes_len > 1000, "ভিডিও ক্লিপের সাইজ ন্যুনতম সাইজ অতিক্রম করেনি"

        # ৭. সরাসরি SQLite/PostgreSQL ডাটাবেজে clip_reference চেক
        logger.info("\n[ধাপ ৬] সরাসরি ডাটাবেজ টেবিলে clip_reference ভেরিফিকেশন...")
        # পুনরায় ডাটাবেজ থেকে রিড করে চেক
        for _ in range(10):
            async with async_session_maker() as session:
                db_inc = await IncidentRepository.get_by_id(session, inc_id)
                if db_inc and db_inc.clip_reference:
                    break
            time.sleep(0.5)

        async with async_session_maker() as session:
            db_inc = await IncidentRepository.get_by_id(session, inc_id)
            assert db_inc is not None
            logger.info(f"  ✓ DB Row: id={db_inc.id} | clip_reference={db_inc.clip_reference} | snapshot_path={db_inc.snapshot_path}")
            assert db_inc.clip_reference is not None, "DB clip_reference column should not be NULL"
            assert db_inc.snapshot_path is not None, "DB snapshot_path column should not be NULL"

        # ৮. HTTP এপিআই দিয়ে ভিডিও ক্লিপ ডাউনলোড ও স্ট্রিমিং পরীক্ষা
        logger.info("\n[ধাপ ৭] HTTP API দিয়ে MP4 ভিডিও ক্লিপ ও স্ন্যাপশট স্ট্রিমিং পরীক্ষা...")

        # ক) /clips/{filename} টেস্ট
        resp_clip_static = client.get(f"/clips/{inc_id}.mp4")
        assert resp_clip_static.status_code == 200, f"Expected 200 for static clip, got {resp_clip_static.status_code}"
        assert "video/mp4" in resp_clip_static.headers.get("content-type", "")
        assert len(resp_clip_static.content) == clip_bytes_len
        logger.info(f"  ✓ GET /clips/{inc_id}.mp4 সফল (Content-Type: video/mp4, Size: {len(resp_clip_static.content)} bytes)")

        # খ) /snapshots/{filename} টেস্ট
        resp_snap_static = client.get(f"/snapshots/{inc_id}.jpg")
        assert resp_snap_static.status_code == 200
        assert "image/jpeg" in resp_snap_static.headers.get("content-type", "")
        logger.info(f"  ✓ GET /snapshots/{inc_id}.jpg সফল (Content-Type: image/jpeg)")

        # গ) /incidents/{id}/clip ডেডিকেটেড এন্ডপয়েন্ট টেস্ট
        resp_inc_clip = client.get(f"/incidents/{inc_id}/clip")
        assert resp_inc_clip.status_code == 200
        assert "video/mp4" in resp_inc_clip.headers.get("content-type", "")
        logger.info(f"  ✓ GET /incidents/{inc_id}/clip সফল (Dedicated Incident Clip Endpoint)")

        # ঘ) /incidents/{id}/snapshot ডেডিকেটেড এন্ডপয়েন্ট টেস্ট
        resp_inc_snap = client.get(f"/incidents/{inc_id}/snapshot")
        assert resp_inc_snap.status_code == 200
        assert "image/jpeg" in resp_inc_snap.headers.get("content-type", "")
        logger.info(f"  ✓ GET /incidents/{inc_id}/snapshot সফল (Dedicated Incident Snapshot Endpoint)")

    finally:
        client.close()
        server_thread.stop()
        await close_db()

    logger.success("\n🎉 PHASE 11 সফলভাবে সম্পূর্ণ ও ভেরিফাইড হয়েছে! (Circular Buffer + Pre/Post Frames + MP4 Encoding + DB Persistence + HTTP Video Streaming)")
    return True


def main():
    args = parse_args()
    success = asyncio.run(
        verify_phase11_fullstack(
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
