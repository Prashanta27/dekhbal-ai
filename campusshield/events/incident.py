"""Dekhbal.ai — Incident Schema & Lifecycle

Plan Part 7: Event Engine & Incident Management
- Incident: একটি পূর্ণাঙ্গ সিকিউরিটি ঘটনা (যাতে ডুপ্লিকেট অ্যালার্ট স্প্যামিং না হয়)
- Lifecycle: OPEN -> IN_PROGRESS -> RESOLVED
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class IncidentStatus(str, Enum):
    OPEN = "OPEN"                      # নতুন ঘটনা শনাক্ত
    IN_PROGRESS = "IN_PROGRESS"        # ঘটনা চলমান (ব্যক্তি এখনো পড়ে আছে বা জোনে আছে)
    RESOLVED = "RESOLVED"              # ঘটনা সমাপ্ত (ব্যক্তি উঠে দাঁড়িয়েছে বা বের হয়েছে)


@dataclass
class Incident:
    """একটি সমন্বিত সিকিউরিটি ঘটনা (Plan Part 7 ও Part 11)"""
    incident_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    event_type: str = "general"                 # "fall_detected", "restricted_entry", "crowd_detected"
    rule_name: str = ""                         # কোন রুল থেকে উৎপত্তি
    severity: str = "medium"                    # "low", "medium", "high", "critical"
    status: IncidentStatus = IncidentStatus.OPEN
    track_id: int | None = None
    start_time: float = field(default_factory=time.time)
    last_seen_time: float = field(default_factory=time.time)
    start_frame: int = 0
    last_frame: int = 0
    confidence: float = 0.90
    bbox: tuple[int, int, int, int] | None = None
    clip_reference: str | None = None           # ভিডিও ক্লিপ লোকেশন (/clips/inc_id.mp4)
    snapshot_path: str | None = None            # অ্যালার্ট প্রমাণের ইমেজ লোকেশন
    metadata: dict[str, Any] = field(default_factory=dict)
    alert_count: int = 1                        # মোট কত ফ্রেম জুড়ে ঘটনাটি ডিটেক্ট হয়েছে

    @property
    def duration_seconds(self) -> float:
        """ঘটনার স্থায়িত্বকাল (সেকেন্ডে)"""
        return round(self.last_seen_time - self.start_time, 2)

    @property
    def is_active(self) -> bool:
        return self.status in (IncidentStatus.OPEN, IncidentStatus.IN_PROGRESS)

    def to_dict(self) -> dict[str, Any]:
        """API বা ডাটাবেজে পাঠানোর জন্য ডিকশনারি রূপান্তর"""
        return {
            "incident_id": self.incident_id,
            "event_type": self.event_type,
            "rule_name": self.rule_name,
            "severity": self.severity,
            "status": self.status.value,
            "track_id": self.track_id,
            "start_time": self.start_time,
            "last_seen_time": self.last_seen_time,
            "duration_seconds": self.duration_seconds,
            "start_frame": self.start_frame,
            "last_frame": self.last_frame,
            "confidence": self.confidence,
            "bbox": self.bbox,
            "clip_reference": self.clip_reference,
            "snapshot_path": self.snapshot_path,
            "metadata": self.metadata,
            "alert_count": self.alert_count,
        }
