"""Dekhbal.ai — Pipeline Evaluator

Plan Part 4, 14 & 15:
- Runs evaluation suite on video or track test cases
- Computes TP, FP, FN, TN, Precision, Recall, F1, False Alarm Rate, Latency
- Generates structured evaluation report
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from loguru import logger

from campusshield.evaluation.benchmark import BenchmarkCase, BenchmarkSuite
from campusshield.evaluation.metrics import ConfusionMetrics
from campusshield.events.engine import EventEngine
from campusshield.events.rules.fall_rule import FallRule, FallState
from campusshield.events.rules.zone_rule import ZoneRule
from campusshield.events.schema import RuleResult


@dataclass
class CaseEvaluationResult:
    case_id: str
    name: str
    category: str
    expected_event: str | None
    detected_events: list[str]
    classification: str               # "TP", "FP", "FN", "TN"
    is_correct: bool
    latency_sec: float | None
    duration_sec: float
    details: dict[str, Any] = field(default_factory=dict)


@dataclass
class EvaluationReport:
    metrics: ConfusionMetrics
    case_results: list[CaseEvaluationResult]
    config_summary: dict[str, Any]
    timestamp: float = field(default_factory=time.time)

    def format_markdown_table(self) -> str:
        """সুন্দর মার্কডাউন টেবিল ফরম্যাটে ফলাফল উপস্থাপন করো"""
        lines = [
            "### 📊 Dekhbal.ai — ভ্যালিডেশন ও অ্যাকুরেসি মেট্রিক্স রিপোর্ট",
            "",
            "| টেস্ট কেস আইডি | সিনারিও ও ধরন | প্রত্যাশিত ইভেন্ট | শনাক্তকৃত ইভেন্ট | ফলাফল | স্ট্যাটাস |",
            "|---|---|:---:|:---:|:---:|:---:|",
        ]
        for r in self.case_results:
            exp = r.expected_event or "None (Safe/ADL)"
            det = ", ".join(r.detected_events) if r.detected_events else "None"
            status = "✅ PASS" if r.is_correct else "❌ FAIL"
            lines.append(f"| `{r.case_id}` | {r.name} | `{exp}` | `{det}` | **{r.classification}** | {status} |")

        m = self.metrics
        lines.extend([
            "",
            "#### 🎯 সামগ্রিক মেট্রিক্স সারাংশ:",
            f"- **Precision (প্রিসিশন):** `{m.precision:.1%}` *(ফলস পজিটিভ প্রতিরোধের মান)*",
            f"- **Recall (রিকল):** `{m.recall:.1%}` *(আসল ঘটনা শনাক্তকরণের সক্ষমতা)*",
            f"- **F1 Score:** `{m.f1_score:.3f}`",
            f"- **F0.5 Score:** `{m.f_beta_05:.3f}` *(অ্যালার্ট ফ্যাটিগ প্রতিরোধের ওয়েটেড স্কোর)*",
            f"- **Accuracy (সামগ্রিক নির্ভুলতা):** `{m.accuracy:.1%}`",
            f"- **False Alarm Rate:** `{m.false_alarm_rate_per_hour:.2f}` অ্যালার্ট/ঘণ্টা",
            f"- **গড় শনাক্তকরণ সময় (Latency):** `{m.avg_latency:.2f}s`",
        ])
        return "\n".join(lines)


class PipelineEvaluator:
    """কম্পিউটার ভিশন ও ইভেন্ট রুল পাইপলাইন ইভালুয়েটর।"""

    def __init__(
        self,
        fall_rule: FallRule | None = None,
        zone_rule: ZoneRule | None = None,
    ):
        self.fall_rule = fall_rule or FallRule()
        self.zone_rule = zone_rule or ZoneRule()

    def evaluate_case(self, case: BenchmarkCase) -> CaseEvaluationResult:
        """একটি নির্দিষ্ট টেস্ট কেস চালিয়ে ফলাফল যাচাই করো"""
        detected_event_types: list[str] = []
        detected_results: list[RuleResult] = []
        first_trigger_time: float | None = None

        # কেস অনুযায়ী জোন রুল সাময়িক আপডেট
        active_zone_rule = self.zone_rule
        if case.zones:
            active_zone_rule = ZoneRule(zones=case.zones, debounce_frames=2)

        # রুল স্টেট পরিষ্কার করো
        self.fall_rule._contexts.clear()

        # ট্র্যাক জেনারেটর থাকলে ফ্রেম বাই ফ্রেম এক্সিকিউট করো
        if case.track_generator:
            state, timestamps = case.track_generator()
            sim_start_time = timestamps[0] if timestamps else 0.0

            # ফ্রেম বাই ফ্রেম সিমুলেশন
            for idx, snap in enumerate(state.history):
                t = snap.timestamp
                # Fall rule
                fall_res = self.fall_rule.evaluate(state, frame_index=idx + 1, timestamp=t)
                if fall_res and fall_res.event_type in ("fall_detected", "medical_emergency"):
                    detected_event_types.append(fall_res.event_type)
                    detected_results.append(fall_res)
                    if first_trigger_time is None:
                        first_trigger_time = t - sim_start_time

                # Zone rule
                zone_res = active_zone_rule.evaluate(state, frame_index=idx + 1, timestamp=t)
                if zone_res and zone_res.event_type in ("restricted_entry", "zone_intrusion"):
                    detected_event_types.append(zone_res.event_type)
                    detected_results.append(zone_res)
                    if first_trigger_time is None:
                        first_trigger_time = t - sim_start_time

        # ইউনিক ডিটেক্টেড ইভেন্ট টাইপ
        unique_detected = sorted(list(set(detected_event_types)))

        # ক্লাসিফিকেশন লজিক (TP, FP, FN, TN)
        exp = case.expected_event_type
        if exp is not None:
            # Positive Ground Truth (ঘটনা ঘটার কথা)
            if exp in unique_detected:
                classification = "TP"
                is_correct = True
            else:
                classification = "FN"
                is_correct = False
        else:
            # Negative Control / ADL (কোনো অ্যালার্ট না হওয়ার কথা)
            if not unique_detected:
                classification = "TN"
                is_correct = True
            else:
                classification = "FP"
                is_correct = False

        return CaseEvaluationResult(
            case_id=case.case_id,
            name=case.name,
            category=case.category,
            expected_event=exp,
            detected_events=unique_detected,
            classification=classification,
            is_correct=is_correct,
            latency_sec=first_trigger_time,
            duration_sec=case.duration_sec,
            details={
                "all_triggers_count": len(detected_event_types),
                "fall_state": self.fall_rule.get_track_fall_state(case.expected_track_id).value,
            },
        )

    def evaluate_suite(self, suite_cases: list[BenchmarkCase] | None = None) -> EvaluationReport:
        """সম্পূর্ণ টেস্ট স্যুট রান করে এবং সারাংশ রিপোর্ট প্রদান করে"""
        cases = suite_cases or BenchmarkSuite.get_standard_cases()
        results: list[CaseEvaluationResult] = []

        tp = fp = fn = tn = 0
        latencies: list[float] = []
        total_duration = 0.0

        for case in cases:
            res = self.evaluate_case(case)
            results.append(res)
            total_duration += res.duration_sec

            if res.classification == "TP":
                tp += 1
                if res.latency_sec is not None:
                    latencies.append(res.latency_sec)
            elif res.classification == "FP":
                fp += 1
            elif res.classification == "FN":
                fn += 1
            elif res.classification == "TN":
                tn += 1

        metrics = ConfusionMetrics(
            tp=tp,
            fp=fp,
            fn=fn,
            tn=tn,
            latencies=latencies,
            total_duration_sec=total_duration,
        )

        config_summary = {
            "torso_angle_threshold": self.fall_rule.angle_thresh,
            "aspect_ratio_threshold": self.fall_rule.ar_thresh,
            "velocity_threshold": self.fall_rule.vel_thresh,
            "confirmation_seconds": self.fall_rule.conf_sec,
            "drop_thresh": self.fall_rule.drop_thresh,
        }

        return EvaluationReport(
            metrics=metrics,
            case_results=results,
            config_summary=config_summary,
        )
