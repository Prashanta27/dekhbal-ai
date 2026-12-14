"""Dekhbal.ai — Track State Manager

Plan Part 3: প্রতি track_id-র history রাখা (buffer deque(maxlen=30))।
Plan Part 4: এই history থেকে FallRule-এর জন্য signals বের করা:
  1. Torso Angle (MediaPipe shoulders & hips midpoint)
  2. BBox Aspect Ratio (width / height)
  3. Vertical Velocity (centroid / torso downward movement)
  4. Height Drop Percentage (হঠাৎ উচ্চতা কমা)
  5. Inactivity Duration (একই স্থানে স্থির থাকার সময়কাল)
"""

from __future__ import annotations

import math
import time
from collections import deque
from dataclasses import dataclass, field

from loguru import logger

from campusshield.config.settings import settings
from campusshield.cv.detector import Detection, FrameDetections, PersonPose


def calculate_torso_angle(pose: PersonPose | None) -> float | None:
    """MediaPipe pose থেকে Torso Angle (ডিগ্রি) বের করো।

    Plan Part 4 সূত্র:
      shoulders midpoint (x_s, y_s)
      hips midpoint (x_h, y_h)
      dx = x_s - x_h
      dy = y_s - y_h
      angle = degrees(atan2(abs(dx), abs(dy)))

    কোণ পরিমাপ:
      - 0° - 30° : খাড়া দাঁড়িয়ে থাকা (Standing / Upright)
      - 20° - 50° : বসা বা সামান্য ঝুঁকে থাকা (Sitting / Bending)
      - 60° - 90° : শুয়ে পড়া বা অনুভূমিক (Lying / Fallen)
    """
    if pose is None:
        return None

    s_mid = pose.midpoint_shoulders
    h_mid = pose.midpoint_hips

    if s_mid is None or h_mid is None:
        return None

    x_s, y_s = s_mid
    x_h, y_h = h_mid

    dx = abs(x_s - x_h)
    dy = abs(y_s - y_h)

    # atan2(dx, dy): dy বড় হলে (উল্লম্ব) angle -> 0°, dx বড় হলে (অনুভূমিক) angle -> 90°
    angle_rad = math.atan2(dx, dy)
    return round(math.degrees(angle_rad), 1)


@dataclass
class TrackSnapshot:
    """এক মুহূর্তে একটি ফ্রেমের ট্র্যাক স্টেট স্ন্যাপশট"""
    center: tuple[int, int]
    bbox: tuple[int, int, int, int]
    confidence: float
    aspect_ratio: float
    timestamp: float                 # time.time()
    frame_index: int
    pose: PersonPose | None = None   # MediaPipe 33-point pose
    torso_angle: float | None = None # 0°-90° (0=vertical, 90=horizontal)

    @property
    def bbox_width(self) -> int:
        return self.bbox[2] - self.bbox[0]

    @property
    def bbox_height(self) -> int:
        return self.bbox[3] - self.bbox[1]


@dataclass
class TrackState:
    """একটি নির্দিষ্ট track_id-র পূর্ণাঙ্গ ইতিহাস ও রোলিং বাফার।

    Plan Part 3:
      deque(maxlen=30) এ position, bbox, aspect ratio, pose রাখুন।
      30 ফ্রেম ≈ ১-১.২ সেকেন্ড হিস্টোরি।
    """
    track_id: int
    buffer_size: int = 30
    history: deque[TrackSnapshot] = field(init=False)
    first_seen: float = 0.0          # প্রথম ফ্রেম ডিটেকশনের টাইম
    last_seen: float = 0.0           # সর্বশেষ ফ্রেম ডিটেকশনের টাইম
    total_updates: int = 0
    max_height_seen: int = 0         # দাঁড়িয়ে থাকা অবস্থার সর্বোচ্চ উচ্চতা

    def __post_init__(self):
        self.history = deque(maxlen=self.buffer_size)

    @property
    def is_active(self) -> bool:
        """শেষ ২ সেকেন্ডে দৃশ্যমান ছিল কি না"""
        return (time.time() - self.last_seen) < 2.0

    @property
    def latest(self) -> TrackSnapshot | None:
        """সর্বশেষ স্ন্যাপশট"""
        return self.history[-1] if self.history else None

    @property
    def previous(self) -> TrackSnapshot | None:
        """পূর্ববর্তী স্ন্যাপশট (১ ধাপ পেছনের)"""
        return self.history[-2] if len(self.history) >= 2 else None

    @property
    def centroid_trail(self) -> list[tuple[int, int]]:
        """সব সেন্ট্রয়েড বিন্দুর তালিকা (ট্র্যাজেক্টরি আঁকার জন্য)"""
        return [snap.center for snap in self.history]

    @property
    def duration_seconds(self) -> float:
        """ট্র্যাকিং শুরুর পর কত সেকেন্ড পার হয়েছে"""
        if self.first_seen == 0.0:
            return 0.0
        return self.last_seen - self.first_seen

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # Phase 4 Signals for Fall & Inactivity Detection
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    @property
    def current_torso_angle(self) -> float | None:
        """সাম্প্রতিক ফ্রেমের টর্সো অ্যাঙ্গেল"""
        snap = self.latest
        return snap.torso_angle if snap else None

    @property
    def current_aspect_ratio(self) -> float:
        """সাম্প্রতিক বাউন্ডিং বক্স অনুপাত (width / height)"""
        snap = self.latest
        return snap.aspect_ratio if snap else 0.0

    @property
    def vertical_velocity(self) -> float:
        """উল্লম্ব নিম্নমুখী গতি (পিক্সেল/ফ্রেম)।

        নিচের দিকে নামলে বেগ ধনাত্মক (+) হবে।
        আকস্মিক পতন (Fall Spike): v_y > 50 px/frame (Plan Part 4)।
        """
        if len(self.history) < 2:
            return 0.0

        curr = self.history[-1]
        prev = self.history[-2]
        delta_frames = max(1, curr.frame_index - prev.frame_index)

        # Centroid y coordinate:向下 y বাড়ে
        delta_y = curr.center[1] - prev.center[1]
        return round(delta_y / delta_frames, 2)

    @property
    def height_drop_pct(self) -> float:
        """দাঁড়িয়ে থাকা অবস্থার তুলনায় উচ্চতা কত শতাংশ কমেছে (০.০ - ১.০)।

        Plan Part 4:
          bbox height 40% drop (০.৪) = fall candidate
        """
        if not self.history or self.max_height_seen <= 0:
            return 0.0

        curr_h = self.history[-1].bbox_height
        drop = max(0, self.max_height_seen - curr_h)
        return round(drop / self.max_height_seen, 2)

    @property
    def inactivity_duration(self) -> float:
        """কত সেকেন্ড ধরে ব্যক্তিটি একটি নির্দিষ্ট পরিসীমার (১৫px) মধ্যে স্থির আছে।"""
        if len(self.history) < 3:
            return 0.0

        latest_pt = self.history[-1].center
        stationary_since = self.history[-1].timestamp

        # পেছনের দিকে গিয়ে দেখুন কতক্ষণ ধরে নড়াচড়া কম
        for snap in reversed(list(self.history)[:-1]):
            dist = math.hypot(snap.center[0] - latest_pt[0], snap.center[1] - latest_pt[1])
            if dist > 20.0:  # ২০ পিক্সেলের বেশি সরলে চলাফেরা করছে
                break
            stationary_since = snap.timestamp

        return round(self.history[-1].timestamp - stationary_since, 2)

    def is_horizontal(self, angle_thresh: float = 60.0, ar_thresh: float = 1.1) -> bool:
        """ব্যক্তিটি অনুভূমিক/শুয়ে থাকা অবস্থায় আছে কি না।

        টর্সো কোণ >= 60° অথবা বাউন্ডিং বক্স অ্যাসপেক্ট রেশিও > 1.1 হলে সত্য।
        """
        angle = self.current_torso_angle
        if angle is not None and angle >= angle_thresh:
            return True
        return self.current_aspect_ratio >= ar_thresh


class TrackStateManager:
    """সব সক্রিয় ট্র্যাকের স্টেট ও বাফার পরিচালনা করে।

    Plan Part 3:
      - প্রতি track_id-র শেষ 30 ফ্রেমের হিস্টোরি রোলিং বাফারে রাখে
      - ৫ সেকেন্ড নিষ্ক্রিয় থাকা ট্র্যাক স্বয়ংক্রিয়ভাবে মেমরি থেকে মুছে দেয়
    """

    def __init__(
        self,
        buffer_size: int = 30,
        stale_timeout: float = 5.0,
    ):
        self._buffer_size = buffer_size
        self._stale_timeout = stale_timeout
        self._tracks: dict[int, TrackState] = {}

    def update(self, frame_detections: FrameDetections) -> None:
        """এক ফ্রেমের ডিটেকশন ও পোজ দিয়ে ট্র্যাকার বাফার আপডেট করো।"""
        now = time.time()

        for det in frame_detections.detections:
            if det.track_id is None:
                continue

            tid = det.track_id

            if tid not in self._tracks:
                self._tracks[tid] = TrackState(
                    track_id=tid,
                    buffer_size=self._buffer_size,
                    first_seen=now,
                )

            state = self._tracks[tid]
            state.last_seen = now
            state.total_updates += 1

            # উচ্চতার সর্বোচ্চ রেকর্ড রাখা (স্বাভাবিক খাড়া অবস্থান ট্র্যাক করার জন্য)
            curr_h = det.height
            if curr_h > state.max_height_seen:
                state.max_height_seen = curr_h

            # টর্সো অ্যাঙ্গেল হিসাব
            torso_ang = calculate_torso_angle(det.pose)

            # স্ন্যাপশট বাফারে সংরক্ষণ
            state.history.append(
                TrackSnapshot(
                    center=det.center,
                    bbox=det.bbox,
                    confidence=det.confidence,
                    aspect_ratio=round(det.aspect_ratio, 2),
                    timestamp=now,
                    frame_index=frame_detections.frame_index,
                    pose=det.pose,
                    torso_angle=torso_ang,
                )
            )

        # ৫ সেকেন্ডের বেশি দেখা না যাওয়া ট্র্যাক মুছে ফেলা
        self._cleanup_stale(now)

    def get_state(self, track_id: int) -> TrackState | None:
        """নির্দিষ্ট track_id-র ট্র্যাক স্টেট রিটার্ন করো।"""
        return self._tracks.get(track_id)

    @property
    def active_tracks(self) -> dict[int, TrackState]:
        """বর্তমান সক্রিয় ট্র্যাকের তালিকা"""
        return {
            tid: state
            for tid, state in self._tracks.items()
            if state.is_active
        }

    @property
    def active_count(self) -> int:
        return len(self.active_tracks)

    @property
    def total_tracks_seen(self) -> int:
        return len(self._tracks)

    def _cleanup_stale(self, now: float) -> None:
        """নিষ্ক্রিয় ট্র্যাক মেমরি থেকে সরানো (Plan Part 3: ৫ সেকেন্ড)"""
        stale_ids = [
            tid
            for tid, state in self._tracks.items()
            if (now - state.last_seen) > self._stale_timeout
        ]
        for tid in stale_ids:
            del self._tracks[tid]

    def reset(self) -> None:
        """ভিডিও পরিবর্তন বা রিসেটের সময় বাফার খালি করা"""
        self._tracks.clear()
        logger.info("TrackStateManager বাফার রিসেট করা হয়েছে")
