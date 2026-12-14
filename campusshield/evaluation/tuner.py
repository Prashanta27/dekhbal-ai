"""Dekhbal.ai — Threshold Auto-Tuner & Sensitivity Analysis

Plan Part 4, 14 & 15:
- Automated grid search across fall detection thresholds
- Optimizes for False Positive Suppression (Alert Fatigue Mitigation)
- Evaluates Pareto-optimal balance between Precision and Recall
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from typing import Any

from loguru import logger

from campusshield.config.settings import settings
from campusshield.evaluation.benchmark import BenchmarkCase, BenchmarkSuite
from campusshield.evaluation.evaluator import PipelineEvaluator
from campusshield.evaluation.metrics import ConfusionMetrics
from campusshield.events.rules.fall_rule import FallRule


@dataclass
class TuningTrial:
    params: dict[str, Any]
    metrics: ConfusionMetrics
    score: float


@dataclass
class TuningResult:
    best_params: dict[str, Any]
    best_metrics: ConfusionMetrics
    baseline_params: dict[str, Any]
    baseline_metrics: ConfusionMetrics
    trials_count: int
    trials: list[TuningTrial] = field(default_factory=list)

    def summary(self) -> str:
        lines = [
            "### ⚙️ Dekhbal.ai — থ্রেশহোল্ড টিউনিং ফলাফল",
            "",
            "#### ১. বেসলাইন বনাম টিউনড পারফরম্যান্স তুলনা:",
            "| মেট্রিক | বেসলাইন কনফিগারেশন | অপ্টিমাইজড (টিউনড) | পরিবর্তন |",
            "|---|:---:|:---:|:---:|",
            f"| **Precision** | `{self.baseline_metrics.precision:.1%}` | `{self.best_metrics.precision:.1%}` | {'▲' if self.best_metrics.precision >= self.baseline_metrics.precision else '▼'} |",
            f"| **Recall** | `{self.baseline_metrics.recall:.1%}` | `{self.best_metrics.recall:.1%}` | {'▲' if self.best_metrics.recall >= self.baseline_metrics.recall else '▼'} |",
            f"| **F1 Score** | `{self.baseline_metrics.f1_score:.3f}` | `{self.best_metrics.f1_score:.3f}` | {'▲' if self.best_metrics.f1_score >= self.baseline_metrics.f1_score else '▼'} |",
            f"| **F0.5 (Alert Priority)** | `{self.baseline_metrics.f_beta_05:.3f}` | `{self.best_metrics.f_beta_05:.3f}` | {'▲' if self.best_metrics.f_beta_05 >= self.baseline_metrics.f_beta_05 else '▼'} |",
            f"| **False Alarms (FP)** | `{self.baseline_metrics.fp}` | `{self.best_metrics.fp}` | {'✅ হ্রাস' if self.best_metrics.fp <= self.baseline_metrics.fp else '❌ বৃদ্ধি'} |",
            f"| **গড় Latency** | `{self.baseline_metrics.avg_latency:.2f}s` | `{self.best_metrics.avg_latency:.2f}s` | - |",
            "",
            "#### ২. প্রস্তাবিত সর্বোত্তম থ্রেশহোল্ড প্যারামিটারসমূহ:",
        ]
        for k, v in self.best_params.items():
            lines.append(f"- **`{k}`**: `{v}`")

        return "\n".join(lines)


class ThresholdTuner:
    """ফল ডিটেকশন ও ইভেন্ট রুলস থ্রেশহোল্ড অপ্টিমাইজার।"""

    def __init__(self, suite_cases: list[BenchmarkCase] | None = None):
        self.cases = suite_cases or BenchmarkSuite.get_standard_cases()

    def run_grid_search(
        self,
        angle_candidates: list[float] | None = None,
        aspect_ratio_candidates: list[float] | None = None,
        velocity_candidates: list[float] | None = None,
        confirmation_candidates: list[float] | None = None,
    ) -> TuningResult:
        """গ্রিড সার্চ চালিয়ে ফলস অ্যালার্ম প্রতিরোধী সর্বোত্তম থ্রেশহোল্ড খুঁজে বের করো।"""
        angle_vals = angle_candidates or [55.0, 60.0, 65.0, 70.0]
        ar_vals = aspect_ratio_candidates or [1.1, 1.2, 1.3]
        vel_vals = velocity_candidates or [40.0, 50.0, 60.0]
        conf_vals = confirmation_candidates or [2.0, 2.5, 3.0]

        # বেসলাইন মূল্যায়ন
        baseline_params = {
            "torso_angle_thresh": settings.fall.torso_angle_threshold,
            "aspect_ratio_thresh": settings.fall.aspect_ratio_threshold,
            "velocity_thresh": settings.fall.velocity_threshold,
            "confirmation_seconds": settings.fall.confirmation_seconds,
        }
        baseline_rule = FallRule(**baseline_params)
        baseline_evaluator = PipelineEvaluator(fall_rule=baseline_rule)
        baseline_report = baseline_evaluator.evaluate_suite(self.cases)
        baseline_metrics = baseline_report.metrics

        trials: list[TuningTrial] = []
        best_trial: TuningTrial | None = None

        combos = list(itertools.product(angle_vals, ar_vals, vel_vals, conf_vals))
        logger.info(f"🔍 থ্রেশহোল্ড টিউনিং শুরু হচ্ছে: {len(combos)}টি প্যারামিটার কম্বিনেশন যাচাই করা হবে...")

        for angle, ar, vel, conf in combos:
            params = {
                "torso_angle_thresh": angle,
                "aspect_ratio_thresh": ar,
                "velocity_thresh": vel,
                "confirmation_seconds": conf,
            }
            rule = FallRule(**params)
            evaluator = PipelineEvaluator(fall_rule=rule)
            report = evaluator.evaluate_suite(self.cases)
            m = report.metrics

            # অবজেক্টিভ স্কোর ফাংশন:
            # Alert Fatigue প্রতিরোধের জন্য Precision কে Recall এর চেয়ে ২ গুণ বেশি গুরুত্ব (F0.5)
            # এবং প্রতিটি False Positive এর জন্য কঠোর পেনাল্টি (-0.25)
            score = m.f_beta_05 - (m.fp * 0.25)

            trial = TuningTrial(params=params, metrics=m, score=score)
            trials.append(trial)

            if best_trial is None or trial.score > best_trial.score:
                best_trial = trial

        assert best_trial is not None, "কোনো ট্রায়াল সম্পন্ন করা যায়নি"

        logger.success(
            f"✓ টিউনিং সম্পন্ন! সর্বোত্তম স্কোর: {best_trial.score:.3f} | "
            f"Precision: {best_trial.metrics.precision:.1%} | Recall: {best_trial.metrics.recall:.1%}"
        )

        return TuningResult(
            best_params=best_trial.params,
            best_metrics=best_trial.metrics,
            baseline_params=baseline_params,
            baseline_metrics=baseline_metrics,
            trials_count=len(trials),
            trials=trials,
        )
