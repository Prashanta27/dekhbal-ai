"""Dekhbal.ai — Emergency Lockdown & Evacuation Muster Roll-Call (Phase 24)

অগ্নিকাণ্ড, রাসায়নিক লিক বা ক্যাম্পাস লকডাউন জরুরি অবস্থায়:
  - কেন্দ্রীয় Emergency Mode (NORMAL / EVACUATION / LOCKDOWN / MEDICAL_CODE) ঘোষণা
  - প্রতিটি ক্যামেরা/সেক্টরের জন্য লাইভ Muster Roll-Call ক্লিয়ারেন্স ট্র্যাকিং
  - বেসলাইন উপস্থিতির সাথে বর্তমান ক্যামেরা উপস্থিতির তুলনা ('Still Inside Estimate')
"""

from __future__ import annotations

import threading
import time
from typing import Any

from loguru import logger

VALID_EMERGENCY_MODES = ("NORMAL", "EVACUATION", "LOCKDOWN", "MEDICAL_CODE")
VALID_MUSTER_STATES = ("PENDING", "CLEAR", "ASSISTANCE_NEEDED")


class EmergencyCommandManager:
    """জরুরি অবস্থা ঘোষণা, লকডাউন ও ইভাকুয়েশন মাস্টার রোল-কল ম্যানেজার"""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.mode: str = "NORMAL"
        self.reason: str = ""
        self.declared_by: str | None = None
        self.declared_at: float | None = None
        self.cleared_at: float | None = None
        self.baseline_occupancy: int = 0
        self.sectors: dict[str, dict[str, Any]] = {}
        self.history: list[dict[str, Any]] = []

    def declare(
        self,
        mode: str,
        reason: str,
        declared_by: str = "admin",
        sectors: list[dict[str, str]] | None = None,
        baseline_occupancy: int = 0,
        now: float | None = None,
    ) -> dict[str, Any]:
        norm_mode = (mode or "").strip().upper()
        if norm_mode not in VALID_EMERGENCY_MODES or norm_mode == "NORMAL":
            raise ValueError("জরুরি অবস্থা ঘোষণার জন্য EVACUATION, LOCKDOWN অথবা MEDICAL_CODE নির্বাচন করুন।")

        ts = float(now if now is not None else time.time())
        sector_map: dict[str, dict[str, Any]] = {}
        for idx, s in enumerate(sectors or []):
            sid = str(s.get("sector_id") or f"sector_{idx + 1}")
            sector_map[sid] = {
                "sector_id": sid,
                "name": str(s.get("name") or sid),
                "status": "PENDING",
                "updated_by": declared_by,
                "updated_at": ts,
                "note": "",
            }

        with self._lock:
            self.mode = norm_mode
            self.reason = reason.strip() or f"{norm_mode} protocol initiated"
            self.declared_by = declared_by
            self.declared_at = ts
            self.cleared_at = None
            self.baseline_occupancy = max(0, int(baseline_occupancy))
            self.sectors = sector_map

        logger.critical(
            f"🚨 EMERGENCY DECLARED: mode={norm_mode}, by={declared_by}, "
            f"sectors={len(sector_map)}, baseline_occ={self.baseline_occupancy}"
        )
        return self.get_status(live_occupancy=baseline_occupancy, now=ts)

    def update_sector_muster(
        self,
        sector_id: str,
        status: str,
        updated_by: str = "operator",
        note: str = "",
        now: float | None = None,
    ) -> dict[str, Any]:
        norm_status = (status or "").strip().upper()
        if norm_status not in VALID_MUSTER_STATES:
            raise ValueError(f"অবৈধ muster status '{status}'. বৈধ: {VALID_MUSTER_STATES}")

        ts = float(now if now is not None else time.time())
        with self._lock:
            if self.mode == "NORMAL":
                raise ValueError("বর্তমানে কোনো জরুরি অবস্থা সক্রিয় নেই।")
            sec = self.sectors.get(sector_id)
            if sec is None:
                raise KeyError(f"Sector '{sector_id}' পাওয়া যায়নি")
            sec["status"] = norm_status
            sec["updated_by"] = updated_by
            sec["updated_at"] = ts
            sec["note"] = note.strip()

        logger.info(f"✅ Muster Update [{sector_id}]: {norm_status} by {updated_by}")
        return self.get_status(now=ts)

    def clear(
        self,
        cleared_by: str = "admin",
        summary_note: str = "",
        now: float | None = None,
    ) -> dict[str, Any]:
        ts = float(now if now is not None else time.time())
        with self._lock:
            if self.mode != "NORMAL":
                duration = round(max(0.0, ts - float(self.declared_at or ts)), 1)
                self.history.insert(0, {
                    "mode": self.mode,
                    "reason": self.reason,
                    "declared_by": self.declared_by,
                    "declared_at": self.declared_at,
                    "cleared_by": cleared_by,
                    "cleared_at": ts,
                    "duration_sec": duration,
                    "summary_note": summary_note.strip(),
                    "sectors_total": len(self.sectors),
                    "sectors_cleared": sum(1 for s in self.sectors.values() if s["status"] == "CLEAR"),
                })
                self.history = self.history[:20]

            self.mode = "NORMAL"
            self.reason = ""
            self.cleared_at = ts
            self.sectors = {}

        logger.success(f"🟢 EMERGENCY CLEARED (All-Clear) by {cleared_by}")
        return self.get_status(now=ts)

    def get_status(
        self,
        live_occupancy: int | None = None,
        tripwire_net: int | None = None,
        now: float | None = None,
    ) -> dict[str, Any]:
        ref = float(now if now is not None else time.time())
        with self._lock:
            sector_list = list(self.sectors.values())
            total = len(sector_list)
            cleared = sum(1 for s in sector_list if s["status"] == "CLEAR")
            assist = sum(1 for s in sector_list if s["status"] == "ASSISTANCE_NEEDED")
            pending = total - cleared - assist
            pct = round((cleared / total) * 100.0, 1) if total > 0 else (100.0 if self.mode == "NORMAL" else 0.0)
            elapsed = round(max(0.0, ref - self.declared_at), 1) if (self.mode != "NORMAL" and self.declared_at) else 0.0

            return {
                "mode": self.mode,
                "is_emergency": self.mode != "NORMAL",
                "reason": self.reason,
                "declared_by": self.declared_by,
                "declared_at": self.declared_at,
                "cleared_at": self.cleared_at,
                "elapsed_sec": elapsed,
                "baseline_occupancy": self.baseline_occupancy,
                "live_occupancy": live_occupancy if live_occupancy is not None else self.baseline_occupancy,
                "tripwire_net_flow": tripwire_net,
                "muster_summary": {
                    "total_sectors": total,
                    "cleared": cleared,
                    "pending": pending,
                    "assistance_needed": assist,
                    "clearance_pct": pct,
                },
                "sectors": sector_list,
                "history": list(self.history),
            }
