"""Dekhbal.ai — ZoneRule Unit & Polygon Intrusion Tests

Plan Part 14 Test Criteria:
  "restricted polygon zone এ মানুষ ঢুকলে alert হয় কি না"
"""

import time
from campusshield.events.rules.zone_rule import Zone, ZoneRule
from campusshield.tracking.state import TrackSnapshot, TrackState


def test_zone_point_in_polygon():
    """Point-in-Polygon গণিত পরীক্ষা"""
    # 100x100 বর্গাকার জোন: (100, 100) থেকে (200, 200)
    zone = Zone(
        zone_id="test_zone_1",
        name="Server Room",
        polygon=[(100, 100), (200, 100), (200, 200), (100, 200)],
        severity="high",
    )

    # ভেতরে থাকা পয়েন্ট
    assert zone.contains_point((150, 150)) is True
    # ঠিক সীমারেখায় থাকা পয়েন্ট
    assert zone.contains_point((100, 150)) is True
    # বাইরে থাকা পয়েন্ট
    assert zone.contains_point((50, 50)) is False
    assert zone.contains_point((250, 150)) is False


def test_foot_point_ground_contact_logic():
    """Foot-point গণনা এবং হেড-ওভারল্যাপ ফলস অ্যালার্ম সাপ্রেশন টেস্ট"""
    # জোন: y=300 থেকে y=500
    zone = Zone(
        zone_id="danger_zone",
        name="Electrical Panel",
        polygon=[(200, 300), (400, 300), (400, 500), (200, 500)],
    )
    rule = ZoneRule(zones=[zone], debounce_frames=1)

    # কেস ১: ব্যক্তি জোনের সামনে দাঁড়িয়ে আছেন (y1=150, y2=280)
    # মাথা/হাত হয়তো y=200 তে কিন্তু পা y2=280 (জোনের বাইরে!)
    bbox_outside = (250, 150, 350, 280)
    foot_outside = rule.get_foot_point(bbox_outside)
    assert foot_outside == (300, 280)
    assert zone.contains_point(foot_outside) is False

    # কেস ২: ব্যক্তি পা ফেলে জোনের ভেতরে ঢুকেছেন (y1=250, y2=350)
    # পা y2=350 (জোনের ভেতরে!)
    bbox_inside = (250, 250, 350, 350)
    foot_inside = rule.get_foot_point(bbox_inside)
    assert foot_inside == (300, 350)
    assert zone.contains_point(foot_inside) is True


def test_zone_entry_alert_with_debouncing():
    """জোনে প্রবেশের পর ফ্রেম ডিবউন্স ও নিশ্চিত অ্যালার্ট টেস্ট"""
    zone = Zone(
        zone_id="vault",
        name="Cash Vault Area",
        polygon=[(100, 100), (300, 100), (300, 300), (100, 300)],
        severity="critical",
    )
    # debounce_frames=2 (টানা ২ ফ্রেম ভেতরে থাকলে নিশ্চিত হবে)
    rule = ZoneRule(zones=[zone], debounce_frames=2)
    state = TrackState(track_id=1, buffer_size=30)
    now = 1000.0

    # Frame 1: বাইরে (foot=(50, 50)) -> কোনো অ্যালার্ট নেই
    snap1 = TrackSnapshot(
        center=(50, 40), bbox=(40, 20, 60, 50),
        confidence=0.9, aspect_ratio=0.5, timestamp=now, frame_index=1,
    )
    state.history.append(snap1)
    res1 = rule.evaluate(state, 1, now)
    assert res1 is None

    # Frame 2: জোনে প্রবেশ (foot=(150, 200)) -> ১ম ফ্রেম, ডিবউন্স পার হয়নি
    t2 = now + 0.1
    snap2 = TrackSnapshot(
        center=(150, 180), bbox=(140, 150, 160, 200),
        confidence=0.9, aspect_ratio=0.5, timestamp=t2, frame_index=2,
    )
    state.history.append(snap2)
    res2 = rule.evaluate(state, 2, t2)
    assert res2 is None  # count=1, needs 2

    # Frame 3: জোনের ভেতরেই আছে -> ২য় ফ্রেম -> অ্যালার্ট ট্রিগার!
    t3 = now + 0.2
    snap3 = TrackSnapshot(
        center=(150, 180), bbox=(140, 150, 160, 200),
        confidence=0.9, aspect_ratio=0.5, timestamp=t3, frame_index=3,
    )
    state.history.append(snap3)
    res3 = rule.evaluate(state, 3, t3)

    assert res3 is not None
    assert res3.event_type == "restricted_entry"
    assert res3.severity == "critical"
    assert res3.metadata["zone_name"] == "Cash Vault Area"
    assert res3.metadata["consecutive_frames"] == 2

    # Frame 4: জোন থেকে বের হয়ে গেল (foot=(50, 50)) -> অ্যালার্ট ক্লিয়ার
    t4 = now + 0.3
    state.history.append(snap1)
    res4 = rule.evaluate(state, 4, t4)
    assert res4 is None
    # কাউন্টার রিসেট হয়েছে
    assert (1, "vault") not in rule._consecutive_inside
