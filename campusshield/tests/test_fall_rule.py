"""Dekhbal.ai — FallRule Unit & State Machine Tests

Plan Part 14 Test Criteria:
  "false positive (বসে পড়া) এবং true positive (আসল পতন) আলাদা করতে পারছে কি না"
"""

import time

from campusshield.cv.detector import Detection, Keypoint, PersonPose
from campusshield.events.rules.fall_rule import FallRule, FallState
from campusshield.tracking.state import TrackSnapshot, TrackState, TrackStateManager


def create_mock_pose(torso_angle_deg: float) -> PersonPose:
    """নির্দিষ্ট টর্সো কোণের একটি মক পোজ তৈরি করে।"""
    # shoulders midpoint at (100, 100)
    # hips midpoint positioned according to torso_angle_deg
    import math
    rad = math.radians(torso_angle_deg)
    length = 100.0  # torso length in pixels
    # angle with vertical: dx = length * sin(rad), dy = length * cos(rad)
    dx = int(length * math.sin(rad))
    dy = int(length * math.cos(rad))

    h_x = 100 + dx
    h_y = 100 + dy

    kps = [
        # Left & Right shoulders
        Keypoint(x=100 - 15, y=100, confidence=0.9, name="left_shoulder", index=11),
        Keypoint(x=100 + 15, y=100, confidence=0.9, name="right_shoulder", index=12),
        # Left & Right hips
        Keypoint(x=h_x - 12, y=h_y, confidence=0.9, name="left_hip", index=23),
        Keypoint(x=h_x + 12, y=h_y, confidence=0.9, name="right_hip", index=24),
    ]
    return PersonPose(keypoints=kps)


def test_standing_person_normal():
    """খাড়া দাঁড়িয়ে থাকা মানুষ স্বাভাবিক (NORMAL) থাকবে।"""
    rule = FallRule(confirmation_seconds=2.5)
    state = TrackState(track_id=1, buffer_size=30)
    now = 1000.0

    # 10 frames of standing upright (angle 5°, aspect ratio 0.35)
    for i in range(10):
        t = now + i * 0.1
        pose = create_mock_pose(5.0)
        snap = TrackSnapshot(
            center=(100, 200),
            bbox=(70, 50, 130, 350),  # w=60, h=300, ar=0.20
            confidence=0.9,
            aspect_ratio=0.20,
            timestamp=t,
            frame_index=i + 1,
            pose=pose,
            torso_angle=5.0,
        )
        state.max_height_seen = 300
        state.history.append(snap)
        result = rule.evaluate(state, frame_index=i + 1, timestamp=t)
        assert result is None
        assert rule.get_track_fall_state(1) == FallState.NORMAL


def test_sitting_down_suppressed():
    """চেয়ারে বসে পড়া (Sitting down) ফলস পজিটিভ বাতিল করতে পারছে কি না।

    বসে পড়ার বৈশিষ্ট্য:
      - Torso angle 25° (কখনোই >= 60° নয়)
      - Aspect ratio ~0.85 (কখনোই >= 1.2 নয়)
      - উচ্চতা কিছুটা কমেছে (standing 300px -> sitting 180px)
    ফলাফল: FallRule এটাকে NORMAL রাখবে এবং কোনো CONFIRMED_FALL ট্রিগার করবে না।
    """
    rule = FallRule(confirmation_seconds=2.5)
    state = TrackState(track_id=2, buffer_size=30)
    state.max_height_seen = 300
    now = 1000.0

    # 35 frames (3.5 seconds) of sitting down
    for i in range(35):
        t = now + i * 0.1
        pose = create_mock_pose(25.0)  # upright spine while sitting
        snap = TrackSnapshot(
            center=(100, 250),
            bbox=(60, 150, 140, 330),  # w=80, h=180, ar=0.44
            confidence=0.9,
            aspect_ratio=0.44,
            timestamp=t,
            frame_index=i + 1,
            pose=pose,
            torso_angle=25.0,
        )
        state.history.append(snap)
        result = rule.evaluate(state, frame_index=i + 1, timestamp=t)

        # কোনো কনফার্মড ফল হওয়া যাবে না
        assert rule.get_track_fall_state(2) == FallState.NORMAL
        assert result is None


def test_stumble_and_stand_back_up():
    """হোঁচট খেয়ে সাথে সাথে দাঁড়িয়ে গেলে ফলস অ্যালার্ম বাতিল হয় কি না।"""
    rule = FallRule(confirmation_seconds=2.5)
    state = TrackState(track_id=3, buffer_size=30)
    state.max_height_seen = 300
    now = 1000.0

    # Frame 1-5: স্বাভাবিক দাঁড়ানো
    for i in range(5):
        t = now + i * 0.1
        pose = create_mock_pose(5.0)
        snap = TrackSnapshot(
            center=(100, 200),
            bbox=(70, 50, 130, 350),
            confidence=0.9,
            aspect_ratio=0.20,
            timestamp=t,
            frame_index=i + 1,
            pose=pose,
            torso_angle=5.0,
        )
        state.history.append(snap)
        rule.evaluate(state, frame_index=i + 1, timestamp=t)

    # Frame 6: হোঁচট খেলো (Torso 70°, AR 1.3) -> FALL_CANDIDATE
    t = now + 6 * 0.1
    pose = create_mock_pose(70.0)
    snap = TrackSnapshot(
        center=(100, 320),
        bbox=(50, 260, 200, 360),  # w=150, h=100, ar=1.5
        confidence=0.85,
        aspect_ratio=1.5,
        timestamp=t,
        frame_index=6,
        pose=pose,
        torso_angle=70.0,
    )
    state.history.append(snap)
    cand_res = rule.evaluate(state, frame_index=6, timestamp=t)
    assert rule.get_track_fall_state(3) == FallState.FALL_CANDIDATE
    assert cand_res is not None
    assert cand_res.event_type == "fall_candidate"

    # Frame 7-12: ১ সেকেন্ডের মধ্যে উঠে দাঁড়ালো (Torso 15°, AR 0.3)
    t = now + 12 * 0.1  # 0.6s later (way before 2.5s confirmation)
    pose = create_mock_pose(15.0)
    snap = TrackSnapshot(
        center=(100, 200),
        bbox=(70, 60, 130, 340),
        confidence=0.9,
        aspect_ratio=0.25,
        timestamp=t,
        frame_index=12,
        pose=pose,
        torso_angle=15.0,
    )
    state.history.append(snap)
    rule.evaluate(state, frame_index=12, timestamp=t)

    # পরীক্ষা: ব্যক্তি উঠে দাঁড়ানোর কারণে স্টেট পুনরায় NORMAL হয়েছে
    assert rule.get_track_fall_state(3) == FallState.NORMAL


def test_actual_fall_true_positive():
    """আসল পতন: আকস্মিক পতন ও মাটিতে পড়ে থাকা শনাক্ত করা (CONFIRMED_FALL)।"""
    rule = FallRule(confirmation_seconds=2.5)
    state = TrackState(track_id=4, buffer_size=30)
    state.max_height_seen = 300
    now = 1000.0

    # 1. দাঁড়ানো অবস্থা
    pose = create_mock_pose(5.0)
    snap = TrackSnapshot(
        center=(100, 200),
        bbox=(70, 50, 130, 350),
        confidence=0.9,
        aspect_ratio=0.20,
        timestamp=now,
        frame_index=1,
        pose=pose,
        torso_angle=5.0,
    )
    state.history.append(snap)
    rule.evaluate(state, 1, now)

    # 2. আকস্মিক পতন (তীব্র বেগ, উচ্চতা হ্রাস, টর্সো কোণ অনুভূমিক)
    t_fall = now + 0.1
    pose_fallen = create_mock_pose(80.0)
    snap_fallen = TrackSnapshot(
        center=(100, 320),
        bbox=(30, 260, 230, 360),  # w=200, h=100, ar=2.0
        confidence=0.88,
        aspect_ratio=2.0,
        timestamp=t_fall,
        frame_index=2,
        pose=pose_fallen,
        torso_angle=80.0,
    )
    state.history.append(snap_fallen)
    cand_res = rule.evaluate(state, 2, t_fall)
    assert rule.get_track_fall_state(4) == FallState.FALL_CANDIDATE

    # 3. মাটিতে অনুভূমিকভাবে ২.৫ সেকেন্ড ধরে পড়ে থাকা
    confirmed_res = None
    for i in range(1, 30):  # 2.9 seconds elapsed
        t = t_fall + i * 0.1
        snap = TrackSnapshot(
            center=(100, 320),
            bbox=(30, 260, 230, 360),
            confidence=0.88,
            aspect_ratio=2.0,
            timestamp=t,
            frame_index=2 + i,
            pose=pose_fallen,
            torso_angle=80.0,
        )
        state.history.append(snap)
        res = rule.evaluate(state, 2 + i, t)
        if res and res.event_type == "fall_detected":
            confirmed_res = res

    # পরীক্ষা: CONFIRMED_FALL ট্রিগার হয়েছে
    assert rule.get_track_fall_state(4) == FallState.CONFIRMED_FALL
    assert confirmed_res is not None
    assert confirmed_res.event_type == "fall_detected"
    assert confirmed_res.severity == "critical"
    assert confirmed_res.confidence >= 0.80
    assert confirmed_res.metadata["torso_angle"] == 80.0


def test_medical_emergency_after_prolonged_inactivity():
    """পড়ে যাওয়ার পর ৩০ সেকেন্ডের বেশি নিশ্চল থাকলে MEDICAL_EMERGENCY হয়।"""
    rule = FallRule(confirmation_seconds=2.5, emergency_seconds=30.0)
    state = TrackState(track_id=5, buffer_size=30)
    state.max_height_seen = 300
    now = 1000.0

    pose_fallen = create_mock_pose(85.0)

    # 1. Candidate ট্রিগার
    snap1 = TrackSnapshot(
        center=(100, 320), bbox=(30, 260, 230, 360), confidence=0.9,
        aspect_ratio=2.0, timestamp=now, frame_index=1,
        pose=pose_fallen, torso_angle=85.0,
    )
    state.history.append(snap1)
    rule.evaluate(state, 1, now)

    # 2. ৩ সেকেন্ড পর CONFIRMED_FALL
    t_conf = now + 3.0
    snap2 = TrackSnapshot(
        center=(100, 320), bbox=(30, 260, 230, 360), confidence=0.9,
        aspect_ratio=2.0, timestamp=t_conf, frame_index=30,
        pose=pose_fallen, torso_angle=85.0,
    )
    state.history.append(snap2)
    rule.evaluate(state, 30, t_conf)
    assert rule.get_track_fall_state(5) == FallState.CONFIRMED_FALL

    # 3. কনফার্মেশনের পর ৩১ সেকেন্ড মাটিতে পড়ে থাকা (t = t_conf + 31.0)
    t_emerg = t_conf + 31.0
    snap3 = TrackSnapshot(
        center=(100, 320), bbox=(30, 260, 230, 360), confidence=0.9,
        aspect_ratio=2.0, timestamp=t_emerg, frame_index=340,
        pose=pose_fallen, torso_angle=85.0,
    )
    state.history.append(snap3)
    emerg_res = rule.evaluate(state, 340, t_emerg)

    assert rule.get_track_fall_state(5) == FallState.MEDICAL_EMERGENCY
    assert emerg_res is not None
    assert emerg_res.event_type == "medical_emergency"
    assert emerg_res.severity == "critical"
