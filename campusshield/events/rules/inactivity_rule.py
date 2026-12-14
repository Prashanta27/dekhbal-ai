"""Dekhbal.ai — Prolonged Inactivity / Worker-Down Rule (Phase 20)

দীর্ঘ সময় ধরে কোনো ব্যক্তি (বিশেষ করে ফ্যাক্টরি বা ল্যাবে) এক স্থানে নিশ্চল অবস্থায় থাকলে
'prolonged_inactivity' অ্যালার্ট তৈরি করে।
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from loguru import logger

from campusshield.config.settings import settings
from campusshield.events.schema import BaseRule, RuleResult
from campusshield.tracking.state import TrackState


@dataclass
class _TrackStationaryContext:
    anchor_center: tuple[int, int]
    stationary_since: float
    last_seen: float
    alerted: bool = False


class InactivityRule(BaseRule):
    """Event Engine Rule: Prolonged Inactivity / Worker-Down Detection (Phase 20)"""

    def __init__(
        self,
        enabled: bool | None = None,
        movement_radius_px: float | None = None,
        warning_seconds: float | None = None,
        critical_seconds: float | None = None,
    ):
        super().__init__(name="InactivityRule")
        self.enabled = settings.inactivity.enabled if enabled is None else bool(enabled)
        self.movement_radius_px = (
            movement_radius_px if movement_radius_px is not None else settings.inactivity.movement_radius_px
        )
        self.warning_seconds = (
            warning_seconds if warning_seconds is not None else settings.inactivity.warning_seconds
        )
        self.critical_seconds = (
            critical_seconds if critical_seconds is not None else settings.inactivity.critical_seconds
        )
        self._contexts: dict[int, _TrackStationaryContext] = {}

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
            self._contexts[tid] = _TrackStationaryContext(
                anchor_center=snap.center,
                stationary_since=timestamp,
                last_seen=timestamp,
            )
            return None

        dist = math.hypot(snap.center[0] - ctx.anchor_center[0], snap.center[1] - ctx.anchor_center[1])
        ctx.last_seen = timestamp

        if dist > self.movement_radius_px:
            ctx.anchor_center = snap.center
            ctx.stationary_since = timestamp
            ctx.alerted = False
            return None

        stationary_sec = round(timestamp - ctx.stationary_since, 2)
        if stationary_sec < self.warning_seconds:
            return None

        severity = "critical" if stationary_sec >= self.critical_seconds else "high"
        confidence = round(min(0.97, 0.78 + 0.01 * (stationary_sec - self.warning_seconds)), 3)

        if not ctx.alerted:
            ctx.alerted = True
            logger.warning(
                f"🛌 PROLONGED INACTIVITY! Track #{tid} motionless for {stationary_sec}s "
                f"(Anchor: {ctx.anchor_center}, Severity: {severity})"
            )

        return RuleResult(
            rule_name=self.name,
            event_type="prolonged_inactivity",
            severity=severity,
            confidence=confidence,
            timestamp=timestamp,
            frame_index=frame_index,
            track_id=tid,
            bbox=snap.bbox,
            metadata={
                "stationary_seconds": stationary_sec,
                "anchor_point": ctx.anchor_center,
                "movement_radius_px": self.movement_radius_px,
                "torso_angle": snap.torso_angle,
                "bbox_aspect_ratio": snap.aspect_ratio,
            },
        )

    def get_stationary_durations(self, now: float | None = None) -> dict[int, float]:
        import time as _t
        ref = now if now is not None else _t.time()
        return {
            tid: round(ref - ctx.stationary_since, 1)
            for tid, ctx in self._contexts.items()
            if (ref - ctx.last_seen) < 5.0
        }

    def reset(self) -> None:
        self._contexts.clear()
        logger.info("InactivityRule স্টেট রিসেট করা হয়েছে")
