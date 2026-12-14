"""Dekhbal.ai — Event Aggregator (Debounce, Cooldown & Incident Lifecycle)

Plan Part 7:
  - কাঁচা RuleResult গুলোকে একত্রিত করে সুনির্দিষ্ট Incident এ রূপান্তর করা
  - পরপর ফ্রেমে আসা ডুপ্লিকেট অ্যালার্ট স্প্যামিং রোধ (Deduplication & Cooldown)
  - ইন্সিডেন্টের জীবনচক্র পরিচালনা (OPEN -> IN_PROGRESS -> RESOLVED)
"""

from __future__ import annotations

import time
from typing import Any
from loguru import logger

from campusshield.events.incident import Incident, IncidentStatus
from campusshield.events.schema import RuleResult


class EventAggregator:
    """Event Aggregator ও Incident Creator (Plan Part 7 ও Part 14)

    মূল কাজ:
      ১. ডুপ্লিকেট অ্যালার্ট প্রতিরোধ: একই ব্যক্তি/জোনে পরপর ১০০ ফ্রেম অ্যালার্ট আসলে
         ১০০ বার নোটিফিকেশন পাঠাবে না, বরং একটি Incident তৈরি করে ট্র্যাক করবে।
      ২. কুলডাউন (Cooldown): ঘটনা শেষ হওয়ার পর নির্দিষ্ট সেকেন্ড পর্যন্ত মনিটর করবে।
      ৩. সেভিয়ারিটি এসকেলেশন: লো/মিডিয়াম থেকে ক্রিটিক্যালে রূপান্তর হলে তাৎক্ষণিক আপডেট।
      ৪. অটো-রেজোলিউশন: ঘটনা বন্ধ হলে (যেমন: ব্যক্তি জোন ত্যাগ করলে বা উঠে দাঁড়ালে)
         ইনসিডেন্টকে RESOLVED ঘোষণা করবে।
    """

    def __init__(
        self,
        cooldown_seconds: float = 5.0,
        snapshot_dir: str | None = None,
    ):
        self.cooldown_seconds = cooldown_seconds
        self.snapshot_dir = snapshot_dir

        # একটিভ ইনসিডেন্ট ট্র্যাকিং: deduplication_key -> Incident
        self._active_incidents: dict[str, Incident] = {}
        # সমাপ্ত ও ঐতিহাসিক সব ইনসিডেন্টের তালিকা
        self._all_incidents: list[Incident] = []

    def _get_dedup_key(self, result: RuleResult) -> str:
        """ডুপ্লিকেট শনাক্তকরণের জন্য ইউনিক কি তৈরি করো।"""
        zone_id = result.metadata.get("zone_id", "")
        # যেমন: "FallRule_fall_detected_track_1" বা "ZoneRule_restricted_entry_track_3_zone_a"
        tid_str = f"track_{result.track_id}" if result.track_id is not None else "no_track"
        return f"{result.rule_name}_{result.event_type}_{tid_str}_{zone_id}"

    def process_results(
        self,
        rule_results: list[RuleResult],
        frame_index: int,
        timestamp: float,
    ) -> list[Incident]:
        """ফ্রেমের সব RuleResult প্রসেস করে নতুন বা আপডেটেড Incident রিটার্ন করো।

        Args:
            rule_results: এই ফ্রেমে রুল ইঞ্জিন থেকে উৎপন্ন ফলাফলের তালিকা
            frame_index: বর্তমান ফ্রেম নম্বর
            timestamp: ফ্রেমের সময় (time.time())

        Returns:
            এই ফ্রেমে নতুন তৈরি হওয়া ইনসিডেন্টের তালিকা (নোটিফিকেশন বা অ্যালার্ট পাঠানোর জন্য)
        """
        newly_created_incidents: list[Incident] = []
        active_keys_this_frame = set()

        for res in rule_results:
            key = self._get_dedup_key(res)
            active_keys_this_frame.add(key)

            # ১. পূর্বে কি এই ঘটনার সক্রিয় ইনসিডেন্ট আছে?
            if key in self._active_incidents:
                incident = self._active_incidents[key]
                # চলমান ইনসিডেন্ট আপডেট করো (স্প্যামিং বন্ধ)
                incident.last_seen_time = timestamp
                incident.last_frame = frame_index
                incident.alert_count += 1
                incident.status = IncidentStatus.IN_PROGRESS
                incident.bbox = res.bbox or incident.bbox

                # যদি সেভিয়ারিটি বৃদ্ধি পায় (Escalation)
                if res.severity == "critical" and incident.severity != "critical":
                    incident.severity = "critical"
                    incident.metadata.update(res.metadata)
                    logger.critical(
                        f"⚡ Incident #{incident.incident_id} ESCALATED to CRITICAL! "
                        f"({incident.event_type})"
                    )
            else:
                # ২. সম্পূর্ণ নতুন ঘটনা -> নতুন Incident তৈরি করো
                new_incident = Incident(
                    event_type=res.event_type,
                    rule_name=res.rule_name,
                    severity=res.severity,
                    status=IncidentStatus.OPEN,
                    track_id=res.track_id,
                    start_time=timestamp,
                    last_seen_time=timestamp,
                    start_frame=frame_index,
                    last_frame=frame_index,
                    confidence=res.confidence,
                    bbox=res.bbox,
                    metadata=dict(res.metadata),
                )
                self._active_incidents[key] = new_incident
                self._all_incidents.append(new_incident)
                newly_created_incidents.append(new_incident)

                logger.warning(
                    f"📢 NEW INCIDENT #{new_incident.incident_id} CREATED | "
                    f"Type: {new_incident.event_type} | Severity: {new_incident.severity} | "
                    f"Track: {new_incident.track_id}"
                )

        # ৩. অটো-রেজোলিউশন ও কুলডাউন পরীক্ষা
        self._check_cooldown_and_resolve(timestamp, active_keys_this_frame)

        return newly_created_incidents

    def _check_cooldown_and_resolve(
        self,
        timestamp: float,
        active_keys_this_frame: set[str],
    ) -> None:
        """যেসব ঘটনা শেষ হয়েছে সেগুলোকে কুলডাউন শেষে RESOLVED ঘোষণা করো।"""
        resolved_keys = []

        for key, incident in self._active_incidents.items():
            if key not in active_keys_this_frame:
                time_since_last_seen = timestamp - incident.last_seen_time

                # যদি কুলডাউন সময় পার হয়ে যায়
                if time_since_last_seen >= self.cooldown_seconds:
                    incident.status = IncidentStatus.RESOLVED
                    resolved_keys.append(key)
                    logger.info(
                        f"✅ Incident #{incident.incident_id} RESOLVED | "
                        f"Duration: {incident.duration_seconds}s | Frames: {incident.alert_count}"
                    )

        for key in resolved_keys:
            del self._active_incidents[key]

    @property
    def active_incidents(self) -> list[Incident]:
        """বর্তমান সক্রিয় (OPEN বা IN_PROGRESS) ইনসিডেন্ট"""
        return list(self._active_incidents.values())

    @property
    def all_incidents(self) -> list[Incident]:
        """সব ইনসিডেন্ট (হিস্টোরি)"""
        return self._all_incidents

    @property
    def total_count(self) -> int:
        return len(self._all_incidents)

    def reset(self) -> None:
        """সব ইনসিডেন্ট পরিষ্কার করো"""
        self._active_incidents.clear()
        self._all_incidents.clear()
        logger.info("EventAggregator রিসেট করা হয়েছে")
