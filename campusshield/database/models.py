"""Dekhbal.ai — SQLAlchemy Database Models

Plan Part 8: Database Design (PostgreSQL / SQLite)
Tables:
  - cameras
  - zones
  - incidents
  - events
  - alerts
"""

from __future__ import annotations

import datetime
import uuid
from typing import Any, List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def generate_uuid() -> str:
    """ইউনিক স্ট্রিং আইডি তৈরি"""
    return str(uuid.uuid4())


def utc_now() -> datetime.datetime:
    """UTC বর্তমান টাইমস্ট্যাম্প"""
    return datetime.datetime.now(datetime.timezone.utc)


class Base(DeclarativeBase):
    """SQLAlchemy 2.0 Base Class"""
    pass


class CameraModel(Base):
    """ক্যামেরা টেবিল (Plan Part 8: cameras)"""
    __tablename__ = "cameras"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    source_type: Mapped[str] = mapped_column(String(20), nullable=False)  # 'mp4', 'webcam', 'rtsp'
    source_uri: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    # Relationships
    zones: Mapped[List[ZoneModel]] = relationship("ZoneModel", back_populates="camera", cascade="all, delete-orphan")
    incidents: Mapped[List[IncidentModel]] = relationship("IncidentModel", back_populates="camera")
    events: Mapped[List[EventModel]] = relationship("EventModel", back_populates="camera")

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "source_type": self.source_type,
            "source_uri": self.source_uri,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class ZoneModel(Base):
    """পলিমার জোন টেবিল (Plan Part 8: zones)"""
    __tablename__ = "zones"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    camera_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("cameras.id"), nullable=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    polygon: Mapped[Any] = mapped_column(JSON, nullable=False)  # [[x1,y1], [x2,y2], ...]
    zone_type: Mapped[str] = mapped_column(String(30), default="restricted")  # 'restricted', 'crowd_monitor'
    severity: Mapped[str] = mapped_column(String(20), default="high")
    max_capacity: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    # Relationships
    camera: Mapped[Optional[CameraModel]] = relationship("CameraModel", back_populates="zones")
    events: Mapped[List[EventModel]] = relationship("EventModel", back_populates="zone")

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "camera_id": self.camera_id,
            "name": self.name,
            "polygon": self.polygon,
            "zone_type": self.zone_type,
            "severity": self.severity,
            "max_capacity": self.max_capacity,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class IncidentModel(Base):
    """ইনসিডেন্ট টেবিল (Plan Part 8: incidents)"""
    __tablename__ = "incidents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    camera_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("cameras.id"), nullable=True)
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)  # 'fall_detected', 'restricted_entry'
    rule_name: Mapped[str] = mapped_column(String(50), default="")
    severity: Mapped[str] = mapped_column(String(20), nullable=False)  # 'low', 'medium', 'high', 'critical'
    status: Mapped[str] = mapped_column(String(20), default="open", index=True)  # open/acknowledged/resolved
    max_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    track_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    start_frame: Mapped[int] = mapped_column(Integer, default=0)
    last_frame: Mapped[int] = mapped_column(Integer, default=0)
    alert_count: Mapped[int] = mapped_column(Integer, default=1)
    bbox: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    clip_reference: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    snapshot_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ai_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    opened_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    closed_at: Mapped[Optional[datetime.datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    camera: Mapped[Optional[CameraModel]] = relationship("CameraModel", back_populates="incidents")
    events: Mapped[List[EventModel]] = relationship("EventModel", back_populates="incident")
    alerts: Mapped[List[AlertModel]] = relationship("AlertModel", back_populates="incident", cascade="all, delete-orphan")

    def to_dict(self) -> dict[str, Any]:
        start_ts = self.opened_at.timestamp() if self.opened_at else 0.0
        last_ts = (self.closed_at.timestamp() if self.closed_at else start_ts) + self.duration_seconds
        return {
            "incident_id": self.id,
            "camera_id": self.camera_id,
            "event_type": self.event_type,
            "rule_name": self.rule_name,
            "severity": self.severity,
            "status": self.status.upper(),
            "confidence": self.max_confidence,
            "max_confidence": self.max_confidence,
            "track_id": self.track_id,
            "start_time": start_ts,
            "last_seen_time": last_ts,
            "duration_seconds": self.duration_seconds,
            "start_frame": self.start_frame,
            "last_frame": self.last_frame,
            "alert_count": self.alert_count,
            "bbox": self.bbox,
            "clip_reference": self.clip_reference,
            "snapshot_path": self.snapshot_path,
            "ai_summary": self.ai_summary,
            "metadata": self.metadata_json or {},
            "opened_at": self.opened_at.isoformat() if self.opened_at else None,
            "closed_at": self.closed_at.isoformat() if self.closed_at else None,
        }


class EventModel(Base):
    """কাঁচা ইভেন্ট রেকর্ড টেবিল (Plan Part 8: events)"""
    __tablename__ = "events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    camera_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("cameras.id"), nullable=True)
    zone_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("zones.id"), nullable=True)
    incident_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("incidents.id"), nullable=True)
    track_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    rule_name: Mapped[str] = mapped_column(String(50), default="")
    severity: Mapped[str] = mapped_column(String(20), default="medium")
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    frame_index: Mapped[int] = mapped_column(Integer, default=0)
    evidence: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    # Relationships
    camera: Mapped[Optional[CameraModel]] = relationship("CameraModel", back_populates="events")
    zone: Mapped[Optional[ZoneModel]] = relationship("ZoneModel", back_populates="events")
    incident: Mapped[Optional[IncidentModel]] = relationship("IncidentModel", back_populates="events")

    __table_args__ = (
        Index("idx_events_camera_time", "camera_id", "created_at"),
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "camera_id": self.camera_id,
            "zone_id": self.zone_id,
            "incident_id": self.incident_id,
            "track_id": self.track_id,
            "event_type": self.event_type,
            "rule_name": self.rule_name,
            "severity": self.severity,
            "confidence": self.confidence,
            "frame_index": self.frame_index,
            "evidence": self.evidence,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class AlertModel(Base):
    """অ্যালার্ট ডিস্ট্রিবিউশন হিস্টোরি (Plan Part 8: alerts)"""
    __tablename__ = "alerts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    incident_id: Mapped[str] = mapped_column(String(36), ForeignKey("incidents.id"), nullable=False)
    channel: Mapped[str] = mapped_column(String(20), default="dashboard")  # 'dashboard', 'email', 'sms'
    sent_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    acknowledged: Mapped[bool] = mapped_column(Boolean, default=False)

    # Relationships
    incident: Mapped[IncidentModel] = relationship("IncidentModel", back_populates="alerts")

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "incident_id": self.incident_id,
            "channel": self.channel,
            "sent_at": self.sent_at.isoformat() if self.sent_at else None,
            "acknowledged": self.acknowledged,
        }


class AlertAuditLogModel(Base):
    """মাল্টি-চ্যানেল অ্যালার্ট ডেলিভারি অডিট লগ (Phase 17)"""
    __tablename__ = "alert_audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    incident_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    camera_id: Mapped[str] = mapped_column(String(36), default="cam_001")
    event_type: Mapped[str] = mapped_column(String(50), default="fall_detected")
    severity: Mapped[str] = mapped_column(String(20), default="high")
    channel: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    recipient: Mapped[str] = mapped_column(Text, default="")
    attempts: Mapped[int] = mapped_column(Integer, default=1)
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0)
    http_status: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    summary: Mapped[str] = mapped_column(Text, default="")
    is_test: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "incident_id": self.incident_id,
            "camera_id": self.camera_id,
            "event_type": self.event_type,
            "severity": self.severity,
            "channel": self.channel,
            "status": self.status,
            "recipient": self.recipient,
            "attempts": self.attempts,
            "latency_ms": round(self.latency_ms, 2),
            "http_status": self.http_status,
            "error_message": self.error_message,
            "summary": self.summary,
            "is_test": self.is_test,
            "timestamp": self.created_at.timestamp() if self.created_at else 0.0,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class AlertChannelConfigModel(Base):
    """অ্যাডমিন-কনফিগারকৃত অ্যালার্ট চ্যানেল ও গ্লোবাল পলিসি স্টোরেজ (Phase 17)"""
    __tablename__ = "alert_channel_configs"

    channel: Mapped[str] = mapped_column(String(30), primary_key=True)  # 'email', 'webhook', 'slack', 'telegram', '_global'
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    config_json: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    updated_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    def to_dict(self) -> dict[str, Any]:
        return {
            "channel": self.channel,
            "enabled": self.enabled,
            "config": self.config_json or {},
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class UserModel(Base):
    """ব্যবহারকারী ও RBAC রোল টেবিল (Phase 18)"""
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="viewer", index=True)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_login_at: Mapped[Optional[datetime.datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "username": self.username,
            "full_name": self.full_name,
            "role": self.role,
            "is_active": self.is_active,
            "last_login_at": self.last_login_at.isoformat() if self.last_login_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class SecurityAuditLogModel(Base):
    """অপরিবর্তনীয় সিকিউরিটি ও কমপ্লায়েন্স অডিট লগ (Phase 18)"""
    __tablename__ = "security_audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    actor_username: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    actor_role: Mapped[str] = mapped_column(String(20), nullable=False, default="viewer")
    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(50), default="system")
    resource_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="SUCCESS", index=True)
    ip_address: Mapped[str] = mapped_column(String(64), default="127.0.0.1")
    details_json: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "actor_username": self.actor_username,
            "actor_role": self.actor_role,
            "action": self.action,
            "resource_type": self.resource_type,
            "resource_id": self.resource_id,
            "status": self.status,
            "ip_address": self.ip_address,
            "details": self.details_json or {},
            "timestamp": self.created_at.timestamp() if self.created_at else 0.0,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
