"""Dekhbal.ai — Perimeter Loitering & Abnormal Dwell-Time Rule (Phase 21)

কোনো ব্যক্তি সীমিত পরিসরের (roam_radius_px) মধ্যে দীর্ঘ সময় ধরে পায়চারি বা ঘোরাফেরা
করতে থাকলে (যা সম্পূর্ণ নিশ্চলতা নয়, বরং সন্দেহজনক লোইটারিং/পেসিং) 'loitering_detected'
অ্যালার্ট তৈরি করে।
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from loguru import logger

from campusshield.config.settings import settings
from campusshield.events.schema import BaseRule, RuleResult
from campusshield.tracking.state import TrackState


@dataclass
class _LoiterContext:
    anchor_center: tuple[int, int]
    last_center: tuple[int, int]
    entered_at: float
    last_seen: float
    total_path_px: float = 0.0
    alerted: bool = False


class LoiteringRule(BaseRule):
    """Event Engine Rule: Loitering / Perimeter Pacing Detection (Phase 21)"""

    def __init__(
        self,
        enabled: bool | None = None,
        roam_radius_px: float | None = None,
        min_movement_px: float | None = None,
        dwell_seconds: float | None = None,
        critical_seconds: float | None = None,
    ):
        super().__init__(name="LoiteringRule")
        self.enabled = settings.loitering.enabled if enabled is None else bool(enabled)
        self.roam_radius_px = (
            roam_radius_px if roam_radius_px is not None else settings.loitering.roam_radius_px
        )
        self.min_movement_px = (
            min_movement_px if min_movement_px is not None else settings.loitering.min_movement_px
        )
        self.dwell_seconds = (
            dwell_seconds if dwell_seconds is not None else settings.loitering.dwell_seconds
        )
        self.critical_seconds = (
            critical_seconds if critical_seconds is not None else settings.loitering.critical_seconds
        )
        self._contexts: dict[int, _LoiterContext] = {}

    def evaluate(
        self,
        track_state: TrackState,
        frame_index: int,
        timestamp: float,
    ) -> RuleResult | None:
        if not self.enabled:
            return None

        snap = track_state.latest
        if snap is None:
            return None

        tid = track_state.track_id
        ctx = self._contexts.get(tid)

        if ctx is None:
            self._contexts[tid] = _LoiterContext(
                anchor_center=snap.center,
                last_center=snap.center,
                entered_at=timestamp,
                last_seen=timestamp,
            )
            return None

        # পূর্ববর্তী ফ্রেম থেকে কতটুকু হেঁটেছে (step displacement)
        step_dist = math.hypot(snap.center[0] - ctx.last_center[0], snap.center[1] - ctx.last_center[1])
        ctx.last_center = snap.center
        ctx.last_seen = timestamp
        ctx.total_path_px += step_dist

        # অ্যাঙ্কর বৃত্তের ভেতর আছে কি না যাচাই
        anchor_dist = math.hypot(snap.center[0] - ctx.anchor_center[0], snap.center[1] - ctx.anchor_center[1])
        if anchor_dist > self.roam_radius_px:
            # ব্যক্তি এলাকা ত্যাগ করে চলে গেছে — অ্যাঙ্কর ও ডুয়েল টাইম রিসেট
            ctx.anchor_center = snap.center
            ctx.entered_at = timestamp
            ctx.total_path_px = 0.0
            ctx.alerted = False
            return None

        dwell_sec = round(timestamp - ctx.entered_at, 2)
        if dwell_sec < self.dwell_seconds:
            return None

        # একদম নিশ্চল হলে InactivityRule সামলাবে; লোইটারিংয়ের জন্য ন্যূনতম নড়াচড়া থাকতে হবে
        if ctx.total_path_px < self.min_movement_px:
            return None

        severity = "critical" if dwell_sec >= self.critical_seconds else "high"
        confidence = round(min(0.95, 0.72 + 0.008 * (dwell_sec - self.dwell_seconds)), 3)

        if not ctx.alerted:
            ctx.alerted = True
            logger.warning(
                f"🕒 LOITERING DETECTED! Track #{tid} lingered for {dwell_sec}s "
                f"(Path={ctx.total_path_px:.0f}px inside {self.roam_radius_px:.0f}px radius, Severity: {severity})"
            )

        return RuleResult(
            rule_name=self.name,
            event_type="loitering_detected",
            severity=severity,
            confidence=confidence,
            timestamp=timestamp,
            frame_index=frame_index,
            track_id=tid,
            bbox=snap.bbox,
            metadata={
                "dwell_seconds": dwell_sec,
                "roam_radius_px": self.roam_radius_px,
                "total_path_px": round(ctx.total_path_px, 1),
                "anchor_point": ctx.anchor_center,
            },
        )

    def reset(self) -> None:
        self._contexts.clear()
        logger.info("LoiteringRule স্টেট রিসেট করা হয়েছে")
