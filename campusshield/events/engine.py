"""Dekhbal.ai — Event Engine (Rule Coordinator & Pipeline Integration)

Plan Part 7: Event Engine Architecture
  Raw Detections -> Track State Manager -> Event Engine (Rules) -> Event Aggregator -> Incidents
"""

from __future__ import annotations

import time
from typing import Any
from loguru import logger

from campusshield.events.aggregator import EventAggregator
from campusshield.events.incident import Incident
from campusshield.events.schema import BaseRule, RuleResult
from campusshield.tracking.state import TrackState


class EventEngine:
    """সকল সেফটি ও অপারেশনাল রুল এবং এগ্রিগেটর সমন্বয়কারী মূল ইঞ্জিন।

    Plan Part 7:
      - যেকোনো সংখ্যক রুল (FallRule, ZoneRule, CrowdRule ইত্যাদি) রেজিস্টার করা যায়
      - প্রতি ফ্রেমে সব ট্র্যাকের উপর রুলগুলো মূল্যায়ন করে
      - এগ্রিগেটরের মাধ্যমে ডুপ্লিকেট ফিল্টার করে সুনির্দিষ্ট Incident রিটার্ন করে
    """

    def __init__(
        self,
        rules: list[BaseRule] | None = None,
        cooldown_seconds: float = 5.0,
    ):
        self._rules: dict[str, BaseRule] = {}
        if rules:
            for r in rules:
                self.register_rule(r)

        self.aggregator = EventAggregator(cooldown_seconds=cooldown_seconds)

    def register_rule(self, rule: BaseRule) -> None:
        """ইঞ্জিনে নতুন রুল যুক্ত করো"""
        self._rules[rule.name] = rule
        logger.info(f"EventEngine-এ রুল রেজিস্টার হয়েছে: '{rule.name}'")

    def unregister_rule(self, rule_name: str) -> None:
        """রুল অপসারণ করো"""
        if rule_name in self._rules:
            del self._rules[rule_name]

    def get_rule(self, rule_name: str) -> BaseRule | None:
        return self._rules.get(rule_name)

    def process_frame(
        self,
        track_states: dict[int, TrackState],
        frame_index: int,
        timestamp: float | None = None,
    ) -> tuple[list[RuleResult], list[Incident]]:
        """এক ফ্রেমের সব ট্র্যাকের উপর রুলগুলো চালাও এবং ইন্সিডেন্ট প্রসেস করো।

        Args:
            track_states: {track_id: TrackState} ডিকশনারি
            frame_index: ফ্রেম নম্বর
            timestamp: ফ্রেমের সময় (None হলে time.time())

        Returns:
            (raw_results, new_incidents) টিউপল
        """
        now = timestamp if timestamp is not None else time.time()
        raw_results: list[RuleResult] = []

        # ১. সব রুল মূল্যায়ন করো (প্রতি ট্র্যাক + সিন-লেভেল)
        for rule_name, rule in self._rules.items():
            for tid, state in track_states.items():
                try:
                    res = rule.evaluate(state, frame_index, now)
                    if res is not None:
                        raw_results.append(res)
                except Exception as e:
                    logger.error(f"রুল '{rule_name}' মূল্যায়নে ত্রুটি: {e}")

            try:
                scene_results = rule.evaluate_scene(track_states, frame_index, now)
                if scene_results:
                    raw_results.extend(scene_results)
            except Exception as e:
                logger.error(f"সিন-লেভেল রুল '{rule_name}' মূল্যায়নে ত্রুটি: {e}")

        # ২. এগ্রিগেটরের মাধ্যমে ডুপ্লিকেট ফিল্টার করে ইন্সিডেন্ট তৈরি/আপডেট
        new_incidents = self.aggregator.process_results(
            rule_results=raw_results,
            frame_index=frame_index,
            timestamp=now,
        )

        return raw_results, new_incidents

    @property
    def active_incidents(self) -> list[Incident]:
        return self.aggregator.active_incidents

    @property
    def all_incidents(self) -> list[Incident]:
        return self.aggregator.all_incidents

    def reset(self) -> None:
        """ইঞ্জিন ও সব রুলের স্টেট রিসেট করো"""
        for rule in self._rules.values():
            rule.reset()
        self.aggregator.reset()
        logger.info("EventEngine রিসেট করা হয়েছে")
