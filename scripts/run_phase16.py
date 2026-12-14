#!/usr/bin/env python3
"""Dekhbal.ai — Phase 16 Verification Script (Crowd Density & Occupancy Analytics)

Plan Part 14 (Long-term Roadmap -> Phase 16):
- CrowdRule real-time occupancy counting & spatial cluster detection
- Temporal confirmation window & EventAggregator deduplication/auto-resolve
- Bengali AI Incident Report generation for crowd_overload incidents
- FastAPI Crowd Analytics & Admin Capacity Configuration endpoints (/analytics/crowd, /api/cameras/{id}/crowd-config)
"""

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

from campusshield.api.app import app, worker
from campusshield.events.engine import EventEngine
from campusshield.events.incident import Incident, IncidentStatus
from campusshield.events.rules.crowd_rule import CrowdRule, CrowdZone
from campusshield.reports.providers import OfflineReportProvider
from campusshield.tracking.state import TrackSnapshot, TrackState


def _make_track(tid: int, cx: int, cy: int, t: float, frame_idx: int) -> TrackState:
    st = TrackState(track_id=tid, buffer_size=30)
    st.history.append(
        TrackSnapshot(
            center=(cx, cy),
            bbox=(cx - 20, cy - 50, cx + 20, cy + 50),
            confidence=0.92,
            aspect_ratio=0.4,
            timestamp=t,
            frame_index=frame_idx,
        )
    )
    return st


def test_crowd_rule_and_clustering() -> bool:
    """ধাপ ১: CrowdRule অকুপেন্সি, ক্লাস্টারিং ও টেম্পোরাল কনফার্মেশন পরীক্ষা"""
    logger.info("\n[ধাপ ১] CrowdRule অকুপেন্সি, ক্লাস্টারিং ও টেম্পোরাল কনফার্মেশন পরীক্ষা...")

    rule = CrowdRule(
        max_capacity=4,
        confirmation_seconds=2.0,
        cluster_distance_px=100.0,
        min_cluster_size=3,
    )
    engine = EventEngine(rules=[rule], cooldown_seconds=2.0)

    # ১. স্বাভাবিক অবস্থা (২ জন)
    tracks_low = {
        1: _make_track(1, 100, 200, 1000.0, 1),
        2: _make_track(2, 420, 220, 1000.0, 1),
    }
    raw1, inc1 = engine.process_frame(tracks_low, frame_index=1, timestamp=1000.0)
    assert len(raw1) == 0 and len(inc1) == 0
    snap1 = rule.get_occupancy_snapshot()
    assert snap1["current_count"] == 2
    assert snap1["density_level"] == "MODERATE"
    logger.info("  ✓ স্বাভাবিক অকুপেন্সি (2/4 MODERATE) — কোনো অযথা অ্যালার্ট হয়নি")

    # ২. ক্ষণস্থায়ী ওভারলোড (৫ জন, কিন্তু ০.৫ সেকেন্ড -> confirm হবে না)
    tracks_high = {
        1: _make_track(1, 200, 200, 1001.0, 2),
        2: _make_track(2, 230, 210, 1001.0, 2),
        3: _make_track(3, 255, 205, 1001.0, 2),
        4: _make_track(4, 215, 235, 1001.0, 2),
        5: _make_track(5, 240, 225, 1001.0, 2),
    }
    raw2, inc2 = engine.process_frame(tracks_high, frame_index=2, timestamp=1001.0)
    assert len(inc2) == 0, "টেম্পোরাল কনফার্মেশনের আগে অ্যালার্ট আসা উচিত নয়"

    # ৩. ২.৫ সেকেন্ড পর নিশ্চিত ওভারলোড ও ক্লাস্টার অ্যালার্ট
    for st in tracks_high.values():
        st.history[-1].timestamp = 1003.5
    raw3, inc3 = engine.process_frame(tracks_high, frame_index=3, timestamp=1003.5)
    assert len(raw3) == 1 and len(inc3) == 1
    assert inc3[0].event_type == "crowd_overload"
    assert inc3[0].severity == "critical"
    assert inc3[0].metadata["cluster_count"] == 1
    assert inc3[0].metadata["max_cluster_size"] == 5
    logger.info(
        f"  ✓ নিশ্চিত Crowd Overload শনাক্ত: {inc3[0].metadata['current_count']}/"
        f"{inc3[0].metadata['max_capacity']} জন | Cluster={inc3[0].metadata['cluster_count']}"
    )

    # ৪. ভিড় কমে গেলে অটো-রেজোলভ
    tracks_clear = {1: _make_track(1, 100, 200, 1004.0, 4)}
    engine.process_frame(tracks_clear, frame_index=4, timestamp=1004.0)
    tracks_clear[1].history[-1].timestamp = 1007.0
    engine.process_frame(tracks_clear, frame_index=5, timestamp=1007.0)
    assert len(engine.active_incidents) == 0
    assert engine.all_incidents[0].status == IncidentStatus.RESOLVED
    assert len(rule.get_timeline()) >= 3
    logger.info("  ✓ ভিড় স্বাভাবিক হলে অটো-রেজোলিউশন ও টাইমলাইন রেকর্ড সফল")
    return True


def test_crowd_zone_filtering() -> bool:
    """ধাপ ২: জোন-ভিত্তিক ক্রাউড মনিটরিং পরীক্ষা"""
    logger.info("\n[ধাপ ২] CrowdZone পলিগন ফিল্টারিং পরীক্ষা...")

    cz = CrowdZone(
        zone_id="gate_q",
        name="Gate Entry Queue",
        polygon=[(100, 150), (300, 150), (300, 350), (100, 350)],
        max_capacity=2,
    )
    rule = CrowdRule(max_capacity=10, confirmation_seconds=0.0, crowd_zones=[cz])

    # ১ জন ভেতরে (foot y2=250), ২ জন বাইরে (foot y2=450)
    tracks = {
        1: _make_track(1, 200, 200, 2000.0, 1),
        2: _make_track(2, 200, 400, 2000.0, 1),
        3: _make_track(3, 500, 400, 2000.0, 1),
    }
    res1 = rule.evaluate_scene(tracks, frame_index=1, timestamp=2000.0)
    assert len(res1) == 0
    assert rule.get_occupancy_snapshot()["zone_counts"][0]["count"] == 1

    # ২য় ব্যক্তি জোনের ভেতরে প্রবেশ করলো
    tracks[2] = _make_track(2, 230, 210, 2001.0, 2)
    res2 = rule.evaluate_scene(tracks, frame_index=2, timestamp=2001.0)
    assert len(res2) == 1
    assert res2[0].metadata["zone_id"] == "gate_q"
    assert res2[0].metadata["current_count"] == 2
    logger.info("  ✓ জোন-ভিত্তিক উপস্থিতি গণনা ও ওভারলোড শনাক্তকরণ সফল")
    return True


def test_crowd_ai_report() -> bool:
    """ধাপ ৩: Crowd Overload ইনসিডেন্টের বাংলা AI অডিট রিপোর্ট পরীক্ষা"""
    logger.info("\n[ধাপ ৩] Crowd Overload AI অডিট রিপোর্ট জেনারেশন পরীক্ষা...")

    provider = OfflineReportProvider()
    crowd_inc = Incident(
        incident_id="crowd_test_001",
        event_type="crowd_overload",
        rule_name="CrowdRule",
        severity="critical",
        status=IncidentStatus.OPEN,
        track_id=None,
        start_time=time.time() - 6.0,
        last_seen_time=time.time(),
        confidence=0.93,
        metadata={
            "zone_id": "scene",
            "zone_name": "Main Campus Gate",
            "current_count": 12,
            "max_capacity": 8,
            "utilization_pct": 150.0,
            "density_level": "CRITICAL",
            "cluster_count": 2,
            "max_cluster_size": 7,
        },
    )
    crowd_inc.camera_id = "cam_001"

    rep = provider.generate_report(crowd_inc, camera_name="Main Campus Gate / Courtyard")
    assert "ভিড়" in rep.title or "ধারণক্ষমতা" in rep.title
    assert "12" in rep.summary and "8" in rep.summary
    assert len(rep.metrics) >= 6
    assert len(rep.recommended_actions) >= 3
    md = rep.to_markdown()
    assert "Crowd Safety" in md
    logger.info("  ✓ Crowd Overload বাংলা AI রিপোর্ট ও মার্কডাউন এক্সপোর্ট সফল")
    return True


def test_fastapi_crowd_endpoints() -> bool:
    """ধাপ ৪: FastAPI /analytics/crowd ও /api/cameras/{id}/crowd-config এন্ডপয়েন্ট পরীক্ষা"""
    logger.info("\n[ধাপ ৪] FastAPI Crowd Analytics & Config এন্ডপয়েন্টস পরীক্ষা...")

    client = TestClient(app)

    # ক) বর্তমান ক্রাউড অ্যানালিটিক্স
    res_get = client.get("/analytics/crowd")
    assert res_get.status_code == 200, f"GET /analytics/crowd failed: {res_get.text}"
    data = res_get.json()
    assert "total_occupancy" in data
    assert "cameras" in data and len(data["cameras"]) >= 3
    logger.info(f"  ✓ GET /analytics/crowd সফল ({len(data['cameras'])}টি ক্যামেরা ট্র্যাক হচ্ছে)")

    # খ) অ্যাডমিন কর্তৃক ক্যামেরার ক্যাপাসিটি ও জোন কনফিগারেশন
    res_cfg = client.post(
        "/api/cameras/cam_001/crowd-config",
        json={"max_capacity": 12, "enabled": True, "zone_preset": "gate_queue"},
    )
    assert res_cfg.status_code == 200, f"POST crowd-config failed: {res_cfg.text}"
    cfg_data = res_cfg.json()
    assert cfg_data["occupancy"]["max_capacity"] == 12
    assert len(cfg_data["occupancy"]["crowd_zones"]) == 1
    assert cfg_data["occupancy"]["crowd_zones"][0]["name"] == "Gate Entry Queue Zone"
    logger.info("  ✓ POST /api/cameras/cam_001/crowd-config (gate_queue, cap=12) সফল")

    # গ) পুনরায় ক্লিন Full Scene মোডে ফিরিয়ে আনা
    res_reset = client.post(
        "/api/cameras/cam_001/crowd-config",
        json={"max_capacity": 8, "enabled": True, "zone_preset": "scene"},
    )
    assert res_reset.status_code == 200
    assert len(res_reset.json()["occupancy"]["crowd_zones"]) == 0
    logger.info("  ✓ Full Scene ক্লিন মোডে রিসেট সফল")

    # ঘ) /health-এ অকুপেন্সি টেলিমেট্রি যাচাই
    res_health = client.get("/health")
    assert res_health.status_code == 200
    h = res_health.json()
    assert "total_occupancy" in h and "crowd_alerts_active" in h
    logger.info("  ✓ /health টেলিমেট্রিতে Crowd Occupancy ফিল্ড উপস্থিত")

    return True


def main() -> None:
    logger.info("=" * 70)
    logger.info("  Dekhbal.ai — Phase 16: Crowd Density & Occupancy Analytics")
    logger.info("=" * 70)

    try:
        assert test_crowd_rule_and_clustering() is True
        assert test_crowd_zone_filtering() is True
        assert test_crowd_ai_report() is True
        assert test_fastapi_crowd_endpoints() is True

        logger.success(
            "\n🎉 PHASE 16 সফলভাবে সম্পূর্ণ ও ভেরিফাইড হয়েছে! "
            "(CrowdRule + Clustering + Occupancy Timeline + AI Report + Admin UI)"
        )
        sys.exit(0)
    except AssertionError as e:
        logger.error(f"\n❌ Phase 16 ভেরিফিকেশন ব্যর্থ: {e}")
        sys.exit(1)
    except Exception as ex:
        logger.error(f"\n❌ অপ্রত্যাশিত ত্রুটি: {ex}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
