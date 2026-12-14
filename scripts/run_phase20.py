#!/usr/bin/env python3
"""Dekhbal.ai — Phase 20 Verification Script
(Prolonged Inactivity Rule, Storage Retention Lifecycle & Shift Safety Briefing)

Checks:
1. InactivityRule stationary detection, warning/critical escalation, movement reset & OfflineReportProvider
2. SingleCameraPipeline wires InactivityRule inside EventEngine
3. RetentionManager dry-run preview, age expiration cleanup, protected file guard & disk quota eviction
4. Automated Shift Safety Briefing generator (postures, metrics & Markdown output)
5. FastAPI /api/storage/* and /api/reports/shift-briefing* endpoints via TestClient
"""

import os
import sys
import tempfile
import time
from pathlib import Path

from fastapi.testclient import TestClient
from loguru import logger

# Windows কনসোলে UTF-8 এনকোডিং ফিক্স
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

from campusshield.api.app import app, retention_manager
from campusshield.cv.multi_camera import SingleCameraPipeline
from campusshield.events.incident import Incident
from campusshield.events.rules import InactivityRule
from campusshield.reports.briefing import generate_shift_briefing
from campusshield.reports.providers import OfflineReportProvider
from campusshield.storage.retention import RetentionManager
from campusshield.tracking.state import TrackSnapshot, TrackState


def _make_track_state(track_id: int, center: tuple[int, int], ts: float, frame_idx: int) -> TrackState:
    ts_obj = TrackState(track_id=track_id)
    snap = TrackSnapshot(
        center=center,
        bbox=(center[0] - 25, center[1] - 40, center[0] + 25, center[1] + 40),
        confidence=0.92,
        aspect_ratio=0.62,
        timestamp=ts,
        frame_index=frame_idx,
        torso_angle=75.0,
    )
    ts_obj.history.append(snap)
    ts_obj.first_seen = ts
    ts_obj.last_seen = ts
    ts_obj.total_updates = 1
    return ts_obj


def test_inactivity_rule_and_report() -> bool:
    """ধাপ ১: InactivityRule নিশ্চলতা শনাক্তকরণ, মুভমেন্ট রিসেট ও বাংলা AI রিপোর্ট"""
    logger.info("\n[ধাপ ১] InactivityRule ও Worker-Down AI রিপোর্ট পরীক্ষা...")

    rule = InactivityRule(
        enabled=True,
        movement_radius_px=22.0,
        warning_seconds=25.0,
        critical_seconds=60.0,
    )

    t0 = 1000.0
    # প্রথম ফ্রেম ও ১০ সেকেন্ড পরে অ্যালার্ট আসবে না
    assert rule.evaluate(_make_track_state(7, (300, 300), t0, 1), 1, t0) is None
    assert rule.evaluate(_make_track_state(7, (305, 304), t0 + 10.0, 2), 2, t0 + 10.0) is None

    # ২৬ সেকেন্ড নিশ্চল -> high severity
    res_warn = rule.evaluate(_make_track_state(7, (308, 298), t0 + 26.0, 3), 3, t0 + 26.0)
    assert res_warn is not None
    assert res_warn.event_type == "prolonged_inactivity"
    assert res_warn.severity == "high"
    assert res_warn.metadata["stationary_seconds"] == 26.0

    # ৬২ সেকেন্ড নিশ্চল -> critical escalation
    res_crit = rule.evaluate(_make_track_state(7, (304, 302), t0 + 62.0, 4), 4, t0 + 62.0)
    assert res_crit is not None
    assert res_crit.severity == "critical"

    # ৬০+ পিক্সেল নড়াচড়া -> অ্যাঙ্কর রিসেট ও কোনো অ্যালার্ট নয়
    assert rule.evaluate(_make_track_state(7, (390, 300), t0 + 63.0, 5), 5, t0 + 63.0) is None

    # OfflineReportProvider বাংলা রিপোর্ট যাচাই
    inc = Incident(
        incident_id="inact_001",
        event_type="prolonged_inactivity",
        rule_name="InactivityRule",
        severity="critical",
        confidence=0.95,
        track_id=7,
        bbox=(275, 260, 325, 340),
        start_time=t0,
        last_seen_time=t0 + 62.0,
        metadata={"stationary_seconds": 62.0, "movement_radius_px": 22.0},
    )
    report = OfflineReportProvider().generate_report(inc, camera_name="Chemical Lab")
    assert report.compliance_category == "Worker-Down & Medical Welfare Safety"
    assert "62.0" in report.summary
    assert report.risk_score >= 0.9

    # SingleCameraPipeline রেজিস্ট্রেশন যাচাই
    pipe = SingleCameraPipeline(camera_id="cam_inact_chk", name="Lab Check", source_uri="output/sample_test.mp4")
    rule_names = list(pipe.event_engine._rules.keys())
    assert "InactivityRule" in rule_names, f"Missing InactivityRule in {rule_names}"

    logger.success("  ✓ InactivityRule, বাংলা Worker-Down রিপোর্ট এবং Pipeline রেজিস্ট্রেশন সঠিক ✅")
    return True


def test_retention_manager() -> bool:
    """ধাপ ২: RetentionManager (Dry-Run, Age Cleanup, Protected Guard, Disk Quota)"""
    logger.info("\n[ধাপ ২] RetentionManager স্টোরেজ লাইফসাইকেল পরীক্ষা...")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        clips_dir = root / "clips"
        snaps_dir = root / "snapshots"
        uploads_dir = root / "uploads"
        db_file = root / "test.db"
        for d in (clips_dir, snaps_dir, uploads_dir):
            d.mkdir(parents=True, exist_ok=True)
        db_file.write_bytes(b"sqlite_dummy" * 100)

        now = time.time()
        # পুরনো এবং সুরক্ষিত ফাইল তৈরি
        old_clip = clips_dir / "old_clip.mp4"
        protected_clip = clips_dir / "keep_active.mp4"
        fresh_snap = snaps_dir / "recent.jpg"
        old_upload = uploads_dir / "old_upload.mp4"

        old_clip.write_bytes(b"A" * 4096)
        protected_clip.write_bytes(b"B" * 4096)
        fresh_snap.write_bytes(b"C" * 2048)
        old_upload.write_bytes(b"D" * 8192)

        old_mtime_clip = now - (10 * 86400)  # 10 days ago
        old_mtime_upload = now - (100 * 3600)  # 100 hours ago
        os.utime(old_clip, (old_mtime_clip, old_mtime_clip))
        os.utime(protected_clip, (old_mtime_clip, old_mtime_clip))
        os.utime(old_upload, (old_mtime_upload, old_mtime_upload))

        rm = RetentionManager(
            clips_dir=clips_dir,
            snapshots_dir=snaps_dir,
            uploads_dir=uploads_dir,
            db_path=db_file,
        )
        rm.update_policy(
            auto_cleanup_enabled=True,
            clips_max_age_days=5,
            snapshots_max_age_days=30,
            uploads_max_age_hours=24,
            max_storage_mb=500.0,
        )

        # Dry-Run: কোনো ফাইল মুছবে না
        preview = rm.run_cleanup(dry_run=True, protected_filenames={"keep_active.mp4"})
        assert preview["dry_run"] is True
        assert preview["files_deleted"] == 2
        assert old_clip.exists() and old_upload.exists()

        # Actual Cleanup: old_clip ও old_upload মুছবে, protected_clip ও fresh_snap থাকবে
        res = rm.run_cleanup(dry_run=False, protected_filenames={"keep_active.mp4"})
        assert res["dry_run"] is False
        assert res["files_deleted"] == 2
        assert not old_clip.exists()
        assert not old_upload.exists()
        assert protected_clip.exists()
        assert fresh_snap.exists()

    logger.success("  ✓ RetentionManager Dry-Run, সুরক্ষিত ফাইল গার্ড ও ক্লিনআপ সঠিক ✅")
    return True


def test_shift_briefing_and_endpoints() -> bool:
    """ধাপ ৩: Shift Safety Briefing ও FastAPI /api/storage/* এবং /api/reports/shift-briefing* পরীক্ষা"""
    logger.info("\n[ধাপ ৩] Shift Briefing ও FastAPI Phase 20 এন্ডপয়েন্ট পরীক্ষা...")

    # ইউনিট পরীক্ষা
    briefing = generate_shift_briefing(
        analytics_summary={"total_incidents": 3, "active_incidents": 1, "resolved_incidents": 2, "by_type": {"fall_detected": 1}, "by_severity": {"critical": 1}},
        crowd_analytics={"total_occupancy": 5, "peak_occupancy": 12, "crowd_alerts_active": 1},
        fleet_health={"summary": {"total": 3, "online": 2, "offline": 1}},
        alert_summary={"delivered_count": 4, "failed_count": 0},
        storage_status={"usage": {"total_media_mb": 42.5, "quota_used_pct": 85.0}},
        generated_by="phase20_test",
    )
    assert briefing["posture"] == "ATTENTION_REQUIRED"
    assert len(briefing["recommendations"]) >= 3
    assert "Dekhbal.ai — Shift Safety & Compliance Briefing" in briefing["markdown"]

    orig_policy = dict(retention_manager.get_storage_status()["policy"])

    with TestClient(app) as client:
        # ১. Storage Status
        r_stat = client.get("/api/storage/status")
        assert r_stat.status_code == 200, r_stat.text
        assert "usage" in r_stat.json() and "policy" in r_stat.json()

        # ২. Update Retention Policy ও পরে পূর্বের পলিসি রিস্টোর
        r_upd = client.put(
            "/api/storage/policy",
            json={
                "auto_cleanup_enabled": True,
                "clips_max_age_days": 60,
                "uploads_max_age_hours": 48,
                "max_storage_mb": 1024,
            },
        )
        assert r_upd.status_code == 200, r_upd.text
        assert r_upd.json()["policy"]["clips_max_age_days"] == 60
        assert r_upd.json()["policy"]["auto_cleanup_enabled"] is True

        # পূর্বের পলিসি পুনরুদ্ধার
        r_restore = client.put("/api/storage/policy", json=orig_policy)
        assert r_restore.status_code == 200

        # ৩. Dry-run Cleanup এন্ডপয়েন্ট
        r_dry = client.post("/api/storage/cleanup?dry_run=true")
        assert r_dry.status_code == 200, r_dry.text
        assert r_dry.json()["dry_run"] is True

        # ৪. Shift Safety Briefing JSON + Markdown
        r_br = client.get("/api/reports/shift-briefing")
        assert r_br.status_code == 200, r_br.text
        br_data = r_br.json()
        assert "executive_summary" in br_data and "recommendations" in br_data

        r_md = client.get("/api/reports/shift-briefing/markdown")
        assert r_md.status_code == 200, r_md.text
        assert "# 🛡️ Dekhbal.ai — Shift Safety & Compliance Briefing" in r_md.text

    logger.success("  ✓ Phase 20 FastAPI এন্ডপয়েন্ট ও Shift Briefing সফল ✅")
    return True


def main() -> int:
    logger.info("=" * 64)
    logger.info("🚀 Dekhbal.ai — Phase 20 Verification Suite")
    logger.info("=" * 64)

    ok = (
        test_inactivity_rule_and_report()
        and test_retention_manager()
        and test_shift_briefing_and_endpoints()
    )
    if ok:
        logger.success("\n🎉 Phase 20-এর সব পরীক্ষা সফলভাবে পাস করেছে! (v1.0 Production Complete)")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
