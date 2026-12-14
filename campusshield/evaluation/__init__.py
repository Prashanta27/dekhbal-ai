"""Dekhbal.ai — Model Validation & Threshold Tuning Module

Plan Part 4, 9, 14 & 15:
- Benchmark dataset management & synthetic video generation
- Performance evaluation metrics (Precision, Recall, F1, False Alarm Rate, Latency)
- Threshold grid search & tuning to eliminate False Positives (Alert Fatigue)
"""

from campusshield.evaluation.benchmark import BenchmarkCase, BenchmarkSuite, generate_benchmark_videos
from campusshield.evaluation.evaluator import PipelineEvaluator, EvaluationReport
from campusshield.evaluation.metrics import ConfusionMetrics
from campusshield.evaluation.tuner import ThresholdTuner, TuningResult

__all__ = [
    "BenchmarkCase",
    "BenchmarkSuite",
    "generate_benchmark_videos",
    "PipelineEvaluator",
    "EvaluationReport",
    "ConfusionMetrics",
    "ThresholdTuner",
    "TuningResult",
]
