#!/usr/bin/env python3
"""Dekhbal.ai — Phase 23 Verification Script
(Virtual Directional Tripwire Footfall/Wrong-Way & Cryptographic SHA-256 Evidence Custody)

Checks:
1. TripwireRule: segment crossing geometry, IN/OUT/Net counts, one-way wrong_way_entry breach, cooldown, Bengali AI report & pipeline registration
2. EvidenceCustodyManager: seal_evidence (SHA-256 + HMAC), VERIFIED check, byte-level TAMPERED detection, MISSING & UNSEALED checks
3. FastAPI /api/tripwires, /api/cameras/{id}/tripwires, /api/evidence/ledger, /api/evidence/{id}/verify via TestClient
"""

import sys
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient
from loguru import logger

# Windows কনসোলে UTF-8 এনকোডিং ফিক্স
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

from campusshield.api.app import app
from campusshield.cv.multi_camera import SingleCameraPipeline
from campusshield.events.incident import Incident
from campusshield.events.rules import TripwireRule
from campusshield.reports.providers import OfflineReportProvider
from campusshield.storage.custody import EvidenceCustodyManager
from campusshield.tracking.state import TrackSnapshot, TrackState


def _make_track(track_id: int, center: tuple[int, int], ts: float, frame_idx: int) -> TrackState:
    ts_obj = TrackState(track_id=track_id)
    snap = TrackSnapshot(
        center=center,
        bbox=(center[0] - 20, center[1] - 40, center[0] + 20, center[1] + 40),
        confidence=0.91,
        aspect_ratio=0.50,
        timestamp=ts,
        frame_index=frame_idx,
        torso_angle=5.0,
    )
    ts_obj.history.append(snap)
    ts_obj.first_seen = ts
    ts_obj.last_seen = ts
    ts_obj.total_updates = 1
    return ts_obj


def test_tripwire_rule_and_report() -> bool:
    """ধাপ ১: TripwireRule জ্যামিতি, IN/OUT কাউন্ট, Wrong-Way অ্যালার্ট এবং বাংলা রিপোর্ট"""
    logger.info("\n[ধাপ ১] TripwireRule ফুটফল কাউন্টার ও Wrong-Way পরীক্ষা...")

    rule = TripwireRule(enabled=True, cooldown_seconds=2.0)
    tw_bi = rule.add_tripwire(
        name="BiDir Lobby Gate",
        start_point=(100, 200),
        end_point=(500, 200),
        allowed_direction="both",
        tripwire_id="tw_bi",
    )

    t0 = 3000.0
    # প্রথম পজিশন (উপরে y=150) ও সমান্তরাল হাঁটা -> ক্রস করবে না
    assert rule.evaluate(_make_track(10, (250, 150), t0, 1), 1, t0) is None
    assert rule.evaluate(_make_track(10, (320, 150), t0 + 0.5, 2), 2, t0 + 0.5) is None
    assert tw_bi.in_count == 0 and tw_bi.out_count == 0

    # A->B ক্রস (y=150 -> y=250) -> in_count=1
    assert rule.evaluate(_make_track(10, (320, 250), t0 + 1.0, 3), 3, t0 + 1.0) is None
    assert tw_bi.in_count == 1 and tw_bi.out_count == 0

    # B->A ক্রস cooldown-এর পরে (t0 + 4.0) -> out_count=1, net=0
    assert rule.evaluate(_make_track(10, (320, 160), t0 + 4.0, 4), 4, t0 + 4.0) is None
    assert tw_bi.in_count == 1 and tw_bi.out_count == 1
    assert tw_bi.to_dict()["net_count"] == 0

    # একমুখী ট্রিপওয়্যারে উল্টো দিকে প্রবেশ ('a_to_b' অনুমোদিত, যাবে 'b_to_a')
    rule_one = TripwireRule(enabled=True, cooldown_seconds=1.0)
    tw_one = rule_one.add_tripwire(
        name="Turnstile Exit One-Way",
        start_point=(100, 300),
        end_point=(500, 300),
        allowed_direction="a_to_b",
        tripwire_id="tw_one",
    )
    assert rule_one.evaluate(_make_track(22, (250, 340), t0, 1), 1, t0) is None
    breach = rule_one.evaluate(_make_track(22, (250, 260), t0 + 1.5, 2), 2, t0 + 1.5)
    assert breach is not None
    assert breach.event_type == "wrong_way_entry"
    assert breach.metadata["crossed_direction"] == "b_to_a"
    assert tw_one.wrong_way_count == 1

    # বাংলা AI রিপোর্ট
    inc = Incident(
        incident_id="tw_inc_001",
        event_type="wrong_way_entry",
        rule_name="TripwireRule",
        severity="high",
        track_id=22,
        metadata=breach.metadata,
    )
    rep = OfflineReportProvider().generate_report(inc, camera_name="South Turnstile")
    assert rep.compliance_category == "Gate Access & Directional Flow Compliance"
    assert "Turnstile Exit One-Way" in rep.title

    pipe = SingleCameraPipeline(camera_id="cam_tw_chk", name="Gate", source_uri="output/sample_test.mp4")
    assert "TripwireRule" in pipe.event_engine._rules

    logger.success("  ✓ TripwireRule জ্যামিতি, IN/OUT, Wrong-Way এবং Pipeline রেজিস্ট্রেশন সঠিক ✅")
    return True


def test_evidence_custody_manager() -> bool:
    """ধাপ ২: EvidenceCustodyManager (SHA-256 Seal, Verify, Tamper Detection, Missing/Unsealed)"""
    logger.info("\n[ধাপ ২] EvidenceCustodyManager ক্রিপ্টোগ্রাফিক অখণ্ডতা পরীক্ষা...")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        clip = root / "inc_sec_1.mp4"
        snap = root / "inc_sec_1.jpg"
        ledger = root / "custody_ledger.json"

        clip.write_bytes(b"MP4_MOCK_BINARY_PAYLOAD_V1" * 50)
        snap.write_bytes(b"JPG_MOCK_BINARY_PAYLOAD_V1" * 20)

        mgr = EvidenceCustodyManager(ledger_path=ledger, secret_key="phase23-test-secret", enabled=True)
        sealed = mgr.seal_evidence(
            incident_id="sec_001",
            camera_id="cam_001",
            clip_path=clip,
            snapshot_path=snap,
            event_type="fall_detected",
            severity="critical",
        )
        assert len(sealed["clip_sha256"]) == 64
        assert len(sealed["snapshot_sha256"]) == 64
        assert len(sealed["hmac_signature"]) == 64

        # ১. অক্ষুণ্ণ অবস্থায় VERIFIED
        v_ok = mgr.verify_evidence("sec_001")
        assert v_ok["status"] == "VERIFIED" and v_ok["verified"] is True
        assert v_ok["hmac_valid"] is True and v_ok["clip_match"] is True and v_ok["snapshot_match"] is True

        # ২. ফাইল ১ বাইট পরিবর্তন করলে TAMPERED
        clip.write_bytes(b"MP4_MOCK_BINARY_PAYLOAD_V1" * 50 + b"!")
        v_tamp = mgr.verify_evidence("sec_001")
        assert v_tamp["status"] == "TAMPERED" and v_tamp["verified"] is False
        assert v_tamp["clip_match"] is False and v_tamp["snapshot_match"] is True

        # ৩. ফাইল ডিলিট করলে MISSING
        clip.unlink()
        v_miss = mgr.verify_evidence("sec_001")
        assert v_miss["status"] == "MISSING" and v_miss["verified"] is False

        # ৪. সিল না করা আইডি -> UNSEALED
        assert mgr.verify_evidence("unknown_999")["status"] == "UNSEALED"

    logger.success("  ✓ EvidenceCustodyManager SHA-256 + HMAC টেম্পার ডিটেকশন সঠিক ✅")
    return True


def test_phase23_endpoints() -> bool:
    """ধাপ ৩: FastAPI /api/tripwires* এবং /api/evidence/* পরীক্ষা"""
    logger.info("\n[ধাপ ৩] FastAPI Phase 23 Tripwire & Evidence এন্ডপয়েন্ট পরীক্ষা...")

    with TestClient(app) as client:
        # ১. Tripwire তৈরি, তালিকা, রিসেট এবং ডিলিট
        r_add = client.post(
            "/api/cameras/cam_001/tripwires",
            json={
                "name": "Phase23 Test Gate",
                "start_point": [50, 240],
                "end_point": [590, 240],
                "allowed_direction": "a_to_b",
            },
        )
        assert r_add.status_code == 201, r_add.text
        tw_id = r_add.json()["tripwire"]["tripwire_id"]

        r_list = client.get("/api/tripwires?camera_id=cam_001")
        assert r_list.status_code == 200
        assert any(t["tripwire_id"] == tw_id for t in r_list.json()["tripwires"])

        r_rst = client.post("/api/tripwires/reset?camera_id=cam_001")
        assert r_rst.status_code == 200 and r_rst.json()["status"] == "reset"

        r_del = client.delete(f"/api/cameras/cam_001/tripwires/{tw_id}")
        assert r_del.status_code == 200 and r_del.json()["tripwire_id"] == tw_id

        # ২. Evidence Custody Ledger & Verify
        r_led = client.get("/api/evidence/ledger?limit=20")
        assert r_led.status_code == 200 and "total_sealed" in r_led.json()

        r_ver = client.get("/api/evidence/nonexistent_999/verify")
        assert r_ver.status_code == 200 and r_ver.json()["status"] == "UNSEALED"

    logger.success("  ✓ Phase 23 FastAPI Tripwire ও Evidence এন্ডপয়েন্ট সফল ✅")
    return True


def main() -> int:
    logger.info("=" * 64)
    logger.info("🚀 Dekhbal.ai — Phase 23 Verification Suite")
    logger.info("=" * 64)

    ok = (
        test_tripwire_rule_and_report()
        and test_evidence_custody_manager()
        and test_phase23_endpoints()
    )
    if ok:
        logger.success("\n🎉 Phase 23-এর সব পরীক্ষা সফলভাবে পাস করেছে!")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
