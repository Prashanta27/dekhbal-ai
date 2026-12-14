"""Dekhbal.ai — Zone Intrusion Rule (Plan Part 5 & 14)

Restricted-area entry detection:
  - Model: None (Geometry-based Point-in-Polygon test)
  - Person reference point: Foot point (x_center, y_bottom) — মাটিতে স্পর্শবিন্দু
  - Debounce: নির্দিষ্ট সংখ্যক কনসিকিউটিভ ফ্রেম জোনের ভেতর থাকলে নিশ্চিত অনুপ্রবেশ
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import cv2
import numpy as np
from loguru import logger

from campusshield.config.settings import settings
from campusshield.events.schema import BaseRule, RuleResult
from campusshield.tracking.state import TrackState


@dataclass
class Zone:
    """একটি নির্দিষ্ট ভৌগোলিক সীমানা / বহুভুজ এলাকা (Polygon ROI)"""
    zone_id: str
    name: str
    polygon: list[tuple[int, int]]       # [(x1, y1), (x2, y2), ...] পিক্সেল স্থানাঙ্ক
    zone_type: str = "restricted"         # "restricted", "warning", "monitored"
    severity: str = "high"                # "medium", "high", "critical"
    color: tuple[int, int, int] = (0, 0, 255)  # BGR রঙ (Default: লাল)
    is_active: bool = True

    def contains_point(self, point: tuple[int, int]) -> bool:
        """Point-in-Polygon পরীক্ষা (Ray casting via OpenCV).

        পয়েন্টটি বহুভুজের ভেতরে বা সীমারেখায় থাকলে True।
        """
        if len(self.polygon) < 3:
            return False

        pts = np.array(self.polygon, dtype=np.int32)
        # cv2.pointPolygonTest: ভেতরে থাকলে >0, সীমারেখায় =0, বাইরে <0
        dist = cv2.pointPolygonTest(pts, (float(point[0]), float(point[1])), False)
        return dist >= 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "zone_id": self.zone_id,
            "name": self.name,
            "polygon": self.polygon,
            "zone_type": self.zone_type,
            "severity": self.severity,
            "is_active": self.is_active,
        }


class ZoneRule(BaseRule):
    """Event Engine Rule: নিষিদ্ধ এলাকায় অনুপ্রবেশ শনাক্তকরণ (Plan Part 5 & 14)

    মূল বৈশিষ্ট্য:
      1. Foot-point Ground Contact: ব্যক্তির বাউন্ডিং বক্সের নিচের মধ্যবিন্দু
         (foot position) দিয়ে পরীক্ষা করা হয়, যাতে ক্যামেরা পারস্পেকটিভের
         কারণে শরীরের উপরের অংশ ওভারল্যাপ হলেও ভুল অ্যালার্ট না আসে।
      2. Debounce: ফালস ফ্লিকার কমাতে একটানা N ফ্রেম ভেতরে থাকলে অ্যালার্ট কনফার্ম হয়।
    """

    def __init__(
        self,
        zones: list[Zone] | None = None,
        debounce_frames: int | None = None,
    ):
        super().__init__(name="ZoneRule")
        self.debounce_frames = (
            debounce_frames
            if debounce_frames is not None
            else settings.zone.debounce_frames
        )
        self._zones: dict[str, Zone] = {}
        if zones:
            for z in zones:
                self.add_zone(z)

        # (track_id, zone_id) -> একটানা কত ফ্রেম জোনের ভেতরে আছে
        self._consecutive_inside: dict[tuple[int, str], int] = {}
        # (track_id, zone_id) -> প্রথম প্রবেশের টাইমস্ট্যাম্প
        self._entry_timestamps: dict[tuple[int, str], float] = {}

    def add_zone(self, zone: Zone) -> None:
        """নতুন জোন যুক্ত করো"""
        self._zones[zone.zone_id] = zone
        logger.info(f"জোন যুক্ত হয়েছে: '{zone.name}' (id={zone.zone_id}, type={zone.zone_type})")

    def remove_zone(self, zone_id: str) -> None:
        """জোন অপসারণ করো"""
        if zone_id in self._zones:
            del self._zones[zone_id]

    def clear_zones(self) -> None:
        """সব জোন অপসারণ করো"""
        self._zones.clear()
        self._consecutive_inside.clear()
        self._entry_timestamps.clear()
        logger.info("ZoneRule: সব জোন নিষ্ক্রিয় ও অপসারণ করা হয়েছে")

    def get_zones(self) -> list[Zone]:
        """সব জোনের তালিকা"""
        return list(self._zones.values())

    def get_foot_point(self, bbox: tuple[int, int, int, int]) -> tuple[int, int]:
        """বাউন্ডিং বক্সের ফুট-পয়েন্ট (মাটিতে স্পর্শবিন্দু) গণনা।

        (x1, y1, x2, y2) -> ((x1 + x2) // 2, y2)
        """
        x1, y1, x2, y2 = bbox
        return ((x1 + x2) // 2, y2)

    def evaluate(
        self,
        track_state: TrackState,
        frame_index: int,
        timestamp: float,
    ) -> RuleResult | None:
        """একটি ব্যক্তির ফুট পয়েন্ট কোনো জোনের মধ্যে পড়েছে কি না পরীক্ষা করো।"""
        snap = track_state.latest
        if snap is None:
            return None

        tid = track_state.track_id
        foot_pt = self.get_foot_point(snap.bbox)

        for zone_id, zone in self._zones.items():
            if not zone.is_active:
                continue

            pair_key = (tid, zone_id)
            is_inside = zone.contains_point(foot_pt)

            if is_inside:
                # কাউন্টার বৃদ্ধি করো
                count = self._consecutive_inside.get(pair_key, 0) + 1
                self._consecutive_inside[pair_key] = count

                if pair_key not in self._entry_timestamps:
                    self._entry_timestamps[pair_key] = timestamp

                # Debounce পার হলে অ্যালার্ট তৈরি করো
                if count >= self.debounce_frames:
                    dwell_time = round(timestamp - self._entry_timestamps[pair_key], 2)

                    # প্রথম কনফার্মেশনে লগ দিন
                    if count == self.debounce_frames:
                        logger.warning(
                            f"🚨 RESTRICTED ENTRY! Track #{tid} entered zone '{zone.name}' "
                            f"(Foot: {foot_pt}, Severity: {zone.severity})"
                        )

                    return RuleResult(
                        rule_name=self.name,
                        event_type="restricted_entry",
                        severity=zone.severity,
                        confidence=0.95,
                        timestamp=timestamp,
                        frame_index=frame_index,
                        track_id=tid,
                        bbox=snap.bbox,
                        metadata={
                            "zone_id": zone_id,
                            "zone_name": zone.name,
                            "zone_type": zone.zone_type,
                            "foot_point": foot_pt,
                            "dwell_time": dwell_time,
                            "consecutive_frames": count,
                        },
                    )
            else:
                # জোনের বাইরে গেলে কাউন্টার ও টাইমার রিসেট করো
                if pair_key in self._consecutive_inside:
                    del self._consecutive_inside[pair_key]
                if pair_key in self._entry_timestamps:
                    del self._entry_timestamps[pair_key]

        return None

    def reset(self) -> None:
        """ট্র্যাকিং স্টেট ও টাইমার পরিষ্কার করো"""
        self._consecutive_inside.clear()
        self._entry_timestamps.clear()
        logger.info("ZoneRule স্টেট রিসেট করা হয়েছে")
