"""Dekhbal.ai — CrowdRule Unit & Occupancy Analytics Tests (Phase 16)"""

from campusshield.events.engine import EventEngine
from campusshield.events.incident import IncidentStatus
from campusshield.events.rules.crowd_rule import CrowdRule, CrowdZone
from campusshield.tracking.state import TrackSnapshot, TrackState


def _make_track(tid: int, cx: int, cy: int, t: float, frame_idx: int) -> TrackState:
    state = TrackState(track_id=tid, buffer_size=30)
    snap = TrackSnapshot(
        center=(cx, cy),
        bbox=(cx - 20, cy - 50, cx + 20, cy + 50),
        confidence=0.9,
        aspect_ratio=0.4,
        timestamp=t,
        frame_index=frame_idx,
    )
    state.history.append(snap)
    return state


def test_crowd_occupancy_and_temporal_confirmation():
    """ধারণক্ষমতা অতিক্রম করলে confirmation_seconds পর crowd_overload ট্রিগার হবে।"""
    rule = CrowdRule(
        max_capacity=3,
        confirmation_seconds=2.0,
        cluster_distance_px=90.0,
        min_cluster_size=3,
    )
    engine = EventEngine(rules=[rule], cooldown_seconds=2.0)

    # Frame 1 (t=100.0): ২ জন (সীমার নিচে) -> কোনো ইনসিডেন্ট নেই
    tracks_2 = {
        1: _make_track(1, 100, 200, 100.0, 1),
        2: _make_track(2, 300, 200, 100.0, 1),
    }
    raw1, inc1 = engine.process_frame(tracks_2, frame_index=1, timestamp=100.0)
    assert len(raw1) == 0
    assert len(inc1) == 0
    assert rule.get_occupancy_snapshot()["current_count"] == 2
    assert rule.get_occupancy_snapshot()["density_level"] == "MODERATE"

    # Frame 2 (t=101.0): ৪ জন ঘন জটলায় -> ১ম ওভারলোড ফ্রেম, কিন্তু confirm হয়নি (t_elapsed=0s < 2.0s)
    tracks_4 = {
        1: _make_track(1, 200, 200, 101.0, 2),
        2: _make_track(2, 230, 210, 101.0, 2),
        3: _make_track(3, 250, 195, 101.0, 2),
        4: _make_track(4, 215, 220, 101.0, 2),
    }
    raw2, inc2 = engine.process_frame(tracks_4, frame_index=2, timestamp=101.0)
    assert len(raw2) == 0
    assert len(inc2) == 0
    assert rule.get_occupancy_snapshot()["peak_count"] == 4
    assert rule.get_occupancy_snapshot()["cluster_count"] == 1

    # Frame 3 (t=103.5): একটানা ২.৫ সেকেন্ড ধরে ৪ জন -> CROWD OVERLOAD ইনসিডেন্ট তৈরি!
    for tid, st in tracks_4.items():
        st.history[-1].timestamp = 103.5
    raw3, inc3 = engine.process_frame(tracks_4, frame_index=3, timestamp=103.5)
    assert len(raw3) == 1
    assert raw3[0].event_type == "crowd_overload"
    assert raw3[0].severity == "critical"
    assert len(inc3) == 1
    assert inc3[0].event_type == "crowd_overload"
    assert inc3[0].metadata["current_count"] == 4

    # Frame 4 (t=104.5): ভিড় অব্যাহত -> ডুপ্লিকেট ইনসিডেন্ট হবে না
    for tid, st in tracks_4.items():
        st.history[-1].timestamp = 104.5
    raw4, inc4 = engine.process_frame(tracks_4, frame_index=4, timestamp=104.5)
    assert len(raw4) == 1
    assert len(inc4) == 0
    assert len(engine.active_incidents) == 1

    # Frame 5 & 6 (t=105.0 -> 108.0): ভিড় কমে ১ জনে নামলে কুলডাউন শেষে অটো-রেজোলভ
    tracks_1 = {1: _make_track(1, 100, 200, 105.0, 5)}
    engine.process_frame(tracks_1, frame_index=5, timestamp=105.0)
    tracks_1[1].history[-1].timestamp = 108.0
    engine.process_frame(tracks_1, frame_index=6, timestamp=108.0)
    assert len(engine.active_incidents) == 0
    assert engine.all_incidents[0].status == IncidentStatus.RESOLVED


def test_crowd_zone_isolation():
    """নির্দিষ্ট CrowdZone-এর ভেতরের মানুষকে আলাদা করে গণনা ও মূল্যায়ন করবে।"""
    cz = CrowdZone(
        zone_id="gate_q",
        name="Gate Queue",
        polygon=[(100, 100), (300, 100), (300, 300), (100, 300)],
        max_capacity=2,
    )
    rule = CrowdRule(max_capacity=10, confirmation_seconds=0.0, crowd_zones=[cz])

    # ১ জন জোনের ভেতরে (foot y2=250), ২ জন জোনের বাইরে (foot y2=450)
    tracks = {
        1: _make_track(1, 200, 200, 200.0, 1),   # foot (200, 250) -> INSIDE
        2: _make_track(2, 200, 400, 200.0, 1),   # foot (200, 450) -> OUTSIDE
        3: _make_track(3, 500, 400, 200.0, 1),   # foot (500, 450) -> OUTSIDE
    }
    res1 = rule.evaluate_scene(tracks, frame_index=1, timestamp=200.0)
    assert len(res1) == 0  # জোনের ভেতর ১/২ জন

    # ২য় ব্যক্তি জোনের ভেতরে প্রবেশ করলো -> ২/২ (capacity reached)
    tracks[2] = _make_track(2, 220, 210, 201.0, 2)  # foot (220, 260) -> INSIDE
    res2 = rule.evaluate_scene(tracks, frame_index=2, timestamp=201.0)
    assert len(res2) == 1
    assert res2[0].metadata["zone_id"] == "gate_q"
    assert res2[0].metadata["current_count"] == 2
