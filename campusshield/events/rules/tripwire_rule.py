"""Dekhbal.ai — Virtual Directional Tripwire & Gate Footfall Rule (Phase 23)

ক্যাম্পাসের গেট, করিডোর বা প্রবেশপথে ভার্চুয়াল লাইন টেনে:
  - দ্বিমুখী মানুষ গণনা (IN / OUT / Net Footfall)
  - একমুখী গেটে উল্টো দিক থেকে অনুপ্রবেশ ('wrong_way_entry') শনাক্ত করে।
"""

from __future__ import annotations

import math
import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

from loguru import logger

from campusshield.config.settings import settings
from campusshield.events.schema import BaseRule, RuleResult
from campusshield.tracking.state import TrackState

VALID_DIRECTIONS = ("both", "a_to_b", "b_to_a")


def _cross_product(ax: float, ay: float, bx: float, by: float, px: float, py: float) -> float:
    """লাইন AB থেকে বিন্দু P কোন পাশে আছে তার সাইনড এরিয়া (Cross Product)"""
    return (bx - ax) * (py - ay) - (by - ay) * (px - ax)


def _segments_intersect(
    p1: tuple[int, int],
    p2: tuple[int, int],
    q1: tuple[int, int],
    q2: tuple[int, int],
) -> float | None:
    """সেগমেন্ট (p1->p2) যদি ট্রিপওয়্যার (q1->q2) অতিক্রম করে তবে cross-side মান দাও, নইলে None"""
    if p1 == p2:
        return None
    d1 = _cross_product(q1[0], q1[1], q2[0], q2[1], p1[0], p1[1])
    d2 = _cross_product(q1[0], q1[1], q2[0], q2[1], p2[0], p2[1])

    # একই পাশে থাকলে ক্রস করেনি (অথবা ঠিক উভয়ে ০ হলে কলিনিয়ার)
    if (d1 > 0 and d2 > 0) or (d1 < 0 and d2 < 0) or (d1 == 0 and d2 == 0):
        return None

    # বিপরীত সেগমেন্ট চেক: (q1, q2) অবশ্যই (p1->p2)-এর বিপরীত পাশে থাকতে হবে
    s1 = _cross_product(p1[0], p1[1], p2[0], p2[1], q1[0], q1[1])
    s2 = _cross_product(p1[0], p1[1], p2[0], p2[1], q2[0], q2[1])
    if (s1 > 0 and s2 > 0) or (s1 < 0 and s2 < 0):
        return None

    # অতিক্রমের দিক নির্ণয়: d1 < 0 থেকে d2 > 0 => "a_to_b" (>0), উল্টোটা => "b_to_a" (<0)
    return d2 - d1


@dataclass
class Tripwire:
    """একটি ভার্চুয়াল গেট/লাইন ট্রিপওয়্যার"""
    tripwire_id: str
    name: str
    start_point: tuple[int, int]
    end_point: tuple[int, int]
    allowed_direction: str = "both"  # "both" | "a_to_b" | "b_to_a"
    is_active: bool = True
    camera_id: str = "cam_001"
    in_count: int = 0
    out_count: int = 0
    wrong_way_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "tripwire_id": self.tripwire_id,
            "name": self.name,
            "start_point": list(self.start_point),
            "end_point": list(self.end_point),
            "allowed_direction": self.allowed_direction,
            "is_active": self.is_active,
            "camera_id": self.camera_id,
            "in_count": self.in_count,
            "out_count": self.out_count,
            "net_count": self.in_count - self.out_count,
            "wrong_way_count": self.wrong_way_count,
        }


class TripwireRule(BaseRule):
    """Event Engine Rule: Directional Tripwire Footfall & Wrong-Way Detection (Phase 23)"""

    def __init__(
        self,
        tripwires: list[Tripwire] | None = None,
        enabled: bool | None = None,
        cooldown_seconds: float | None = None,
    ):
        super().__init__(name="TripwireRule")
        self._lock = threading.RLock()
        self.enabled = settings.tripwire.enabled if enabled is None else bool(enabled)
        self.cooldown_seconds = float(
            cooldown_seconds if cooldown_seconds is not None else settings.tripwire.cooldown_seconds
        )
        self._tripwires: list[Tripwire] = list(tripwires) if tripwires else []
        self._last_centers: dict[int, tuple[int, int]] = {}
        self._cross_cooldowns: dict[tuple[int, str], float] = {}

    def add_tripwire(
        self,
        name: str,
        start_point: tuple[int, int],
        end_point: tuple[int, int],
        allowed_direction: str = "both",
        camera_id: str = "cam_001",
        tripwire_id: str | None = None,
    ) -> Tripwire:
        norm_dir = (allowed_direction or "both").strip().lower()
        if norm_dir not in VALID_DIRECTIONS:
            raise ValueError(f"অবৈধ direction '{allowed_direction}'. বৈধ: {VALID_DIRECTIONS}")
        tw = Tripwire(
            tripwire_id=tripwire_id or f"tw_{str(uuid.uuid4())[:6]}",
            name=name,
            start_point=(int(start_point[0]), int(start_point[1])),
            end_point=(int(end_point[0]), int(end_point[1])),
            allowed_direction=norm_dir,
            camera_id=camera_id,
        )
        with self._lock:
            self._tripwires = [t for t in self._tripwires if t.tripwire_id != tw.tripwire_id]
            self._tripwires.append(tw)
        logger.info(f"📏 Tripwire যুক্ত হয়েছে: '{tw.name}' ({tw.start_point} -> {tw.end_point}, dir={tw.allowed_direction})")
        return tw

    def remove_tripwire(self, tripwire_id: str) -> bool:
        with self._lock:
            before = len(self._tripwires)
            self._tripwires = [t for t in self._tripwires if t.tripwire_id != tripwire_id]
            return len(self._tripwires) < before

    def get_tripwires(self) -> list[Tripwire]:
        with self._lock:
            return list(self._tripwires)

    def get_stats(self) -> dict[str, Any]:
        with self._lock:
            items = [t.to_dict() for t in self._tripwires]
            return {
                "tripwires": items,
                "total_in": sum(t.in_count for t in self._tripwires),
                "total_out": sum(t.out_count for t in self._tripwires),
                "total_wrong_way": sum(t.wrong_way_count for t in self._tripwires),
            }

    def reset_counts(self) -> None:
        with self._lock:
            for t in self._tripwires:
                t.in_count = 0
                t.out_count = 0
                t.wrong_way_count = 0
            self._cross_cooldowns.clear()

    def reset(self) -> None:
        with self._lock:
            self.reset_counts()
            self._last_centers.clear()
        logger.info("TripwireRule স্টেট রিসেট করা হয়েছে")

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
        curr = snap.center

        with self._lock:
            prev = self._last_centers.get(tid)
            self._last_centers[tid] = curr
            if prev is None or prev == curr or not self._tripwires:
                return None

            for tw in self._tripwires:
                if not tw.is_active:
                    continue
                cross_val = _segments_intersect(prev, curr, tw.start_point, tw.end_point)
                if cross_val is None or cross_val == 0:
                    continue

                cd_key = (tid, tw.tripwire_id)
                if (timestamp - self._cross_cooldowns.get(cd_key, 0.0)) < self.cooldown_seconds:
                    continue
                self._cross_cooldowns[cd_key] = timestamp

                direction = "a_to_b" if cross_val > 0 else "b_to_a"
                if direction == "a_to_b":
                    tw.in_count += 1
                else:
                    tw.out_count += 1

                if tw.allowed_direction != "both" and direction != tw.allowed_direction:
                    tw.wrong_way_count += 1
                    logger.warning(
                        f"⛔ WRONG-WAY BREACH! Track #{tid} crossed '{tw.name}' going {direction} "
                        f"(Allowed: {tw.allowed_direction})"
                    )
                    return RuleResult(
                        rule_name=self.name,
                        event_type="wrong_way_entry",
                        severity=settings.tripwire.wrong_way_severity,
                        confidence=0.91,
                        timestamp=timestamp,
                        frame_index=frame_index,
                        track_id=tid,
                        bbox=snap.bbox,
                        metadata={
                            "tripwire_id": tw.tripwire_id,
                            "tripwire_name": tw.name,
                            "crossed_direction": direction,
                            "allowed_direction": tw.allowed_direction,
                            "in_count": tw.in_count,
                            "out_count": tw.out_count,
                        },
                    )
        return None
