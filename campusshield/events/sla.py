"""Dekhbal.ai — Incident SLA Watchdog & Responder Assignment Engine (Phase 24)

প্রতিটি নিরাপত্তা ইনসিডেন্টের তীব্রতা অনুযায়ী রেসপন্স সময়সীমা (SLA Deadline) পর্যবেক্ষণ,
অপারেটর অ্যাকনলেজমেন্ট ট্র্যাকিং এবং SLA লঙ্ঘন শনাক্ত করে।
"""

from __future__ import annotations

import threading
import time
from typing import Any

from loguru import logger

from campusshield.config.settings import settings


class SLAMonitor:
    """ইনসিডেন্ট রেসপন্স SLA ও অ্যাসাইনমেন্ট ট্র্যাকার"""

    def __init__(
        self,
        enabled: bool | None = None,
        critical_ack_seconds: float | None = None,
        high_ack_seconds: float | None = None,
        medium_ack_seconds: float | None = None,
        low_ack_seconds: float | None = None,
    ):
        self._lock = threading.RLock()
        self.enabled = settings.sla.enabled if enabled is None else bool(enabled)
        self.deadlines: dict[str, float] = {
            "critical": float(
                critical_ack_seconds if critical_ack_seconds is not None else settings.sla.critical_ack_seconds
            ),
            "high": float(high_ack_seconds if high_ack_seconds is not None else settings.sla.high_ack_seconds),
            "medium": float(
                medium_ack_seconds if medium_ack_seconds is not None else settings.sla.medium_ack_seconds
            ),
            "low": float(low_ack_seconds if low_ack_seconds is not None else settings.sla.low_ack_seconds),
        }
        self._acks: dict[str, dict[str, Any]] = {}

    def get_deadline_for_severity(self, severity: str) -> float:
        return self.deadlines.get((severity or "medium").lower(), self.deadlines["medium"])

    def acknowledge(
        self,
        incident_id: str,
        operator: str,
        assigned_to: str | None = None,
        notes: str = "",
        incident_start_time: float | None = None,
        now: float | None = None,
    ) -> dict[str, Any]:
        """অপারেটর ইনসিডেন্ট গ্রহণ ও রেসপন্ডার অ্যাসাইন করলে রেকর্ড করো"""
        ts = float(now if now is not None else time.time())
        latency = round(max(0.0, ts - float(incident_start_time)), 2) if incident_start_time else 0.0
        rec = {
            "incident_id": incident_id,
            "acknowledged_by": operator,
            "acknowledged_at": ts,
            "assigned_to": assigned_to or operator,
            "notes": notes.strip(),
            "ack_latency_sec": latency,
        }
        with self._lock:
            self._acks[incident_id] = rec
        logger.info(f"📋 SLA Acknowledged #{incident_id} by {operator} (Assigned: {rec['assigned_to']}, {latency}s)")
        return dict(rec)

    def get_ack(self, incident_id: str) -> dict[str, Any] | None:
        with self._lock:
            rec = self._acks.get(incident_id)
            return dict(rec) if rec else None

    def evaluate(
        self,
        incidents: list[dict[str, Any]],
        now: float | None = None,
    ) -> dict[str, Any]:
        """সকল ইনসিডেন্টের SLA অবস্থা ও সামগ্রিক কমপ্লায়েন্স মেট্রিক্স হিসাব করো"""
        ref = float(now if now is not None else time.time())
        with self._lock:
            acks = dict(self._acks)

        breached: list[dict[str, Any]] = []
        at_risk: list[dict[str, Any]] = []
        acked_count = 0
        open_unacked = 0
        latencies: list[float] = []
        per_incident: dict[str, dict[str, Any]] = {}

        for inc in incidents:
            iid = str(inc.get("incident_id", ""))
            sev = str(inc.get("severity", "medium")).lower()
            status = str(inc.get("status", "OPEN")).upper()
            start_ts = float(inc.get("start_time") or ref)
            deadline = self.get_deadline_for_severity(sev)
            elapsed = max(0.0, ref - start_ts)

            ack_rec = acks.get(iid)
            is_resolved = status == "RESOLVED"
            is_acked = ack_rec is not None or status in ("IN_PROGRESS", "RESOLVED")

            if ack_rec is not None:
                latencies.append(float(ack_rec.get("ack_latency_sec", 0.0)))

            if is_acked:
                acked_count += 1
                is_breached = (
                    float(ack_rec.get("ack_latency_sec", 0.0)) > deadline
                    if ack_rec is not None
                    else False
                )
                remaining = 0.0
            else:
                open_unacked += 1
                remaining = max(0.0, round(deadline - elapsed, 1))
                is_breached = self.enabled and (elapsed > deadline)

            item_meta = {
                "incident_id": iid,
                "severity": sev,
                "status": status,
                "deadline_sec": deadline,
                "elapsed_sec": round(elapsed, 1),
                "remaining_sec": remaining,
                "is_acknowledged": is_acked,
                "is_breached": is_breached,
                "acknowledged_by": ack_rec.get("acknowledged_by") if ack_rec else None,
                "assigned_to": ack_rec.get("assigned_to") if ack_rec else None,
                "notes": ack_rec.get("notes") if ack_rec else "",
            }
            per_incident[iid] = item_meta

            if not is_resolved and not is_acked:
                if is_breached:
                    breached.append(item_meta)
                elif remaining <= max(15.0, deadline * 0.25):
                    at_risk.append(item_meta)

        total = len(incidents)
        breached_total = sum(1 for v in per_incident.values() if v["is_breached"])
        compliance_pct = round(((total - breached_total) / max(total, 1)) * 100.0, 1) if total > 0 else 100.0
        avg_ack = round(sum(latencies) / len(latencies), 2) if latencies else 0.0

        return {
            "enabled": self.enabled,
            "deadlines": dict(self.deadlines),
            "total_evaluated": total,
            "acknowledged_count": acked_count,
            "open_unacked_count": open_unacked,
            "breached_count": len(breached),
            "at_risk_count": len(at_risk),
            "compliance_pct": compliance_pct,
            "avg_ack_latency_sec": avg_ack,
            "breached_incidents": breached,
            "at_risk_incidents": at_risk,
            "by_incident": per_incident,
            "timestamp": ref,
        }
