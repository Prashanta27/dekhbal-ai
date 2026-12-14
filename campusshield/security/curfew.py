"""Dekhbal.ai — After-Hours Curfew & Elevated Sensitivity Schedule (Phase 22)

অফ-আওয়ার বা রাত্রীকালীন কারফিউ সময়ের মধ্যে (যেমন 22:00 থেকে 06:00, রাত পেরিয়ে পরদিন পর্যন্ত)
কোনো নিরাপত্তা ইনসিডেন্ট ঘটলে স্বয়ংক্রিয়ভাবে Severity আপগ্রেড করে ও মেটাডেটা ট্যাগ করে।
"""

from __future__ import annotations

import datetime
import re
import threading
from typing import Any

from loguru import logger

from campusshield.config.settings import settings
from campusshield.events.incident import Incident

_TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
_SEVERITY_UPGRADE = {
    "low": "medium",
    "medium": "high",
    "high": "critical",
    "critical": "critical",
}


def _parse_hhmm(value: str) -> tuple[int, int]:
    m = _TIME_RE.match(value.strip())
    if not m:
        raise ValueError(f"অবৈধ সময় ফরম্যাট '{value}'। 'HH:MM' (যেমন '22:00') ব্যবহার করুন।")
    return int(m.group(1)), int(m.group(2))


class CurfewManager:
    """থ্রেড-সেফ আফটার-আওয়ার্স কারফিউ পলিসি ও তীব্রতা বৃদ্ধিকারী"""

    def __init__(
        self,
        enabled: bool | None = None,
        start_time: str | None = None,
        end_time: str | None = None,
        active_days: list[int] | None = None,
    ):
        self._lock = threading.RLock()
        self.enabled: bool = settings.curfew.enabled if enabled is None else bool(enabled)
        st = (start_time or settings.curfew.start_time).strip()
        et = (end_time or settings.curfew.end_time).strip()
        _parse_hhmm(st)
        _parse_hhmm(et)
        self.start_time: str = st
        self.end_time: str = et
        days = active_days if active_days is not None else list(settings.curfew.active_days)
        self.active_days: list[int] = sorted({int(d) for d in days if 0 <= int(d) <= 6})

    def is_curfew_active(self, now: datetime.datetime | None = None) -> bool:
        """বর্তমান বা প্রদত্ত লোকাল সময়ে কারফিউ চালু আছে কি না (overnight wraparound সহ)"""
        with self._lock:
            if not self.enabled:
                return False
            dt = now or datetime.datetime.now()
            sh, sm = _parse_hhmm(self.start_time)
            eh, em = _parse_hhmm(self.end_time)
            start_min = sh * 60 + sm
            end_min = eh * 60 + em
            cur_min = dt.hour * 60 + dt.minute

            if start_min == end_min:
                # ২৪ ঘন্টা আর্মড মোড
                return dt.weekday() in self.active_days

            if start_min < end_min:
                # একই দিনের মধ্যে উইন্ডো (যেমন 09:00 -> 17:00)
                return dt.weekday() in self.active_days and (start_min <= cur_min < end_min)

            # রাত পেরোনো উইন্ডো (যেমন 22:00 -> 06:00)
            if cur_min >= start_min:
                return dt.weekday() in self.active_days
            if cur_min < end_min:
                prev_day = (dt.weekday() - 1) % 7
                return prev_day in self.active_days
            return False

    def apply_to_incident(
        self,
        incident: Incident,
        now: datetime.datetime | None = None,
    ) -> bool:
        """কারফিউ সক্রিয় থাকলে ইনসিডেন্টের তীব্রতা এক ধাপ বাড়িয়ে মেটাডেটা ট্যাগ করো"""
        if not self.is_curfew_active(now=now):
            return False

        old_sev = incident.severity.lower()
        new_sev = _SEVERITY_UPGRADE.get(old_sev, old_sev)
        incident.severity = new_sev
        incident.metadata["curfew_active"] = True
        incident.metadata["curfew_window"] = f"{self.start_time}-{self.end_time}"
        if old_sev != new_sev:
            incident.metadata["severity_escalated_from"] = old_sev
            logger.warning(
                f"🌙 CURFEW ESCALATION: Incident #{incident.incident_id} "
                f"({old_sev} -> {new_sev}) during {self.start_time}-{self.end_time}"
            )
        return True

    def get_config(self, now: datetime.datetime | None = None) -> dict[str, Any]:
        with self._lock:
            return {
                "enabled": self.enabled,
                "start_time": self.start_time,
                "end_time": self.end_time,
                "active_days": list(self.active_days),
                "is_currently_active": self.is_curfew_active(now=now),
            }

    def update_config(
        self,
        enabled: bool | None = None,
        start_time: str | None = None,
        end_time: str | None = None,
        active_days: list[int] | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            if start_time is not None:
                _parse_hhmm(start_time)
                self.start_time = start_time.strip()
            if end_time is not None:
                _parse_hhmm(end_time)
                self.end_time = end_time.strip()
            if active_days is not None:
                self.active_days = sorted({int(d) for d in active_days if 0 <= int(d) <= 6})
            if enabled is not None:
                self.enabled = bool(enabled)
            cfg = self.get_config()
        logger.info(
            f"🌙 CurfewPolicy আপডেট: enabled={cfg['enabled']}, "
            f"window={cfg['start_time']}-{cfg['end_time']}, armed={cfg['is_currently_active']}"
        )
        return cfg
