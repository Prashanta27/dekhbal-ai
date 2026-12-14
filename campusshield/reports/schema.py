"""Dekhbal.ai — Incident Report Schema (Phase 15)

স্ট্রাকচার্ড AI ইনসিডেন্ট রিপোর্ট স্কিমা এবং ফরম্যাটিং।
"""

from __future__ import annotations

import time
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any, List, Optional


@dataclass
class ReportMetric:
    """প্রতিবেদনের একক পরিমাপক বা সেন্সর মেট্রিক"""
    label: str
    value: Any
    unit: str = ""
    status: str = "normal"  # 'normal', 'warning', 'critical'

    def to_dict(self) -> dict[str, Any]:
        return {
            "label": self.label,
            "value": self.value,
            "unit": self.unit,
            "status": self.status,
        }


@dataclass
class IncidentReport:
    """একটি পূর্ণাঙ্গ AI ইনসিডেন্ট অডিট ও ইনভেস্টিগেশন রিপোর্ট"""
    report_id: str = field(default_factory=lambda: f"rep_{uuid.uuid4().hex[:8]}")
    incident_id: str = ""
    timestamp: str = ""
    camera_id: str = "cam_001"
    camera_name: str = "Main Campus Camera"
    event_type: str = "general"
    severity: str = "medium"
    status: str = "OPEN"
    track_id: Optional[int] = None
    duration_seconds: float = 0.0

    # মূল AI কন্টেন্ট
    title: str = ""
    summary: str = ""
    narrative: str = ""
    observable_facts: list[str] = field(default_factory=list)
    metrics: list[ReportMetric] = field(default_factory=list)
    recommended_actions: list[str] = field(default_factory=list)
    compliance_category: str = "General Safety & Security"
    risk_score: float = 0.5  # 0.0 - 1.0

    # প্রমাণাদি ও রেফারেন্স
    clip_reference: Optional[str] = None
    snapshot_path: Optional[str] = None

    # মেটাডাটা
    provider: str = "offline"
    model_name: str = "deterministic-expert-v1"
    created_at: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        """ডিকশনারি রূপান্তর (API ও DB সংরক্ষণের জন্য)"""
        return {
            "report_id": self.report_id,
            "incident_id": self.incident_id,
            "timestamp": self.timestamp,
            "camera_id": self.camera_id,
            "camera_name": self.camera_name,
            "event_type": self.event_type,
            "severity": self.severity,
            "status": self.status,
            "track_id": self.track_id,
            "duration_seconds": self.duration_seconds,
            "title": self.title,
            "summary": self.summary,
            "narrative": self.narrative,
            "observable_facts": self.observable_facts,
            "metrics": [m.to_dict() if isinstance(m, ReportMetric) else m for m in self.metrics],
            "recommended_actions": self.recommended_actions,
            "compliance_category": self.compliance_category,
            "risk_score": self.risk_score,
            "clip_reference": self.clip_reference,
            "snapshot_path": self.snapshot_path,
            "provider": self.provider,
            "model_name": self.model_name,
            "created_at": self.created_at,
        }

    def to_markdown(self) -> str:
        """প্রিন্টিং বা এক্সপোর্টের জন্য ফরম্যাটেড মার্কডাউন রিপোর্ট"""
        sev_emoji = {
            "critical": "🔴 CRITICAL",
            "high": "🟠 HIGH",
            "medium": "🟡 MEDIUM",
            "low": "🔵 LOW",
        }.get(self.severity.lower(), self.severity.upper())

        lines = [
            f"# 📋 Dekhbal.ai — ইনসিডেন্ট রিপোর্ট #{self.incident_id}",
            f"> **রিপোর্ট আইডি:** `{self.report_id}` | **জেনারেটরের ধরন:** `{self.provider} ({self.model_name})`",
            "",
            "## ১. ঘটনা সারসংক্ষেপ (Executive Summary)",
            f"- **শিরোনাম:** **{self.title}**",
            f"- **ঘটনার ধরন:** `{self.event_type}` | **তীব্রতা (Severity):** {sev_emoji}",
            f"- **ক্যামেরা অবস্থান:** `{self.camera_id}` — *{self.camera_name}*",
            f"- **শনাক্তকৃত ব্যক্তি / ট্র্যাক:** `#{self.track_id}` | **সময়কাল:** `{self.duration_seconds}s`",
            f"- **সময়কাল স্ট্যাম্প:** `{self.timestamp}`",
            f"- **কমপ্লায়েন্স ক্যাটাগরি:** `{self.compliance_category}`",
            f"- **রিস্ক স্কোর (ঝুঁকি মাত্রা):** `{self.risk_score * 100:.0f}%`",
            "",
            "### AI সারসংক্ষেপ:",
            f"> {self.summary}",
            "",
            "## ২. বিশদ কালানুক্রমিক বর্ণনা (Chronological Narrative)",
            self.narrative,
            "",
            "## ৩. চাক্ষুষ পর্যবেক্ষণ ও প্রামাণ্য ডেটা (Observable Sensor Facts)",
        ]

        if self.observable_facts:
            for fact in self.observable_facts:
                lines.append(f"- 🔍 {fact}")
        else:
            lines.append("- কোনো অতিরিক্ত ফ্যাক্ট রেকর্ড করা হয়নি।")

        lines.extend([
            "",
            "## ৪. বায়োমেকানিকাল ও স্পেশিয়াল মেট্রিক্স (Diagnostic Metrics)",
            "| মেট্রিক | মান | ইউনিট | স্ট্যাটাস |",
            "|---|---|---|---|",
        ])

        for m in self.metrics:
            m_dict = m.to_dict() if isinstance(m, ReportMetric) else m
            st_badge = "⚠️ " if m_dict.get("status") in ("warning", "critical") else "✅ "
            lines.append(f"| {m_dict.get('label')} | `{m_dict.get('value')}` | {m_dict.get('unit', '-')} | {st_badge}{m_dict.get('status')} |")

        lines.extend([
            "",
            "## ৫. নির্ধারিত নিরাপত্তা প্রোটোকল ও করণীয় (Standard Operating Procedure - SOP)",
        ])

        if self.recommended_actions:
            for idx, action in enumerate(self.recommended_actions, 1):
                lines.append(f"{idx}. [ ] {action}")
        else:
            lines.append("- কোনো নির্দিষ্ট করণীয় নির্দেশিত হয়নি।")

        lines.extend([
            "",
            "## ৬. ডিজিটাল সাক্ষ্য ও অডিট ট্রেইল (Evidentiary Artifacts)",
            f"- **ভিডিও ক্লিপ রেফারেন্স:** `{self.clip_reference or 'অফলাইন বা সেভ প্রক্রিয়াধীন'}`",
            f"- **স্ন্যাপশট ফাইল:** `{self.snapshot_path or 'বিদ্যমান নেই'}`",
            f"- **সিস্টেম অডিট স্ট্যাম্প:** `{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(self.created_at))}`",
            "",
            "---",
            "*Generated by Dekhbal.ai Platform • Explainable Safety Intelligence System*",
        ])

        return "\n".join(lines)
