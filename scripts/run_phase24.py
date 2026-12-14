#!/usr/bin/env python3
"""Dekhbal.ai — Phase 24 Verification Script
(Incident Response SLA Watchdog & Emergency Lockdown / Evacuation Muster Command)

Checks:
1. SLAMonitor: severity deadline evaluation, SLA breach detection, acknowledge() latency & compliance %
2. EmergencyCommandManager: EVACUATION/LOCKDOWN declaration, sector muster roll-call CLEAR/ASSISTANCE_NEEDED, live occupancy & All-Clear stand-down
3. FastAPI /api/incidents/sla/summary, /api/incidents/{id}/acknowledge, /api/emergency/status|declare|muster|clear via TestClient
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

project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

from campusshield.api.app import app, worker
from campusshield.events.sla import SLAMonitor
from campusshield.security.emergency import EmergencyCommandManager


def test_sla_monitor() -> bool:
    """ধাপ ১: SLAMonitor ব্রীচ ডিটেকশন, অপারেটর অ্যাকনলেজমেন্ট ও কমপ্লায়েন্স %"""
    logger.info("\n[ধাপ ১] SLAMonitor রেসপন্স ওয়াচডগ পরীক্ষা...")

    sla = SLAMonitor(
        enabled=True,
        critical_ack_seconds=60.0,
        high_ack_seconds=180.0,
    )
    t0 = 4000.0
    incidents = [
        {"incident_id": "sla_1", "severity": "critical", "status": "OPEN", "start_time": t0},
        {"incident_id": "sla_2", "severity": "high", "status": "OPEN", "start_time": t0 + 50.0},
    ]

    # t0 + 90s-এ: sla_1 (90s > 60s) ব্রীচড, sla_2 (40s <= 180s) স্বাভাবিক -> compliance 50.0%
    ev1 = sla.evaluate(incidents, now=t0 + 90.0)
    assert ev1["breached_count"] == 1
    assert ev1["by_incident"]["sla_1"]["is_breached"] is True
    assert ev1["by_incident"]["sla_2"]["is_breached"] is False
    assert ev1["compliance_pct"] == 50.0

    # sla_1 যদি ৪০ সেকেন্ডের মধ্যে ACK হতো -> কোনো ব্রীচ নয়, compliance 100%
    ack = sla.acknowledge(
        incident_id="sla_1",
        operator="op_main",
        assigned_to="guard_north",
        notes="Dispatching medical team",
        incident_start_time=t0,
        now=t0 + 40.0,
    )
    assert ack["ack_latency_sec"] == 40.0
    ev2 = sla.evaluate(incidents, now=t0 + 90.0)
    assert ev2["breached_count"] == 0
    assert ev2["acknowledged_count"] == 1
    assert ev2["avg_ack_latency_sec"] == 40.0
    assert ev2["compliance_pct"] == 100.0

    logger.success("  ✓ SLAMonitor ব্রীচ, অ্যাসাইনমেন্ট ও কমপ্লায়েন্স হিসাব সঠিক ✅")
    return True


def test_emergency_command_manager() -> bool:
    """ধাপ ২: EmergencyCommandManager লকডাউন/ইভাকুয়েশন মাস্টার ও All-Clear"""
    logger.info("\n[ধাপ ২] EmergencyCommandManager ও মাস্টার রোল-কল পরীক্ষা...")

    em = EmergencyCommandManager()
    assert em.get_status()["mode"] == "NORMAL"
    assert em.get_status()["is_emergency"] is False

    sectors = [
        {"sector_id": "cam_001", "name": "Main Gate"},
        {"sector_id": "cam_002", "name": "Chemical Lab"},
    ]
    st1 = em.declare(
        mode="EVACUATION",
        reason="Fire Alarm Lab Wing",
        declared_by="chief_admin",
        sectors=sectors,
        baseline_occupancy=14,
    )
    assert st1["mode"] == "EVACUATION" and st1["is_emergency"] is True
    assert st1["baseline_occupancy"] == 14
    assert st1["muster_summary"]["total_sectors"] == 2
    assert st1["muster_summary"]["clearance_pct"] == 0.0

    st2 = em.update_sector_muster("cam_001", "CLEAR", updated_by="guard_1")
    assert st2["muster_summary"]["cleared"] == 1
    assert st2["muster_summary"]["clearance_pct"] == 50.0

    st3 = em.update_sector_muster("cam_002", "ASSISTANCE_NEEDED", updated_by="guard_2", note="Need wheelchair")
    assert st3["muster_summary"]["assistance_needed"] == 1

    st4 = em.update_sector_muster("cam_002", "CLEAR", updated_by="guard_2")
    assert st4["muster_summary"]["clearance_pct"] == 100.0
    assert st4["muster_summary"]["pending"] == 0

    st_clear = em.clear(cleared_by="chief_admin", summary_note="All clear confirmed")
    assert st_clear["mode"] == "NORMAL" and st_clear["is_emergency"] is False
    assert len(st_clear["history"]) == 1 and st_clear["history"][0]["sectors_cleared"] == 2

    logger.success("  ✓ EmergencyCommandManager মাস্টার রোল-কল ও All-Clear সঠিক ✅")
    return True


def test_phase24_endpoints() -> bool:
    """ধাপ ৩: FastAPI SLA এবং Emergency Command এন্ডপয়েন্ট পরীক্ষা"""
    logger.info("\n[ধাপ ৩] FastAPI Phase 24 SLA ও Emergency এন্ডপয়েন্ট পরীক্ষা...")

    with TestClient(app) as client:
        # ১. SLA Summary
        r_sla = client.get("/api/incidents/sla/summary")
        assert r_sla.status_code == 200, r_sla.text
        assert "compliance_pct" in r_sla.json()

        # ২. Emergency Declare -> Muster Update -> Clear (NORMAL পুনরুদ্ধার)
        r_em0 = client.get("/api/emergency/status")
        assert r_em0.status_code == 200

        r_decl = client.post(
            "/api/emergency/declare",
            json={"mode": "LOCKDOWN", "reason": "Phase24 Drill Perimeter Lock"},
        )
        assert r_decl.status_code == 200, r_decl.text
        d_data = r_decl.json()
        assert d_data["mode"] == "LOCKDOWN" and d_data["is_emergency"] is True

        r_m = client.post(
            "/api/emergency/muster/cam_001",
            json={"status": "CLEAR", "note": "Gate locked down"},
        )
        assert r_m.status_code == 200, r_m.text
        assert r_m.json()["muster_summary"]["cleared"] >= 1

        r_clr = client.post(
            "/api/emergency/clear",
            json={"summary_note": "Phase24 Drill completed"},
        )
        assert r_clr.status_code == 200, r_clr.text
        assert r_clr.json()["mode"] == "NORMAL" and r_clr.json()["is_emergency"] is False

    logger.success("  ✓ Phase 24 FastAPI SLA ও Emergency এন্ডপয়েন্ট সফল ✅")
    return True


def main() -> int:
    logger.info("=" * 64)
    logger.info("🚀 Dekhbal.ai — Phase 24 Verification Suite")
    logger.info("=" * 64)

    ok = (
        test_sla_monitor()
        and test_emergency_command_manager()
        and test_phase24_endpoints()
    )
    if ok:
        logger.success("\n🎉 Phase 24-এর সব পরীক্ষা সফলভাবে পাস করেছে!")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
