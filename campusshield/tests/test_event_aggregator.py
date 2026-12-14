"""Dekhbal.ai — Event Aggregator & Deduplication Tests

Plan Part 14 Test Criteria:
  "একই ইভেন্ট পরপর ফ্রেমে আসলে duplicate alert হচ্ছে কি না — debounce ও cooldown কাজ করছে কি না"
"""

import time
from campusshield.events.aggregator import EventAggregator
from campusshield.events.incident import IncidentStatus
from campusshield.events.schema import RuleResult


def test_deduplication_and_no_alert_spamming():
    """একই ঘটনা পরপর ৩০ ফ্রেমে ঘটলে ৩০টি আলাদা অ্যালার্ট নয়, বরং ১টি মাত্র Incident হবে।"""
    aggregator = EventAggregator(cooldown_seconds=3.0)
    now = 1000.0

    new_incidents_list = []

    # পরপর ৩০ ফ্রেম জুড়ে একই ফল ডিটেকশন ইভেন্ট পাঠানো
    for frame_idx in range(1, 31):
        t = now + frame_idx * 0.1
        res = RuleResult(
            rule_name="FallRule",
            event_type="fall_detected",
            severity="critical",
            confidence=0.95,
            timestamp=t,
            frame_index=frame_idx,
            track_id=1,
            bbox=(100, 200, 300, 250),
            metadata={"torso_angle": 82.0},
        )
        created = aggregator.process_results([res], frame_index=frame_idx, timestamp=t)
        if created:
            new_incidents_list.extend(created)

    # ১. ভ্যালিডেশন: ৩০ ফ্রেমে মাত্র ১টি নতুন Incident তৈরি হয়েছে!
    assert len(new_incidents_list) == 1
    assert aggregator.total_count == 1

    incident = aggregator.all_incidents[0]
    # ২. চলমান ইনসিডেন্টে ৩০টি ফ্রেম কাউন্ট হয়েছে
    assert incident.alert_count == 30
    assert incident.status == IncidentStatus.IN_PROGRESS
    assert incident.track_id == 1
    assert incident.event_type == "fall_detected"
    assert incident.severity == "critical"


def test_cooldown_and_auto_resolution():
    """ঘটনা বন্ধ হওয়ার পর নির্দিষ্ট কুলডাউন সেকেন্ড শেষে Incident স্বয়ংক্রিয়ভাবে RESOLVED হয় কি না।"""
    aggregator = EventAggregator(cooldown_seconds=3.0)
    now = 1000.0

    # Frame 1: অনুপ্রবেশ শুরু
    res = RuleResult(
        rule_name="ZoneRule",
        event_type="restricted_entry",
        severity="high",
        confidence=0.95,
        timestamp=now,
        frame_index=1,
        track_id=2,
        metadata={"zone_id": "zone_vault"},
    )
    aggregator.process_results([res], frame_index=1, timestamp=now)
    assert len(aggregator.active_incidents) == 1
    assert aggregator.active_incidents[0].status == IncidentStatus.OPEN

    # ২ সেকেন্ড পার হলো (কুলডাউন ৩ সেকেন্ডের কম) -> এখনো সক্রিয় থাকবে
    t_during = now + 2.0
    aggregator.process_results([], frame_index=20, timestamp=t_during)
    assert len(aggregator.active_incidents) == 1
    assert aggregator.active_incidents[0].status == IncidentStatus.OPEN

    # ৪ সেকেন্ড পার হলো (কুলডাউন ৩ সেকেন্ডের বেশি সময় ধরে কোনো অ্যালার্ট নেই) -> RESOLVED
    t_after = now + 4.0
    aggregator.process_results([], frame_index=40, timestamp=t_after)
    assert len(aggregator.active_incidents) == 0
    assert aggregator.all_incidents[0].status == IncidentStatus.RESOLVED


def test_retrigger_after_cooldown_creates_new_incident():
    """পূর্বে সমাধান হওয়া ঘটনা নতুন করে ঘটলে আলাদা নতুন Incident তৈরি হবে।"""
    aggregator = EventAggregator(cooldown_seconds=2.0)
    now = 1000.0

    res = RuleResult(
        rule_name="ZoneRule",
        event_type="restricted_entry",
        severity="high",
        confidence=0.95,
        timestamp=now,
        frame_index=1,
        track_id=3,
        metadata={"zone_id": "zone_roof"},
    )
    # ১ম ঘটনা
    aggregator.process_results([res], 1, now)
    assert aggregator.total_count == 1

    # ৩ সেকেন্ড পর রেজোলিউশন
    aggregator.process_results([], 30, now + 3.0)
    assert len(aggregator.active_incidents) == 0

    # ৫ সেকেন্ড পর আবার একই ব্যক্তি জোনে ঢুকলো -> নতুন ২য় ইনসিডেন্ট
    res2 = RuleResult(
        rule_name="ZoneRule",
        event_type="restricted_entry",
        severity="high",
        confidence=0.95,
        timestamp=now + 5.0,
        frame_index=50,
        track_id=3,
        metadata={"zone_id": "zone_roof"},
    )
    created = aggregator.process_results([res2], 50, now + 5.0)
    assert len(created) == 1
    assert aggregator.total_count == 2
    assert aggregator.all_incidents[0].incident_id != aggregator.all_incidents[1].incident_id
