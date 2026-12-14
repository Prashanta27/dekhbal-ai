"""Dekhbal.ai — Event Schema & Base Rule

Plan Part 7: Event Engine Architecture
- BaseRule ABC: সব রুল (FallRule, ZoneRule, CrowdRule) এই ইন্টারফেস মানবে
- RuleResult: রুল মূল্যায়নের ফলাফল / সিকিউরিটি ইভেন্ট ডাটা
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from campusshield.tracking.state import TrackState


@dataclass
class RuleResult:
    """রুল ইঞ্জিন থেকে উৎপন্ন ইভেন্ট বা অ্যালার্ট ডাটা (Plan Part 7)"""
    rule_name: str                        # যেমন: "FallRule", "ZoneRule"
    event_type: str                       # যেমন: "fall_detected", "restricted_entry"
    severity: str                         # "info", "low", "medium", "high", "critical"
    confidence: float                     # 0.0 - 1.0
    timestamp: float                      # time.time()
    frame_index: int                      # ফ্রেম নম্বর
    track_id: int | None = None           # নির্দিষ্ট ব্যক্তির আইডি (প্রযোজ্য ক্ষেত্রে)
    bbox: tuple[int, int, int, int] | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def is_critical(self) -> bool:
        return self.severity == "critical"

    @property
    def is_alert_worthy(self) -> bool:
        """Dashboard বা নোটিফিকেশনে পাঠানোর উপযোগী কি না"""
        return self.severity in ("medium", "high", "critical")

    def to_dict(self) -> dict[str, Any]:
        """ডিকশনারি ফরম্যাটে রূপান্তর"""
        return {
            "rule_name": self.rule_name,
            "event_type": self.event_type,
            "severity": self.severity,
            "confidence": round(self.confidence, 4),
            "timestamp": self.timestamp,
            "frame_index": self.frame_index,
            "track_id": self.track_id,
            "bbox": self.bbox,
            "metadata": self.metadata,
        }


class BaseRule(ABC):
    """সব সেফটি এবং অপারেশনাল রুলের জন্য বেস ক্লাস।"""

    def __init__(self, name: str):
        self.name = name

    @abstractmethod
    def evaluate(
        self,
        track_state: TrackState,
        frame_index: int,
        timestamp: float,
    ) -> RuleResult | None:
        """একটি ব্যক্তির ট্র্যাক স্টেট বিশ্লেষণ করে কোনো নিয়ম লঙ্ঘিত হয়েছে কি না পরীক্ষা করো।

        Args:
            track_state: ব্যক্তির পজিশন ও পোজ হিস্টোরি (TrackState)
            frame_index: বর্তমান ফ্রেম নম্বর
            timestamp: বর্তমান ফ্রেমের সময় (time.time())

        Returns:
            RuleResult তৈরি হলে রিটার্ন করো, কোনো ঘটনা না ঘটলে None
        """
        ...

    def evaluate_scene(
        self,
        track_states: dict[int, TrackState],
        frame_index: int,
        timestamp: float,
    ) -> list[RuleResult]:
        """পুরো ফ্রেমের সকল ট্র্যাক একত্রে বিশ্লেষণ করো (যেমন CrowdRule)।

        ডিফল্টভাবে খালি লিস্ট রিটার্ন করে; যে রুলগুলো পুরো দৃশ্য বা জোনের
        জনসংখ্যা/ঘনত্ব বিশ্লেষণ করে তারা এই মেথড ওভাররাইড করবে।
        """
        return []

    @abstractmethod
    def reset(self) -> None:
        """রুলের অভ্যন্তরীণ স্টেট বা মেমরি পরিষ্কার করো।"""
        ...
