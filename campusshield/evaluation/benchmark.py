"""Dekhbal.ai — Benchmark Suite & Dataset Fixtures

Plan Part 4, 9, 14 & 15:
- Standard benchmark test cases (Ground Truth: Fall, ADL, Zone Intrusion, Zone Safe Walk)
- Realistic synthetic MP4 video generator for automated testing without requiring external 10GB downloads
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import cv2
import numpy as np
from loguru import logger

from campusshield.cv.detector import Detection, Keypoint, PersonPose
from campusshield.events.rules.zone_rule import Zone
from campusshield.tracking.state import TrackSnapshot, TrackState


@dataclass
class BenchmarkCase:
    """একটি নির্দিষ্ট ভ্যালিডেশন টেস্ট সিনারিও"""
    case_id: str
    name: str
    description: str
    category: str                         # "fall_positive", "fall_adl" (negative control), "zone_positive", "zone_negative"
    expected_event_type: str | None       # "fall_detected", "zone_intrusion", or None
    duration_sec: float
    video_path: Path | None = None
    zones: list[Zone] = field(default_factory=list)
    track_generator: Callable[[], tuple[TrackState, list[float]]] | None = None
    expected_track_id: int = 1


def create_pose_for_angle(
    torso_angle_deg: float,
    center_x: int = 320,
    center_y: int = 240,
    torso_length: float = 80.0,
) -> PersonPose:
    """টর্সো কোণ এবং অবস্থান অনুযায়ী ৩৪ কী-পয়েন্ট পোজ তৈরি করে।"""
    rad = math.radians(torso_angle_deg)
    # angle with vertical: dx = length * sin(rad), dy = length * cos(rad)
    dx = torso_length * math.sin(rad)
    dy = torso_length * math.cos(rad)

    # Shoulders
    s_x = center_x - dx / 2
    s_y = center_y - dy / 2
    # Hips
    h_x = center_x + dx / 2
    h_y = center_y + dy / 2

    kps = [
        Keypoint(x=int(center_x), y=int(s_y - 20), confidence=0.95, name="nose", index=0),
        Keypoint(x=int(s_x - 15), y=int(s_y), confidence=0.92, name="left_shoulder", index=11),
        Keypoint(x=int(s_x + 15), y=int(s_y), confidence=0.92, name="right_shoulder", index=12),
        Keypoint(x=int(h_x - 12), y=int(h_y), confidence=0.90, name="left_hip", index=23),
        Keypoint(x=int(h_x + 12), y=int(h_y), confidence=0.90, name="right_hip", index=24),
        Keypoint(x=int(h_x - 10), y=int(h_y + 40), confidence=0.88, name="left_knee", index=25),
        Keypoint(x=int(h_x + 10), y=int(h_y + 40), confidence=0.88, name="right_knee", index=26),
        Keypoint(x=int(h_x - 10), y=int(h_y + 80), confidence=0.85, name="left_ankle", index=27),
        Keypoint(x=int(h_x + 10), y=int(h_y + 80), confidence=0.85, name="right_ankle", index=28),
    ]
    return PersonPose(keypoints=kps)


class BenchmarkSuite:
    """ Dekhbal.ai ভ্যালিডেশন ও টেস্ট স্যুট।

    ৫টি সুনির্দিষ্ট ক্যাটাগরির ডেটা সরবরাহ করে:
      1. True Fall (Confirmed Fall): আকস্মিক পতন ও মেঝেতে শুয়ে থাকা
      2. ADL Sitting (Negative Control): চেয়ারে বসে থাকা (False Alarm Suppression)
      3. ADL Bending / Stumble (Negative Control): নিচু হয়ে কিছু তোলা ও পুনরায় দাঁড়ানো
      4. Zone Intrusion (Positive): সীমাবদ্ধ লাল পলিগনে প্রবেশ
      5. Zone Safe Walk (Negative Control): সীমাবদ্ধ জোনের পাশ দিয়ে নিরাপদে হেঁটে যাওয়া
    """

    @classmethod
    def get_standard_cases(cls, output_dir: Path | None = None) -> list[BenchmarkCase]:
        cases: list[BenchmarkCase] = []

        # ডিফল্ট জোন (১০০, ১০০ থেকে ৩০০, ৩০০)
        test_zone = Zone(
            zone_id="restricted_bench_01",
            name="Danger Chemical Zone",
            polygon=[(200, 200), (450, 200), (450, 420), (200, 420)],
            severity="critical",
        )

        # -------------------------------------------------------------
        # কেস ১: নিশ্চিত পতন (True Positive Fall)
        # -------------------------------------------------------------
        def gen_fall_track() -> tuple[TrackState, list[float]]:
            state = TrackState(track_id=1, buffer_size=30)
            state.max_height_seen = 260
            timestamps: list[float] = []
            now = 1000.0

            # ধাপ ১: স্বাভাবিক দাঁড়ানো (১ সেকেন্ড)
            for i in range(10):
                t = now + i * 0.1
                timestamps.append(t)
                pose = create_pose_for_angle(5.0, center_x=320, center_y=180)
                snap = TrackSnapshot(
                    center=(320, 180),
                    bbox=(280, 50, 360, 310), # w=80, h=260, ar=0.31
                    confidence=0.92,
                    aspect_ratio=0.31,
                    timestamp=t,
                    frame_index=i + 1,
                    pose=pose,
                    torso_angle=5.0,
                )
                state.history.append(snap)

            # ধাপ ২: দ্রুত পতন (Velocity spike & horizontal angle 75°)
            t_fall = now + 1.1
            timestamps.append(t_fall)
            pose_fall = create_pose_for_angle(75.0, center_x=340, center_y=300)
            snap_fall = TrackSnapshot(
                center=(340, 300),
                bbox=(230, 250, 450, 350), # w=220, h=100, ar=2.2
                confidence=0.88,
                aspect_ratio=2.2,
                timestamp=t_fall,
                frame_index=11,
                pose=pose_fall,
                torso_angle=75.0,
            )
            state.history.append(snap_fall)

            # ধাপ ৩: মেঝেতে নিশ্চল শুয়ে থাকা (৩.০ সেকেন্ড >= ২.৫ সেক কনফার্মেশন)
            for i in range(1, 32):
                t = t_fall + i * 0.1
                timestamps.append(t)
                snap_stay = TrackSnapshot(
                    center=(340, 300),
                    bbox=(230, 250, 450, 350),
                    confidence=0.88,
                    aspect_ratio=2.2,
                    timestamp=t,
                    frame_index=11 + i,
                    pose=pose_fall,
                    torso_angle=75.0,
                )
                state.history.append(snap_stay)

            return state, timestamps

        cases.append(BenchmarkCase(
            case_id="FALL_POS_01",
            name="True Positive: Forward Slip & Prolonged Fall",
            description="ব্যক্তি হেঁটে এসে হঠাৎ পিছলে মেঝেতে পড়ে ৩ সেকেন্ড নিশ্চল থাকেন।",
            category="fall_positive",
            expected_event_type="fall_detected",
            duration_sec=4.5,
            track_generator=gen_fall_track,
        ))

        # -------------------------------------------------------------
        # কেস ২: চেয়ারে বসে থাকা (ADL Sitting - False Positive Trap)
        # -------------------------------------------------------------
        def gen_sitting_track() -> tuple[TrackState, list[float]]:
            state = TrackState(track_id=2, buffer_size=30)
            state.max_height_seen = 260
            timestamps: list[float] = []
            now = 2000.0

            # বসে পড়ার পর শরীর সামান্য বাঁকানো (২৫°), অনুভূমিক কখনোই নয় (torso < 40°, AR 0.75)
            for i in range(40): # ৪ সেকেন্ড একটানা বসা
                t = now + i * 0.1
                timestamps.append(t)
                pose = create_pose_for_angle(25.0, center_x=320, center_y=230)
                snap = TrackSnapshot(
                    center=(320, 230),
                    bbox=(270, 150, 370, 310), # w=100, h=160, ar=0.625
                    confidence=0.90,
                    aspect_ratio=0.625,
                    timestamp=t,
                    frame_index=i + 1,
                    pose=pose,
                    torso_angle=25.0,
                )
                state.history.append(snap)
            return state, timestamps

        cases.append(BenchmarkCase(
            case_id="ADL_SIT_02",
            name="Negative Control (ADL): Sitting on Chair",
            description="ব্যক্তি সোজা হয়ে চেয়ারে ৪ সেকেন্ড বসে থাকেন। কোনো ফল অ্যালার্ট হওয়া চলবে না।",
            category="fall_adl",
            expected_event_type=None,
            duration_sec=4.0,
            track_generator=gen_sitting_track,
        ))

        # -------------------------------------------------------------
        # কেস ৩: মাটিতে পড়ে থাকা বস্তু তুলে দাঁড়ানো (ADL Bending / Stumble)
        # -------------------------------------------------------------
        def gen_bending_track() -> tuple[TrackState, list[float]]:
            state = TrackState(track_id=3, buffer_size=30)
            state.max_height_seen = 260
            timestamps: list[float] = []
            now = 3000.0

            # ১. দাঁড়ানো (১০ ফ্রেম)
            for i in range(10):
                t = now + i * 0.1
                timestamps.append(t)
                pose = create_pose_for_angle(5.0, center_x=320, center_y=180)
                snap = TrackSnapshot(
                    center=(320, 180),
                    bbox=(280, 50, 360, 310),
                    confidence=0.91,
                    aspect_ratio=0.31,
                    timestamp=t,
                    frame_index=i + 1,
                    pose=pose,
                    torso_angle=5.0,
                )
                state.history.append(snap)

            # ২. নিচু হয়ে কিছু তোলা (Torso 65°, AR 1.3) — ক্যান্ডিডেট হতে পারে কিন্তু সময় < ১.০ সেকেন্ড
            for i in range(8): # ০.৮ সেকেন্ড বাঁকা
                t = now + 1.0 + i * 0.1
                timestamps.append(t)
                pose = create_pose_for_angle(65.0, center_x=320, center_y=250)
                snap = TrackSnapshot(
                    center=(320, 250),
                    bbox=(250, 180, 390, 320),
                    confidence=0.85,
                    aspect_ratio=1.0,
                    timestamp=t,
                    frame_index=11 + i,
                    pose=pose,
                    torso_angle=65.0,
                )
                state.history.append(snap)

            # ৩. সাথে সাথে সোজা হয়ে দাঁড়িয়ে পড়া (Torso 10°, AR 0.3)
            for i in range(15):
                t = now + 1.8 + i * 0.1
                timestamps.append(t)
                pose = create_pose_for_angle(10.0, center_x=320, center_y=180)
                snap = TrackSnapshot(
                    center=(320, 180),
                    bbox=(280, 50, 360, 310),
                    confidence=0.92,
                    aspect_ratio=0.31,
                    timestamp=t,
                    frame_index=19 + i,
                    pose=pose,
                    torso_angle=10.0,
                )
                state.history.append(snap)

            return state, timestamps

        cases.append(BenchmarkCase(
            case_id="ADL_BEND_03",
            name="Negative Control (ADL): Bending Down & Standing Back Up",
            description="ব্যক্তি নিচে পড়ে যাওয়া চাবি তুলতে ১ সেকেন্ড ঝুঁকে আবার উঠে দাঁড়ান। সাপ্রেশন যাচাই।",
            category="fall_adl",
            expected_event_type=None,
            duration_sec=3.5,
            track_generator=gen_bending_track,
        ))

        # -------------------------------------------------------------
        # কেস ৪: রেস্ট্রিক্টেড জোনে অনুপ্রবেশ (Zone Intrusion True Positive)
        # -------------------------------------------------------------
        def gen_zone_intrusion_track() -> tuple[TrackState, list[float]]:
            state = TrackState(track_id=4, buffer_size=30)
            timestamps: list[float] = []
            now = 4000.0

            # ব্যক্তি পা ফেলে জোনের ভেতর প্রবেশ করেন: (250, 250) থেকে (350, 350) - foot contact y=350, x=300 (ইনসাইড!)
            for i in range(10):
                t = now + i * 0.1
                timestamps.append(t)
                snap = TrackSnapshot(
                    center=(300, 250),
                    bbox=(260, 150, 340, 350), # foot_point = (300, 350) -> test_zone এর ভেতরে
                    confidence=0.90,
                    aspect_ratio=0.40,
                    timestamp=t,
                    frame_index=i + 1,
                )
                state.history.append(snap)
            return state, timestamps

        cases.append(BenchmarkCase(
            case_id="ZONE_POS_04",
            name="True Positive: Restricted Zone Intrusion",
            description="ব্যক্তি সরাসরি সীমাবদ্ধ লাল জোনের ভেতরে প্রবেশ করে অবস্থান করছেন।",
            category="zone_positive",
            expected_event_type="restricted_entry",
            duration_sec=2.0,
            zones=[test_zone],
            track_generator=gen_zone_intrusion_track,
        ))

        # -------------------------------------------------------------
        # কেস ৫: জোনের পাশ দিয়ে নিরাপদে হেঁটে যাওয়া (Zone Safe Walk / Near Miss)
        # -------------------------------------------------------------
        def gen_zone_safe_track() -> tuple[TrackState, list[float]]:
            state = TrackState(track_id=5, buffer_size=30)
            timestamps: list[float] = []
            now = 5000.0

            # ব্যক্তি জোনের পাশ দিয়ে হেঁটে যান: x=100 (test_zone এর বামে, কোনো ওভারল্যাপ নেই)
            for i in range(15):
                t = now + i * 0.1
                timestamps.append(t)
                snap = TrackSnapshot(
                    center=(100, 250),
                    bbox=(60, 150, 140, 350), # foot_point = (100, 350) -> test_zone (x=200..450) এর বাইরে!
                    confidence=0.90,
                    aspect_ratio=0.40,
                    timestamp=t,
                    frame_index=i + 1,
                )
                state.history.append(snap)
            return state, timestamps

        cases.append(BenchmarkCase(
            case_id="ZONE_NEG_05",
            name="Negative Control: Near-Miss Perimeter Walk",
            description="ব্যক্তি সীমাবদ্ধ জোনের খুব পাশ দিয়ে নিরাপদ করিডোরে হেঁটে যাচ্ছেন। জোন অনুপ্রবেশ হবে না।",
            category="zone_negative",
            expected_event_type=None,
            duration_sec=2.5,
            zones=[test_zone],
            track_generator=gen_zone_safe_track,
        ))

        return cases


def generate_benchmark_videos(output_dir: Path) -> dict[str, Path]:
    """অটোমেটেড টেস্টের জন্য ৫টি বাস্তবসম্মত সিন্থেটিক ভিডিও ফাইল (.mp4) জেনারেট করে।

    প্রতিটি ভিডিওতে সুস্পষ্ট ভিজ্যুয়াল কিউ এবং মানুষ আকারের প্যাটার্ন আঁকা থাকে।
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    generated_paths: dict[str, Path] = {}
    fps = 20.0
    width, height = 640, 480
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")

    cases_meta = [
        ("fall_forward.mp4", "Fall Incident (Slip & Floor Stay)", "fall"),
        ("adl_sitting.mp4", "ADL Sitting Down", "sit"),
        ("adl_bending.mp4", "ADL Bending Keys Pickup", "bend"),
        ("zone_intrusion.mp4", "Restricted Area Intrusion", "zone_in"),
        ("zone_safe_walk.mp4", "Safe Perimeter Corridor Walk", "zone_safe"),
    ]

    for filename, title, behavior in cases_meta:
        path = output_dir / filename
        out = cv2.VideoWriter(str(path), fourcc, fps, (width, height))
        num_frames = 60 # ৩ সেকেন্ড ভিডিও

        for f in range(num_frames):
            frame = np.full((height, width, 3), (240, 240, 240), dtype=np.uint8)

            # হেডার তথ্য
            cv2.rectangle(frame, (0, 0), (width, 40), (40, 40, 40), -1)
            cv2.putText(
                frame,
                f"Benchmark: {title} | Frame {f+1}/{num_frames}",
                (15, 26),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (255, 255, 255),
                1,
            )

            # মেঝে লাইন
            cv2.line(frame, (0, 400), (width, 400), (180, 180, 180), 2)

            # রেস্ট্রিক্টেড জোন আঁকা (যদি জোন সিনারিও হয়)
            if "zone" in behavior:
                pts = np.array([[200, 200], [450, 200], [450, 400], [200, 400]], np.int32)
                overlay = frame.copy()
                cv2.fillPoly(overlay, [pts], (0, 0, 255))
                cv2.addWeighted(overlay, 0.2, frame, 0.8, 0, frame)
                cv2.polylines(frame, [pts], True, (0, 0, 220), 2)
                cv2.putText(frame, "RESTRICTED BAY", (220, 240), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 200), 2)

            # ব্যক্তি অবজেক্ট আঁকা (সিলুয়েট বা ববক্স)
            if behavior == "fall":
                if f < 15:
                    # সোজা দাঁড়িয়ে
                    cv2.rectangle(frame, (280, 140), (360, 400), (60, 60, 60), -1)
                    cv2.circle(frame, (320, 110), 25, (60, 60, 60), -1)
                else:
                    # মাটিতে অনুভূমিকভাবে পড়ে যাওয়া
                    cv2.rectangle(frame, (220, 330), (440, 395), (60, 60, 60), -1)
                    cv2.circle(frame, (200, 360), 20, (60, 60, 60), -1)
            elif behavior == "sit":
                # সোজা বসে থাকা
                cv2.rectangle(frame, (280, 220), (360, 395), (60, 60, 60), -1)
                cv2.circle(frame, (320, 185), 25, (60, 60, 60), -1)
            elif behavior == "bend":
                if f < 15 or f > 35:
                    # সোজা
                    cv2.rectangle(frame, (280, 140), (360, 400), (60, 60, 60), -1)
                    cv2.circle(frame, (320, 110), 25, (60, 60, 60), -1)
                else:
                    # কিছুক্ষণের জন্য ঝুঁকানো
                    cv2.rectangle(frame, (260, 240), (380, 395), (60, 60, 60), -1)
                    cv2.circle(frame, (240, 270), 20, (60, 60, 60), -1)
            elif behavior == "zone_in":
                # জোনের ভেতরে
                x = 220 + int(f * 2.0)
                cv2.rectangle(frame, (x, 180), (x + 60, 390), (50, 50, 150), -1)
            elif behavior == "zone_safe":
                # জোনের বাইরে বাঁ দিকে নিরাপদ হাঁটা
                x = 50 + int(f * 1.5)
                cv2.rectangle(frame, (x, 180), (x + 60, 390), (50, 150, 50), -1)

            out.write(frame)

        out.release()
        generated_paths[filename] = path

    logger.info(f"✓ {len(generated_paths)}টি সিন্থেটিক বেঞ্চমার্ক ভিডিও তৈরি সম্পন্ন: {output_dir}")
    return generated_paths
