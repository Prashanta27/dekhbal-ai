"""Dekhbal.ai — Alert Dispatcher Schemas & Domain Models (Phase 17)

Production-grade alert payload, delivery status tracking, and secret masking utilities.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from campusshield.events.incident import Incident


SEVERITY_RANK: dict[str, int] = {
    "info": 0,
    "low": 1,
    "medium": 2,
    "high": 3,
    "critical": 4,
}


def severity_meets_threshold(severity: str, min_severity: str) -> bool:
    """সেভিয়ারিটি নির্ধারিত ন্যূনতম সীমা পূরণ করে কি না তা যাচাই করো।"""
    sev_val = SEVERITY_RANK.get((severity or "").lower(), 2)
    min_val = SEVERITY_RANK.get((min_severity or "high").lower(), 3)
    return sev_val >= min_val


def mask_secret(value: str, visible_tail: int = 4) -> str:
    """API টোকেন, পাসওয়ার্ড বা ওয়েবহুক সিক্রেট নিরাপদে মাস্ক করো।"""
    if not value:
        return ""
    if len(value) <= visible_tail + 2:
        return "*" * len(value)
    return f"{'*' * 8}{value[-visible_tail:]}"


class DeliveryStatus(str, Enum):
    """অ্যালার্ট ডেলিভারি স্ট্যাটাস"""
    DELIVERED = "DELIVERED"
    FAILED = "FAILED"
    SKIPPED_COOLDOWN = "SKIPPED_COOLDOWN"
    SKIPPED_SEVERITY = "SKIPPED_SEVERITY"
    DISABLED = "DISABLED"


@dataclass
class AlertPayload:
    """সব চ্যানেলের জন্য একক নর্মালাইজড অ্যালার্ট পে-লোড"""
    incident_id: str
    camera_id: str
    camera_name: str
    event_type: str
    severity: str
    status: str
    track_id: int | None
    confidence: float
    duration_seconds: float
    ai_summary: str
    timestamp: float = field(default_factory=time.time)
    clip_reference: str | None = None
    snapshot_path: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    is_test: bool = False

    @classmethod
    def from_incident(
        cls,
        incident: Incident,
        camera_name: str = "Main Camera",
        ai_summary: str = "",
        is_test: bool = False,
    ) -> AlertPayload:
        cid = getattr(incident, "camera_id", None) or "cam_001"
        summary = ai_summary or (
            f"[{cid}] {incident.event_type} detected (severity={incident.severity}, "
            f"confidence={incident.confidence:.0%})."
        )
        return cls(
            incident_id=incident.incident_id,
            camera_id=cid,
            camera_name=camera_name,
            event_type=incident.event_type,
            severity=incident.severity,
            status=incident.status.value if hasattr(incident.status, "value") else str(incident.status),
            track_id=incident.track_id,
            confidence=incident.confidence,
            duration_seconds=incident.duration_seconds,
            ai_summary=summary,
            timestamp=incident.start_time or time.time(),
            clip_reference=incident.clip_reference,
            snapshot_path=incident.snapshot_path,
            metadata=dict(incident.metadata or {}),
            is_test=is_test,
        )

    @property
    def severity_emoji(self) -> str:
        sev = (self.severity or "").lower()
        if sev == "critical":
            return "🚨"
        if sev == "high":
            return "⚠️"
        if sev == "medium":
            return "🔔"
        return "ℹ️"

    @property
    def event_title(self) -> str:
        mapping = {
            "fall_detected": "Fall Detected / Medical Emergency",
            "restricted_entry": "Restricted Zone Intrusion",
            "crowd_overload": "Crowd Density Overload",
        }
        base = mapping.get(self.event_type, self.event_type.replace("_", " ").title())
        return f"[TEST] {base}" if self.is_test else base

    def to_dict(self) -> dict[str, Any]:
        return {
            "incident_id": self.incident_id,
            "camera_id": self.camera_id,
            "camera_name": self.camera_name,
            "event_type": self.event_type,
            "event_title": self.event_title,
            "severity": self.severity,
            "status": self.status,
            "track_id": self.track_id,
            "confidence": round(self.confidence, 4),
            "duration_seconds": round(self.duration_seconds, 2),
            "ai_summary": self.ai_summary,
            "timestamp": self.timestamp,
            "time_formatted": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(self.timestamp)),
            "clip_reference": self.clip_reference,
            "snapshot_path": self.snapshot_path,
            "metadata": self.metadata,
            "is_test": self.is_test,
        }


@dataclass
class AlertDeliveryResult:
    """প্রতিটি চ্যানেলে অ্যালার্ট পাঠানোর অডিট ফলাফল"""
    incident_id: str
    camera_id: str
    event_type: str
    severity: str
    channel: str
    status: DeliveryStatus
    recipient: str = ""
    attempts: int = 1
    latency_ms: float = 0.0
    http_status: int | None = None
    error_message: str | None = None
    summary: str = ""
    is_test: bool = False
    delivery_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.delivery_id,
            "incident_id": self.incident_id,
            "camera_id": self.camera_id,
            "event_type": self.event_type,
            "severity": self.severity,
            "channel": self.channel,
            "status": self.status.value,
            "recipient": self.recipient,
            "attempts": self.attempts,
            "latency_ms": round(self.latency_ms, 2),
            "http_status": self.http_status,
            "error_message": self.error_message,
            "summary": self.summary,
            "is_test": self.is_test,
            "timestamp": self.timestamp,
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(self.timestamp)),
        }
