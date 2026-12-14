#!/usr/bin/env python3
"""Dekhbal.ai — Phase 10 Verification Script (React Dashboard & API Integration)

Plan Part 11: Real-time Incident Dashboard
Plan Part 14: Phase 10 — "Dashboard-এ live stream এবং event list দেখা যাচ্ছে কি না"
"""

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

import httpx
from loguru import logger

# Windows কনসোলে UTF-8 এনকোডিং ফিক্স
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

# Project root path
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

from campusshield.config.settings import settings
from campusshield.database.connection import close_db, init_db
from scripts.run_phase8 import UvicornServerThread


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Dekhbal.ai — Phase 10: React Dashboard & API Integration Verification",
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
        default=8002,  # আলাদা পোর্ট যাতে কোনো সংঘাত না হয়
        help="FastAPI পোর্ট (ডিফল্ট 8002)",
    )
    parser.add_argument(
        "--test-duration",
        type=float,
        default=8.0,
        help="লাইভ ভিডিও প্রসেসিং টেস্টের সময় (সেকেন্ডে)",
    )
    return parser.parse_args()


async def verify_react_dashboard(host: str, port: int, test_duration: float) -> bool:
    """Phase 10: React Dashboard বিল্ড ও ইন্টিগ্রেশন যাচাইকরণ"""
    logger.info("=" * 70)
    logger.info("  Dekhbal.ai — Phase 10: React Dashboard & Full-Stack Verification")
    logger.info("=" * 70)

    # ১. ফ্রন্টএন্ড বিল্ড ডিরেক্টরি চেক
    dist_dir = project_root / "frontend" / "dist"
    index_file = dist_dir / "index.html"
    assets_dir = dist_dir / "assets"

    logger.info("\n[ধাপ ১] React প্রোডাকশন বিল্ড ফাইল উপস্থিতি পরীক্ষা...")
    if not index_file.exists():
        logger.error(f"❌ frontend/dist/index.html পাওয়া যায়নি: {index_file}")
        return False
    logger.info(f"  ✓ index.html বিদ্যমান: {index_file} ({index_file.stat().st_size} bytes)")

    asset_files = list(assets_dir.glob("*")) if assets_dir.exists() else []
    logger.info(f"  ✓ Assets ফাইল সমূহ ({len(asset_files)}টি): {[f.name for f in asset_files]}")
    assert len(asset_files) >= 2, "অন্তত JS এবং CSS বান্ডেল ফাইল থাকতে হবে"

    # ২. ডাটাবেজ ইনিশিয়ালাইজেশন
    logger.info("\n[ধাপ ২] ডাটাবেজ রেডি করা...")
    await init_db()

    # ৩. Uvicorn সার্ভার চালু
    logger.info(f"\n[ধাপ ৩] FastAPI সার্ভার চালু হচ্ছে (http://{host}:{port})...")
    server_thread = UvicornServerThread(host=host, port=port)
    server_thread.start()
    time.sleep(2.5)

    base_url = f"http://{host}:{port}"
    client = httpx.Client(base_url=base_url, timeout=12.0)

    try:
        # ৪. রুট URL এবং /dashboard থেকে React SPA লোড হচ্ছে কি না
        logger.info("\n[ধাপ ৪] React SPA এইচটিএমএল লোড পরীক্ষা...")
        resp_root = client.get("/")
        assert resp_root.status_code == 200, f"Expected 200 on /, got {resp_root.status_code}"
        assert "Dekhbal.ai" in resp_root.text, "index.html-এ Dekhbal.ai শিরোনাম পাওয়া যায়নি"
        assert '<div id="root"></div>' in resp_root.text, "React root DOM element পাওয়া যায়নি"
        logger.info(f"  ✓ GET / সফল (HTTP 200) | সাইজ: {len(resp_root.text)} bytes")

        resp_dash = client.get("/dashboard")
        assert resp_dash.status_code == 200, f"Expected 200 on /dashboard, got {resp_dash.status_code}"
        assert '<div id="root"></div>' in resp_dash.text
        logger.info(f"  ✓ GET /dashboard সফল (HTTP 200)")

        # ৫. স্ট্যাটিক JS/CSS এসেট লোড টেস্ট
        logger.info("\n[ধাপ ৫] স্ট্যাটিক JS ও CSS বান্ডেল ডাউনলোড পরীক্ষা...")
        for asset in asset_files:
            asset_url = f"/assets/{asset.name}"
            resp_asset = client.get(asset_url)
            assert resp_asset.status_code == 200, f"Asset {asset_url} failed with {resp_asset.status_code}"
            logger.info(f"  ✓ {asset_url} -> 200 OK ({len(resp_asset.content)} bytes)")

        # ৬. ভিডিও ওয়ার্কার চলাকালে অপেক্ষা ও হেলথ চেক
        logger.info(f"\n[ধাপ ৬] ব্যাকগ্রাউন্ড এআই পাইপলাইন রানিং পরীক্ষা ({test_duration}s)...")
        time.sleep(test_duration)

        resp_health = client.get("/health")
        assert resp_health.status_code == 200
        health = resp_health.json()
        logger.info(f"  ✓ GET /health: WorkerRunning={health['worker_running']} | FPS={health['fps']:.1f} | Frames={health['frames_processed']}")
        assert health["worker_running"] is True
        assert health["frames_processed"] > 0

        # ৭. লাইভ MJPEG ভিডিও স্ট্রিম রেডি কি না
        logger.info("\n[ধাপ ৭] লাইভ MJPEG সিসিটিভি ভিডিও স্ট্রিম ভেরিফিকেশন (/video_feed)...")
        with client.stream("GET", "/video_feed") as stream_resp:
            assert stream_resp.status_code == 200
            assert "multipart/x-mixed-replace" in stream_resp.headers.get("content-type", "")
            chunk_bytes = bytearray()
            for chunk in stream_resp.iter_bytes():
                chunk_bytes.extend(chunk)
                if b"\xff\xd8" in chunk_bytes and b"\xff\xd9" in chunk_bytes:
                    break
            logger.info(f"  ✓ MJPEG ভিডিও স্ট্রিম সক্রিয় এবং প্রথম JPEG ফ্রেম সফলভাবে রিসিভ হয়েছে!")

        # ৮. ড্যাশবোর্ডের প্রয়োজনীয় API এন্ডপয়েন্ট সমূহ
        logger.info("\n[ধাপ ৮] React ড্যাশবোর্ডের প্রয়োজনীয় ব্যাকএন্ড API এন্ডপয়েন্ট পরীক্ষা...")
        
        # Cameras
        resp_cam = client.get("/cameras")
        assert resp_cam.status_code == 200
        cams = resp_cam.json()
        logger.info(f"  ✓ GET /cameras: {len(cams)}টি ক্যামেরা কনফিগার করা আছে")

        # Zones
        resp_zones = client.get("/zones")
        assert resp_zones.status_code == 200
        zones = resp_zones.json()
        logger.info(f"  ✓ GET /zones: {len(zones)}টি জোন সক্রিয়")

        # Incidents
        resp_inc = client.get("/incidents")
        assert resp_inc.status_code == 200
        incs = resp_inc.json()
        logger.info(f"  ✓ GET /incidents: {len(incs)}টি ইনসিডেন্ট উপলব্ধ")

        # Analytics
        resp_an = client.get("/analytics/summary")
        assert resp_an.status_code == 200
        an = resp_an.json()
        logger.info(f"  ✓ GET /analytics/summary: Total={an['total_incidents']}, Active={an['active_incidents']}, Resolved={an['resolved_incidents']}")

        # ৯. ওয়েবসকেট কানেকশন ও লাইভ ইভেন্ট বার্তা পরীক্ষা
        logger.info("\n[ধাপ ৯] রিয়েল-টাইম WebSocket (/ws/live-events) সংযোগ পরীক্ষা...")
        import websockets

        async def test_ws():
            ws_url = f"ws://{host}:{port}/ws/live-events"
            async with websockets.connect(ws_url, close_timeout=3.0) as ws:
                init_msg = await asyncio.wait_for(ws.recv(), timeout=5.0)
                init_data = json.loads(init_msg)
                assert init_data["type"] == "INIT"
                logger.info(f"  ✓ WebSocket INIT রিসিভ: active_incidents={len(init_data.get('active_incidents', []))}, fps={init_data.get('fps', 0)}")
                await ws.send("ping")
                pong_msg = await asyncio.wait_for(ws.recv(), timeout=3.0)
                assert pong_msg == "pong"
                logger.info("  ✓ WebSocket Ping-Pong সফল!")

        await test_ws()

    finally:
        client.close()
        server_thread.stop()
        await close_db()

    logger.success("\n🎉 PHASE 10 সফলভাবে সম্পূর্ণ ও ভেরিফাইড হয়েছে! (React 18 + Vite + Tailwind + FastAPI Integration)")
    return True


def main():
    args = parse_args()
    success = asyncio.run(
        verify_react_dashboard(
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
