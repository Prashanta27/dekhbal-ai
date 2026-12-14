#!/usr/bin/env python3
"""Dekhbal.ai — Phase 21 Verification Script
(GDPR Visual Privacy Shield & Perimeter Loitering / Pacing Detection)

Checks:
1. LoiteringRule: distinguishes pacing/loitering from stillness, dwell escalation, perimeter exit reset, Bengali report & pipeline wiring
2. PrivacyShield: off, face_blur (head landmarks + bbox fallback), pixelate_body, and active_incident_track_ids exemption
3. FastAPI GET /api/privacy/config & PUT /api/privacy/config + invalid mode guard via TestClient
"""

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
from campusshield.cv.detector import Detection, FrameDetections, Keypoint, PersonPose
from campusshield.cv.multi_camera import SingleCameraPipeline
from campusshield.cv.privacy import PrivacyShield
from campusshield.events.incident import Incident
from campusshield.events.rules import LoiteringRule
from campusshield.reports.providers import OfflineReportProvider
from campusshield.tracking.state import TrackSnapshot, TrackState


def _make_track(track_id: int, center: tuple[int, int], ts: float, frame_idx: int) -> TrackState:
    ts_obj = TrackState(track_id=track_id)
    snap = TrackSnapshot(
        center=center,
        bbox=(center[0] - 25, center[1] - 40, center[0] + 25, center[1] + 40),
        confidence=0.90,
        aspect_ratio=0.55,
        timestamp=ts,
        frame_index=frame_idx,
        torso_angle=8.0,
    )
    ts_obj.history.append(snap)
    ts_obj.first_seen = ts
    ts_obj.last_seen = ts
    ts_obj.total_updates = 1
    return ts_obj


def test_loitering_rule_and_report() -> bool:
    """ধাপ ১: LoiteringRule পেসিং বনাম নিশ্চলতা, ডুয়েল এসক্যালেশন ও বাংলা রিপোর্ট"""
    logger.info("\n[ধাপ ১] LoiteringRule ও Perimeter Loitering রিপোর্ট পরীক্ষা...")

    # ক) সম্পূর্ণ নিশ্চল থাকলে LoiteringRule অ্যালার্ট দেবে না (InactivityRule-এর কাজ)
    rule_still = LoiteringRule(enabled=True, roam_radius_px=150.0, min_movement_px=35.0, dwell_seconds=30.0, critical_seconds=75.0)
    t0 = 2000.0
    assert rule_still.evaluate(_make_track(1, (200, 200), t0, 1), 1, t0) is None
    assert rule_still.evaluate(_make_track(1, (202, 201), t0 + 35.0, 2), 2, t0 + 35.0) is None

    # খ) সীমিত ব্যাসার্ধের মধ্যে পায়চারি করলে HIGH -> CRITICAL অ্যালার্ট ও বের হলে রিসেট
    rule = LoiteringRule(enabled=True, roam_radius_px=150.0, min_movement_px=35.0, dwell_seconds=30.0, critical_seconds=75.0)
    assert rule.evaluate(_make_track(2, (200, 200), t0, 1), 1, t0) is None
    assert rule.evaluate(_make_track(2, (255, 200), t0 + 10.0, 2), 2, t0 + 10.0) is None

    res_high = rule.evaluate(_make_track(2, (210, 205), t0 + 32.0, 3), 3, t0 + 32.0)
    assert res_high is not None
    assert res_high.event_type == "loitering_detected"
    assert res_high.severity == "high"
    assert res_high.metadata["dwell_seconds"] == 32.0

    res_crit = rule.evaluate(_make_track(2, (245, 195), t0 + 78.0, 4), 4, t0 + 78.0)
    assert res_crit is not None
    assert res_crit.severity == "critical"

    # অ্যাঙ্কর বৃত্ত (>150px) ত্যাগ করলে রিসেট
    assert rule.evaluate(_make_track(2, (460, 200), t0 + 79.0, 5), 5, t0 + 79.0) is None

    # গ) বাংলা AI রিপোর্ট ও SingleCameraPipeline রেজিস্ট্রেশন
    inc = Incident(
        incident_id="loiter_001",
        event_type="loitering_detected",
        rule_name="LoiteringRule",
        severity="high",
        confidence=0.86,
        track_id=2,
        bbox=(185, 165, 235, 245),
        start_time=t0,
        last_seen_time=t0 + 32.0,
        metadata={"dwell_seconds": 32.0, "roam_radius_px": 150.0, "total_path_px": 102.0},
    )
    report = OfflineReportProvider().generate_report(inc, camera_name="Main Gate")
    assert report.compliance_category == "Perimeter Security & Loitering Prevention"
    assert "32.0" in report.summary

    pipe = SingleCameraPipeline(camera_id="cam_loiter_chk", name="Gate Check", source_uri="output/sample_test.mp4")
    assert "LoiteringRule" in pipe.event_engine._rules

    logger.success("  ✓ LoiteringRule, বাংলা লোইটারিং রিপোর্ট এবং Pipeline রেজিস্ট্রেশন সঠিক ✅")
    return True


def test_privacy_shield() -> bool:
    """ধাপ ২: PrivacyShield (off, face_blur, pixelate_body, incident exemption)"""
    logger.info("\n[ধাপ ২] PrivacyShield রিয়েল-টাইম রেড্যাকশন ইঞ্জিন পরীক্ষা...")

    rng = np.random.default_rng(42)
    base_frame = rng.integers(20, 235, size=(480, 640, 3), dtype=np.uint8)

    pose_with_head = PersonPose(
        keypoints=[
            Keypoint(x=250, y=130, confidence=0.95, name="nose", index=0),
            Keypoint(x=242, y=122, confidence=0.95, name="left_eye", index=2),
            Keypoint(x=258, y=122, confidence=0.95, name="right_eye", index=5),
        ]
    )
    det_pose = Detection(bbox=(200, 100, 300, 400), confidence=0.92, track_id=5, pose=pose_with_head)
    det_nopose = Detection(bbox=(400, 100, 500, 400), confidence=0.88, track_id=9, pose=None)
    fds = FrameDetections(detections=[det_pose, det_nopose], frame_index=1)

    # ১. Mode = off -> হুবহু একই ফ্রেম
    shield = PrivacyShield(mode="off")
    out_off = shield.apply(base_frame, fds)
    assert np.array_equal(out_off, base_frame)

    # ২. Mode = face_blur -> মাথা ব্লার হবে, নিচের পা/বাইরের ব্যাকগ্রাউন্ড অক্ষুণ্ণ থাকবে
    shield.update_config(mode="face_blur", blur_strength=31)
    out_face = shield.apply(base_frame, fds)
    assert not np.array_equal(out_face[110:155, 225:275], base_frame[110:155, 225:275])  # head landmark ROI
    assert not np.array_equal(out_face[105:175, 415:485], base_frame[105:175, 415:485])  # upper-30% fallback
    assert np.array_equal(out_face[300:390, 220:280], base_frame[300:390, 220:280])      # lower torso untouched
    assert np.array_equal(out_face[0:60, 0:60], base_frame[0:60, 0:60])                  # background untouched

    # ৩. Mode = pixelate_body -> পুরো বডি পিক্সেলেট হবে, ব্যাকগ্রাউন্ড অক্ষুণ্ণ
    shield.update_config(mode="pixelate_body", pixel_block_size=12)
    out_pix = shield.apply(base_frame, fds)
    assert not np.array_equal(out_pix[250:360, 210:290], base_frame[250:360, 210:290])
    assert np.array_equal(out_pix[0:60, 0:60], base_frame[0:60, 0:60])

    # ৪. Exempt active incident track_id=5 -> track 5 আনব্লার থাকবে, track 9 ব্লার হবে
    shield.update_config(mode="face_blur", exempt_active_incidents=True)
    out_ex = shield.apply(base_frame, fds, active_incident_track_ids={5})
    assert np.array_equal(out_ex[110:155, 225:275], base_frame[110:155, 225:275])
    assert not np.array_equal(out_ex[105:175, 415:485], base_frame[105:175, 415:485])

    logger.success("  ✓ PrivacyShield (off / face_blur / pixelate_body / exemption) সঠিক ✅")
    return True


def test_privacy_endpoints() -> bool:
    """ধাপ ৩: FastAPI /api/privacy/config এন্ডপয়েন্ট ও ভ্যালিডেশন পরীক্ষা"""
    logger.info("\n[ধাপ ৩] FastAPI Phase 21 Privacy এন্ডপয়েন্ট পরীক্ষা...")

    orig_cfg = worker.privacy_shield.get_config()

    with TestClient(app) as client:
        r_get = client.get("/api/privacy/config")
        assert r_get.status_code == 200, r_get.text
        data = r_get.json()
        assert "mode" in data and "available_modes" in data

        # মোড পরিবর্তন ও লাইভ স্টেট যাচাই
        r_put = client.put(
            "/api/privacy/config",
            json={
                "mode": "face_blur",
                "blur_strength": 45,
                "pixel_block_size": 16,
                "exempt_active_incidents": True,
            },
        )
        assert r_put.status_code == 200, r_put.text
        upd = r_put.json()["config"]
        assert upd["mode"] == "face_blur"
        assert upd["blur_strength"] == 45
        assert upd["exempt_active_incidents"] is True
        assert worker.privacy_shield.get_config()["mode"] == "face_blur"

        # অবৈধ মোড -> 400
        r_bad = client.put("/api/privacy/config", json={"mode": "invalid_xyz"})
        assert r_bad.status_code == 400

        # পূর্বের কনফিগারেশন পুনরুদ্ধার
        r_restore = client.put(
            "/api/privacy/config",
            json={
                "mode": orig_cfg["mode"],
                "blur_strength": orig_cfg["blur_strength"],
                "pixel_block_size": orig_cfg["pixel_block_size"],
                "exempt_active_incidents": orig_cfg["exempt_active_incidents"],
            },
        )
        assert r_restore.status_code == 200

    logger.success("  ✓ FastAPI Privacy এন্ডপয়েন্ট ও DB পুনরুদ্ধার সফল ✅")
    return True


def main() -> int:
    logger.info("=" * 64)
    logger.info("🚀 Dekhbal.ai — Phase 21 Verification Suite")
    logger.info("=" * 64)

    ok = (
        test_loitering_rule_and_report()
        and test_privacy_shield()
        and test_privacy_endpoints()
    )
    if ok:
        logger.success("\n🎉 Phase 21-এর সব পরীক্ষা সফলভাবে পাস করেছে!")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
