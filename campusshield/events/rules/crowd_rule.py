"""Dekhbal.ai — Crowd Density & Occupancy Analytics Rule (Phase 16)

Plan Part 14 (Long-term Roadmap -> v0.2 / Phase 16):
  - Real-time Scene & Zone Occupancy Counting (সক্রিয় ব্যক্তি গণনা)
  - Spatial Clustering / Stampede Risk Detection (কাছাকাছি ঘন জটলা শনাক্তকরণ)
  - Temporal Confirmation Window (ফ্লিকার / ফলস পজিটিভ প্রতিরোধ)
  - Rolling Occupancy Timeline & Peak Analytics (সময়ভিত্তিক ঘনত্বের ইতিহাস)
"""

from __future__ import annotations

import collections
import math
import threading
import time
from dataclasses import dataclass, field
from typing import Any

from loguru import logger

from campusshield.config.settings import settings
from campusshield.events.rules.zone_rule import Zone
from campusshield.events.schema import BaseRule, RuleResult
from campusshield.tracking.state import TrackState


@dataclass
class CrowdZone:
    """ভিড় বা ধারণক্ষমতা মনিটরিংয়ের জন্য নির্ধারিত এলাকা"""
    zone_id: str
    name: str
    polygon: list[tuple[int, int]]
    max_capacity: int = 5
    is_active: bool = True
    zone: Zone = field(init=False)

    def __post_init__(self) -> None:
        self.zone = Zone(
            zone_id=self.zone_id,
            name=self.name,
            polygon=self.polygon,
            zone_type="crowd_monitor",
            severity="high",
            color=(0, 180, 255),
            is_active=self.is_active,
        )

    def contains_point(self, point: tuple[int, int]) -> bool:
        return self.zone.contains_point(point)

    def to_dict(self) -> dict[str, Any]:
        return {
            "zone_id": self.zone_id,
            "name": self.name,
            "polygon": self.polygon,
            "zone_type": "crowd_monitor",
            "max_capacity": self.max_capacity,
            "is_active": self.is_active,
        }


def _classify_density(count: int, max_capacity: int, warning_ratio: float) -> str:
    """ব্যক্তি সংখ্যা ও ধারণক্ষমতা অনুযায়ী ঘনত্বের স্তর নির্ণয় করো"""
    if max_capacity <= 0:
        return "LOW"
    ratio = count / max_capacity
    if ratio >= 1.0:
        return "CRITICAL"
    if ratio >= warning_ratio:
        return "HIGH"
    if ratio >= 0.4:
        return "MODERATE"
    return "LOW"


def _detect_spatial_clusters(
    points: list[tuple[int, int]],
    distance_px: float,
    min_cluster_size: int,
) -> tuple[int, int, list[tuple[int, int]]]:
    """ব্যক্তিদের মধ্যকার দূরত্ব মেপে ঘন জটলা (Clusters) শনাক্ত করো (BFS Connected Components)।

    Returns:
        (cluster_count, max_cluster_size, cluster_centers)
    """
    n = len(points)
    if n < min_cluster_size:
        return 0, (1 if n > 0 else 0), []

    visited = [False] * n
    clusters: list[list[int]] = []
    dist_sq_limit = distance_px * distance_px

    for i in range(n):
        if visited[i]:
            continue
        queue = collections.deque([i])
        visited[i] = True
        component: list[int] = []

        while queue:
            curr = queue.popleft()
            component.append(curr)
            cx, cy = points[curr]
            for j in range(n):
                if not visited[j]:
                    nx, ny = points[j]
                    if (cx - nx) ** 2 + (cy - ny) ** 2 <= dist_sq_limit:
                        visited[j] = True
                        queue.append(j)

        clusters.append(component)

    dense_clusters = [c for c in clusters if len(c) >= min_cluster_size]
    max_size = max((len(c) for c in clusters), default=0)

    centers: list[tuple[int, int]] = []
    for c in dense_clusters:
        avg_x = int(sum(points[idx][0] for idx in c) / len(c))
        avg_y = int(sum(points[idx][1] for idx in c) / len(c))
        centers.append((avg_x, avg_y))

    return len(dense_clusters), max_size, centers


class CrowdRule(BaseRule):
    """Event Engine Rule: Crowd Density & Occupancy Analytics (Phase 16)

    বৈশিষ্ট্য:
      1. Scene-wide ও Zone-based রিয়েল-টাইম উপস্থিতি গণনা (Occupancy Counting)
      2. ধারণক্ষমতা অতিক্রম করলে ক্যালিব্রেটেড 'crowd_overload' ইনসিডেন্ট ট্রিগার
      3. টেম্পোরাল কনফার্মেশন উইন্ডো (ক্ষণস্থায়ী ওভারল্যাপে অযথা অ্যালার্ট বন্ধ)
      4. স্পেশিয়াল ক্লাস্টারিং অ্যানালাইসিস (অস্বাভাবিক জটলা/স্ট্যাম্পিড ঝুঁকি পরিমাপ)
      5. থ্রেড-সেফ টাইম-সিরিজ বাফার ও পিক স্ট্যাটিসটিক্স
    """

    def __init__(
        self,
        max_capacity: int | None = None,
        enabled: bool | None = None,
        confirmation_seconds: float | None = None,
        warning_ratio: float | None = None,
        critical_ratio: float | None = None,
        cluster_distance_px: float | None = None,
        min_cluster_size: int | None = None,
        crowd_zones: list[CrowdZone] | None = None,
    ):
        super().__init__(name="CrowdRule")
        self.enabled = settings.crowd.enabled if enabled is None else enabled
        self.max_capacity = max_capacity if max_capacity is not None else settings.crowd.default_max_capacity
        self.confirmation_seconds = (
            confirmation_seconds if confirmation_seconds is not None else settings.crowd.confirmation_seconds
        )
        self.warning_ratio = warning_ratio if warning_ratio is not None else settings.crowd.warning_ratio
        self.critical_ratio = critical_ratio if critical_ratio is not None else settings.crowd.critical_ratio
        self.cluster_distance_px = (
            cluster_distance_px if cluster_distance_px is not None else settings.crowd.cluster_distance_px
        )
        self.min_cluster_size = min_cluster_size if min_cluster_size is not None else settings.crowd.min_cluster_size

        self._lock = threading.RLock()
        self._crowd_zones: dict[str, CrowdZone] = {}
        if crowd_zones:
            for cz in crowd_zones:
                self._crowd_zones[cz.zone_id] = cz

        # target_key ("scene" or zone_id) -> প্রথম ধারণক্ষমতা অতিক্রমের টাইমস্ট্যাম্প
        self._overload_since: dict[str, float] = {}
        # সর্বশেষ স্টেট ও রোলিং অকুপেন্সি হিস্টোরি
        self._timeline: collections.deque[dict[str, Any]] = collections.deque(maxlen=300)
        self._last_sample_ts: float = 0.0
        self._current_count: int = 0
        self._current_density_level: str = "LOW"
        self._current_utilization_pct: float = 0.0
        self._current_cluster_count: int = 0
        self._current_max_cluster_size: int = 0
        self._current_cluster_centers: list[tuple[int, int]] = []
        self._current_zone_counts: dict[str, dict[str, Any]] = {}
        self._peak_count: int = 0
        self._peak_timestamp: float | None = None
        self._sum_counts: int = 0
        self._eval_frames: int = 0

    def evaluate(
        self,
        track_state: TrackState,
        frame_index: int,
        timestamp: float,
    ) -> RuleResult | None:
        """CrowdRule ব্যক্তি-ভিত্তিক নয়, পুরো ফ্রেম/দৃশ্য-ভিত্তিক। তাই এখানে None রিটার্ন করে।"""
        return None

    def configure(
        self,
        max_capacity: int | None = None,
        enabled: bool | None = None,
        confirmation_seconds: float | None = None,
    ) -> dict[str, Any]:
        """অ্যাডমিন কর্তৃক রানটাইমে ভিড় মনিটরিং কনফিগারেশন আপডেট করো"""
        with self._lock:
            if max_capacity is not None and max_capacity >= 1:
                self.max_capacity = int(max_capacity)
            if enabled is not None:
                self.enabled = bool(enabled)
                if not self.enabled:
                    self._overload_since.clear()
            if confirmation_seconds is not None and confirmation_seconds >= 0.0:
                self.confirmation_seconds = float(confirmation_seconds)
            self._current_density_level = _classify_density(
                self._current_count, self.max_capacity, self.warning_ratio
            )
            self._current_utilization_pct = round(
                (self._current_count / max(self.max_capacity, 1)) * 100.0, 1
            )
            logger.info(
                f"CrowdRule কনফিগারেশন আপডেট: enabled={self.enabled}, "
                f"max_capacity={self.max_capacity}, confirm={self.confirmation_seconds}s"
            )
            return self.get_occupancy_snapshot()

    def set_crowd_zones(self, zones: list[CrowdZone]) -> None:
        """ক্রাউড মনিটরিং জোন প্রতিস্থাপন করো"""
        with self._lock:
            self._crowd_zones.clear()
            for cz in zones:
                self._crowd_zones[cz.zone_id] = cz
            # জোন না থাকা পুরনো ওভারলোড টাইমার সাফ করো
            valid_keys = {"scene"} | set(self._crowd_zones.keys())
            for k in list(self._overload_since.keys()):
                if k not in valid_keys:
                    del self._overload_since[k]

    def clear_crowd_zones(self) -> None:
        """সব কাস্টম ক্রাউড জোন সরিয়ে শুধু দৃশ্য-ভিত্তিক (Scene-wide) মোডে ফিরে যাও"""
        self.set_crowd_zones([])

    def get_crowd_zones(self) -> list[CrowdZone]:
        with self._lock:
            return list(self._crowd_zones.values())

    def _evaluate_target(
        self,
        target_key: str,
        target_name: str,
        count: int,
        capacity: int,
        points: list[tuple[int, int]],
        track_ids: list[int],
        bboxes: list[tuple[int, int, int, int]],
        frame_index: int,
        timestamp: float,
    ) -> RuleResult | None:
        """একটি নির্দিষ্ট টার্গেট (পুরো ফ্রেম বা নির্দিষ্ট জোন) মূল্যায়ন করে অ্যালার্ট প্রয়োজন কি না তা নির্ণয় করো।"""
        cluster_count, max_cluster_size, _ = _detect_spatial_clusters(
            points, self.cluster_distance_px, self.min_cluster_size
        )
        density_level = _classify_density(count, capacity, self.warning_ratio)
        utilization_pct = round((count / max(capacity, 1)) * 100.0, 1)

        if not self.enabled or count < capacity:
            self._overload_since.pop(target_key, None)
            return None

        if target_key not in self._overload_since:
            self._overload_since[target_key] = timestamp

        overload_duration = round(timestamp - self._overload_since[target_key], 2)
        if overload_duration < self.confirmation_seconds:
            return None

        is_critical = (
            count >= math.ceil(capacity * self.critical_ratio)
            or (cluster_count > 0 and max_cluster_size >= self.min_cluster_size)
        )
        severity = "critical" if is_critical else "high"
        confidence = round(min(0.99, 0.78 + 0.04 * max(0, count - capacity + 1)), 3)

        # পুরো দৃশ্যের বা জটলার সম্মিলিত বাউন্ডিং বক্স তৈরি
        merged_bbox: tuple[int, int, int, int] | None = None
        if bboxes:
            merged_bbox = (
                min(b[0] for b in bboxes),
                min(b[1] for b in bboxes),
                max(b[2] for b in bboxes),
                max(b[3] for b in bboxes),
            )

        if overload_duration == 0.0 or frame_index % 15 == 0:
            logger.warning(
                f"👥 CROWD OVERLOAD [{target_name}]! Count={count}/{capacity} "
                f"({utilization_pct}%), Clusters={cluster_count}, Severity={severity}"
            )

        return RuleResult(
            rule_name=self.name,
            event_type="crowd_overload",
            severity=severity,
            confidence=confidence,
            timestamp=timestamp,
            frame_index=frame_index,
            track_id=None,
            bbox=merged_bbox,
            metadata={
                "zone_id": target_key,
                "zone_name": target_name,
                "current_count": count,
                "max_capacity": capacity,
                "utilization_pct": utilization_pct,
                "density_level": density_level,
                "cluster_count": cluster_count,
                "max_cluster_size": max_cluster_size,
                "overcrowded_duration": overload_duration,
                "track_ids": track_ids[:25],
            },
        )

    def evaluate_scene(
        self,
        track_states: dict[int, TrackState],
        frame_index: int,
        timestamp: float,
    ) -> list[RuleResult]:
        """পুরো ফ্রেমের সকল সক্রিয় ট্র্যাকের ঘনত্ব ও উপস্থিতি বিশ্লেষণ করো"""
        with self._lock:
            active_items: list[tuple[int, tuple[int, int], tuple[int, int], tuple[int, int, int, int]]] = []
            for tid, state in track_states.items():
                snap = state.latest
                if snap is None:
                    continue
                x1, y1, x2, y2 = snap.bbox
                foot_pt = ((x1 + x2) // 2, y2)
                active_items.append((tid, snap.center, foot_pt, snap.bbox))

            count = len(active_items)
            centers = [item[1] for item in active_items]
            track_ids = [item[0] for item in active_items]
            bboxes = [item[3] for item in active_items]

            cluster_count, max_cluster_size, cluster_centers = _detect_spatial_clusters(
                centers, self.cluster_distance_px, self.min_cluster_size
            )
            density_level = _classify_density(count, self.max_capacity, self.warning_ratio)
            utilization_pct = round((count / max(self.max_capacity, 1)) * 100.0, 1)

            # প্যাসিভ অকুপেন্সি মেট্রিক্স সবসময় আপডেট করো (অ্যালার্ট চালু থাকুক বা না থাকুক)
            self._current_count = count
            self._current_density_level = density_level
            self._current_utilization_pct = utilization_pct
            self._current_cluster_count = cluster_count
            self._current_max_cluster_size = max_cluster_size
            self._current_cluster_centers = cluster_centers
            self._eval_frames += 1
            self._sum_counts += count

            if count > self._peak_count:
                self._peak_count = count
                self._peak_timestamp = timestamp

            # রোলিং টাইমলাইন বাফার আপডেট
            if (
                self._last_sample_ts == 0.0
                or (timestamp - self._last_sample_ts) >= settings.crowd.sample_interval_seconds
                or (self._timeline and self._timeline[-1]["count"] != count)
            ):
                self._last_sample_ts = timestamp
                self._timeline.append({
                    "timestamp": round(timestamp, 2),
                    "time_label": time.strftime("%H:%M:%S", time.localtime(timestamp)),
                    "count": count,
                    "max_capacity": self.max_capacity,
                    "utilization_pct": utilization_pct,
                    "density_level": density_level,
                    "cluster_count": cluster_count,
                })
                # পুরনো স্যাম্পল ছাঁটা
                cutoff = timestamp - settings.crowd.history_window_seconds
                while len(self._timeline) > 1 and self._timeline[0]["timestamp"] < cutoff:
                    self._timeline.popleft()

            results: list[RuleResult] = []
            zone_counts: dict[str, dict[str, Any]] = {}

            active_zones = [cz for cz in self._crowd_zones.values() if cz.is_active]
            if active_zones:
                # জোন-ভিত্তিক ক্রাউড মনিটরিং
                self._overload_since.pop("scene", None)
                for cz in active_zones:
                    in_zone = [item for item in active_items if cz.contains_point(item[2])]
                    z_count = len(in_zone)
                    z_centers = [item[1] for item in in_zone]
                    z_tids = [item[0] for item in in_zone]
                    z_bboxes = [item[3] for item in in_zone]
                    z_density = _classify_density(z_count, cz.max_capacity, self.warning_ratio)
                    z_util = round((z_count / max(cz.max_capacity, 1)) * 100.0, 1)

                    zone_counts[cz.zone_id] = {
                        "zone_id": cz.zone_id,
                        "name": cz.name,
                        "count": z_count,
                        "max_capacity": cz.max_capacity,
                        "utilization_pct": z_util,
                        "density_level": z_density,
                    }

                    res = self._evaluate_target(
                        target_key=cz.zone_id,
                        target_name=cz.name,
                        count=z_count,
                        capacity=cz.max_capacity,
                        points=z_centers,
                        track_ids=z_tids,
                        bboxes=z_bboxes,
                        frame_index=frame_index,
                        timestamp=timestamp,
                    )
                    if res is not None:
                        results.append(res)
            else:
                # দৃশ্য-ভিত্তিক (Scene-wide) ক্রাউড মনিটরিং
                res = self._evaluate_target(
                    target_key="scene",
                    target_name="Full Camera View",
                    count=count,
                    capacity=self.max_capacity,
                    points=centers,
                    track_ids=track_ids,
                    bboxes=bboxes,
                    frame_index=frame_index,
                    timestamp=timestamp,
                )
                if res is not None:
                    results.append(res)

            self._current_zone_counts = zone_counts
            return results

    def get_occupancy_snapshot(self) -> dict[str, Any]:
        """বর্তমান ক্যামেরার রিয়েল-টাইম অকুপেন্সি ও ঘনত্বের স্ন্যাপশট"""
        with self._lock:
            avg_count = round(self._sum_counts / self._eval_frames, 2) if self._eval_frames > 0 else 0.0
            is_overloaded = self._current_count >= self.max_capacity and self.enabled
            if self._current_zone_counts:
                is_overloaded = self.enabled and any(
                    z["count"] >= z["max_capacity"] for z in self._current_zone_counts.values()
                )
            return {
                "enabled": self.enabled,
                "current_count": self._current_count,
                "max_capacity": self.max_capacity,
                "utilization_pct": self._current_utilization_pct,
                "density_level": self._current_density_level,
                "is_overloaded": is_overloaded,
                "cluster_count": self._current_cluster_count,
                "max_cluster_size": self._current_max_cluster_size,
                "cluster_centers": self._current_cluster_centers,
                "peak_count": self._peak_count,
                "peak_timestamp": self._peak_timestamp,
                "avg_count": avg_count,
                "confirmation_seconds": self.confirmation_seconds,
                "crowd_zones": [cz.to_dict() for cz in self._crowd_zones.values()],
                "zone_counts": list(self._current_zone_counts.values()),
            }

    def get_timeline(self, limit: int = 60) -> list[dict[str, Any]]:
        """সাম্প্রতিক অকুপেন্সি টাইম-সিরিজ ইতিহাস"""
        with self._lock:
            if limit <= 0:
                return []
            return list(self._timeline)[-limit:]

    def reset(self) -> None:
        """সব কাউন্টার ও রোলিং টাইমলাইন পরিষ্কার করো"""
        with self._lock:
            self._overload_since.clear()
            self._timeline.clear()
            self._last_sample_ts = 0.0
            self._current_count = 0
            self._current_density_level = "LOW"
            self._current_utilization_pct = 0.0
            self._current_cluster_count = 0
            self._current_max_cluster_size = 0
            self._current_cluster_centers = []
            self._current_zone_counts = {}
            self._peak_count = 0
            self._peak_timestamp = None
            self._sum_counts = 0
            self._eval_frames = 0
        logger.info("CrowdRule স্টেট রিসেট করা হয়েছে")
