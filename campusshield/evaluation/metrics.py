"""Dekhbal.ai — Evaluation Metrics Calculation

Plan Part 4, 14 & 15:
- Precision, Recall, F1-Score, F0.5-Score (Precision-weighted)
- False Alarm Rate per Hour (Alert Fatigue metric)
- Average Detection Latency
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ConfusionMetrics:
    """কম্পিউটার ভিশন ও রুল-ইঞ্জিন ইভেন্ট ডিটেকশন কনফিউশন মেট্রিক্স।"""
    tp: int = 0
    fp: int = 0
    fn: int = 0
    tn: int = 0
    latencies: list[float] = field(default_factory=list)
    total_duration_sec: float = 0.0

    @property
    def total_samples(self) -> int:
        return self.tp + self.fp + self.fn + self.tn

    @property
    def precision(self) -> float:
        """Precision = TP / (TP + FP) — অ্যালার্টগুলোর মধ্যে কত শতাংশ সত্যিকারের ঘটনা"""
        denominator = self.tp + self.fp
        if denominator == 0:
            return 1.0 if self.fn == 0 else 0.0
        return self.tp / denominator

    @property
    def recall(self) -> float:
        """Recall = TP / (TP + FN) — সমস্ত ঘটনার মধ্যে কত শতাংশ সিস্টেম শনাক্ত করতে পেরেছে"""
        denominator = self.tp + self.fn
        if denominator == 0:
            return 1.0 if self.fp == 0 else 0.0
        return self.tp / denominator

    @property
    def f1_score(self) -> float:
        """F1 = 2 * (P * R) / (P + R) — ব্যালেন্সড পারফরম্যান্স"""
        p, r = self.precision, self.recall
        if (p + r) == 0:
            return 0.0
        return 2 * (p * r) / (p + r)

    @property
    def f_beta_05(self) -> float:
        """F0.5 Score — Precision কে Recall এর চেয়ে দ্বিগুণ গুরুত্ব দেয় (অ্যালার্ট ফ্যাটিগ প্রতিরোধের জন্য)"""
        p, r = self.precision, self.recall
        beta = 0.5
        beta_sq = beta ** 2
        denominator = (beta_sq * p) + r
        if denominator == 0:
            return 0.0
        return (1 + beta_sq) * (p * r) / denominator

    @property
    def accuracy(self) -> float:
        """Overall Accuracy = (TP + TN) / Total"""
        total = self.total_samples
        if total == 0:
            return 1.0
        return (self.tp + self.tn) / total

    @property
    def avg_latency(self) -> float:
        """ঘটনা ঘটার পর অ্যালার্ট কনফার্ম হতে গড় সময় (সেকেন্ড)"""
        if not self.latencies:
            return 0.0
        return sum(self.latencies) / len(self.latencies)

    @property
    def false_alarm_rate_per_hour(self) -> float:
        """প্রতি ঘণ্টায় ফলস অ্যালার্ম সংখ্যা (Risk #1 Metric: টার্গেট < ১/শিফট)"""
        if self.total_duration_sec <= 0:
            return 0.0
        hours = self.total_duration_sec / 3600.0
        return self.fp / hours

    def to_dict(self) -> dict[str, Any]:
        return {
            "tp": self.tp,
            "fp": self.fp,
            "fn": self.fn,
            "tn": self.tn,
            "total_samples": self.total_samples,
            "precision": round(self.precision, 4),
            "recall": round(self.recall, 4),
            "f1_score": round(self.f1_score, 4),
            "f05_score": round(self.f_beta_05, 4),
            "accuracy": round(self.accuracy, 4),
            "avg_latency_sec": round(self.avg_latency, 2),
            "false_alarm_rate_per_hour": round(self.false_alarm_rate_per_hour, 2),
            "total_duration_sec": round(self.total_duration_sec, 2),
        }
