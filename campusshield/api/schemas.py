"""Dekhbal.ai — FastAPI Request & Response Schemas

Plan Part 10: FastAPI Endpoints & Pydantic Data Models
"""

from __future__ import annotations

import time
from typing import Any, List, Optional
from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """System health & worker telemetry"""
    status: str = "ok"
    project: str = "Dekhbal.ai"
    version: str = "0.1.0"
    worker_running: bool = False
    fps: float = 0.0
    frames_processed: int = 0
    active_tracks: int = 0
    total_occupancy: int = 0
    peak_occupancy: int = 0
    crowd_alerts_active: int = 0
    active_incidents: int = 0
    total_incidents: int = 0
    clips_saved: int = 0
    snapshots_saved: int = 0
    active_recordings: int = 0
    timestamp: float = Field(default_factory=time.time)


class CameraResponse(BaseModel):
    """Camera information (Plan Part 8 & 10)"""
    id: str
    name: str
    source_type: str  # 'mp4', 'webcam', 'rtsp'
    source_uri: str
    is_active: bool = True
    created_at: Optional[Any] = None


class CameraCreate(BaseModel):
    """Add new camera stream request (Phase 14)"""
    id: Optional[str] = None
    name: str
    source_type: str = "mp4"
    source_uri: str
    is_active: bool = True


class CameraSourceUpdate(BaseModel):
    """Update camera video source request (Upload, Webcam, Mobile, CCTV)"""
    source_uri: str
    source_type: Optional[str] = None
    name: Optional[str] = None



class ZoneCreate(BaseModel):
    """New polygon zone request"""
    zone_id: Optional[str] = None
    name: str
    polygon: List[List[int]] = Field(..., description="[[x1,y1], [x2,y2], ...] coordinate list")
    zone_type: str = "restricted"
    severity: str = "high"
    debounce_frames: int = 2


class ZoneResponse(BaseModel):
    """Polygon zone details"""
    zone_id: str
    name: str
    polygon: List[List[int]]
    zone_type: str
    severity: str
    debounce_frames: int = 2
    camera_id: Optional[str] = None
    created_at: Optional[Any] = None


class IncidentResponse(BaseModel):
    """Incident detail schema (Plan Part 7 & 10)"""
    incident_id: str
    event_type: str
    rule_name: str = ""
    severity: str
    status: str
    track_id: Optional[int] = None
    start_time: float = 0.0
    last_seen_time: float = 0.0
    duration_seconds: float = 0.0
    start_frame: int = 0
    last_frame: int = 0
    confidence: float = 0.0
    bbox: Optional[List[int]] = None
    alert_count: int = 1
    clip_reference: Optional[str] = None
    snapshot_path: Optional[str] = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    ai_summary: Optional[str] = None


class IncidentStatusUpdate(BaseModel):
    """Status update payload (Plan Part 10: PATCH /incidents/{id})"""
    status: str = Field(..., description="OPEN, IN_PROGRESS, RESOLVED, or FALSE_POSITIVE")


class EventResponse(BaseModel):
    """Raw event item"""
    event_id: str
    event_type: str
    rule_name: str
    severity: str
    confidence: float
    track_id: Optional[int] = None
    frame_index: int = 0
    timestamp: float
    metadata: dict[str, Any] = Field(default_factory=dict)


class AnalyticsSummaryResponse(BaseModel):
    """Aggregated incidents metrics for dashboard"""
    total_incidents: int
    active_incidents: int
    resolved_incidents: int
    by_severity: dict[str, int]
    by_type: dict[str, int]
    by_status: dict[str, int]


class CameraCrowdConfigRequest(BaseModel):
    """Crowd capacity & zone monitoring config request (Phase 16)"""
    max_capacity: Optional[int] = Field(default=None, ge=1, le=500)
    enabled: Optional[bool] = True
    confirmation_seconds: Optional[float] = Field(default=None, ge=0.0, le=30.0)
    zone_preset: Optional[str] = Field(
        default=None,
        description="'scene' (full frame), 'gate_queue', 'hall_center', 'corridor_chokepoint', or 'custom'",
    )
    polygon: Optional[List[List[int]]] = None
    zone_name: Optional[str] = None


class CrowdTimelinePointSchema(BaseModel):
    timestamp: float
    time_label: str
    count: int
    max_capacity: int
    utilization_pct: float
    density_level: str
    cluster_count: int = 0


class CameraOccupancySchema(BaseModel):
    camera_id: str
    camera_name: str
    is_active: bool = True
    enabled: bool = True
    current_count: int = 0
    max_capacity: int = 8
    utilization_pct: float = 0.0
    density_level: str = "LOW"
    is_overloaded: bool = False
    cluster_count: int = 0
    max_cluster_size: int = 0
    peak_count: int = 0
    peak_timestamp: Optional[float] = None
    avg_count: float = 0.0
    confirmation_seconds: float = 2.0
    crowd_zones: List[dict[str, Any]] = Field(default_factory=list)
    zone_counts: List[dict[str, Any]] = Field(default_factory=list)
    timeline: List[CrowdTimelinePointSchema] = Field(default_factory=list)


class CrowdAnalyticsResponse(BaseModel):
    """Campus-wide Crowd Density & Occupancy Analytics (Phase 16)"""
    total_occupancy: int = 0
    total_capacity: int = 0
    overall_utilization_pct: float = 0.0
    peak_occupancy: int = 0
    crowd_alerts_active: int = 0
    total_clusters: int = 0
    highest_density_camera: Optional[str] = None
    cameras: List[CameraOccupancySchema] = Field(default_factory=list)
    timestamp: float = Field(default_factory=time.time)


class ReportMetricSchema(BaseModel):
    label: str
    value: Any
    unit: str = ""
    status: str = "normal"


class IncidentReportResponse(BaseModel):
    """AI Incident Report Details (Plan Part 14: Phase 15)"""
    report_id: str
    incident_id: str
    timestamp: str
    camera_id: str
    camera_name: str
    event_type: str
    severity: str
    status: str
    track_id: Optional[int] = None
    duration_seconds: float = 0.0
    title: str
    summary: str
    narrative: str
    observable_facts: List[str] = Field(default_factory=list)
    metrics: List[ReportMetricSchema] = Field(default_factory=list)
    recommended_actions: List[str] = Field(default_factory=list)
    compliance_category: str = "General Safety & Security"
    risk_score: float = 0.5
    clip_reference: Optional[str] = None
    snapshot_path: Optional[str] = None
    provider: str = "offline"
    model_name: str = "deterministic-expert-v1"
    created_at: float


class AlertGlobalSettingsUpdate(BaseModel):
    """Global Alert Dispatcher policy settings (Phase 17)"""
    enabled: Optional[bool] = None
    min_severity: Optional[str] = Field(default=None, description="low, medium, high, or critical")
    cooldown_seconds: Optional[float] = Field(default=None, ge=0.0, le=3600.0)


class AlertChannelUpdate(BaseModel):
    """Dynamic update for an alert channel (Phase 17)"""
    enabled: Optional[bool] = None
    webhook_url: Optional[str] = None
    webhook_secret: Optional[str] = None
    slack_webhook_url: Optional[str] = None
    telegram_bot_token: Optional[str] = None
    telegram_chat_id: Optional[str] = None
    smtp_host: Optional[str] = None
    smtp_port: Optional[int] = Field(default=None, ge=1, le=65535)
    smtp_username: Optional[str] = None
    smtp_password: Optional[str] = None
    smtp_use_tls: Optional[bool] = None
    email_from: Optional[str] = None
    email_recipients: Optional[Any] = None  # list[str] or comma-separated str


class AlertTestRequest(BaseModel):
    """Trigger a test alert delivery (Phase 17)"""
    channel: Optional[str] = Field(default="all", description="webhook, slack, telegram, email, or all")


class LoginRequest(BaseModel):
    """JWT login request (Phase 18)"""
    username: str
    password: str


class UserCreateRequest(BaseModel):
    """Create RBAC user (Phase 18)"""
    username: str = Field(..., min_length=3, max_length=64)
    full_name: str = Field(..., min_length=2, max_length=120)
    role: str = Field(default="viewer", description="admin, operator, auditor, or viewer")
    password: str = Field(..., min_length=6, max_length=128)
    is_active: bool = True


class UserUpdateRequest(BaseModel):
    """Update RBAC user (Phase 18)"""
    full_name: Optional[str] = None
    role: Optional[str] = None
    is_active: Optional[bool] = None
    password: Optional[str] = Field(default=None, min_length=6, max_length=128)


class SecurityPolicyUpdate(BaseModel):
    """Toggle strict JWT enforcement (Phase 18)"""
    enforce_auth: bool


class RetentionPolicyUpdate(BaseModel):
    """Update automated storage retention & privacy lifecycle policy (Phase 20)"""
    auto_cleanup_enabled: Optional[bool] = None
    clips_max_age_days: Optional[int] = Field(default=None, ge=1, le=3650)
    snapshots_max_age_days: Optional[int] = Field(default=None, ge=1, le=3650)
    uploads_max_age_hours: Optional[int] = Field(default=None, ge=1, le=8760)
    max_storage_mb: Optional[int] = Field(default=None, ge=50, le=1048576)


class PrivacyConfigUpdate(BaseModel):
    """Update GDPR Visual Privacy Shield configuration (Phase 21)"""
    mode: Optional[str] = Field(default=None, description="off | face_blur | pixelate_body")
    blur_strength: Optional[int] = Field(default=None, ge=5, le=99)
    pixel_block_size: Optional[int] = Field(default=None, ge=4, le=48)
    exempt_active_incidents: Optional[bool] = None


class HeatmapOverlayUpdate(BaseModel):
    """Toggle live video spatial motion heatmap overlay (Phase 22)"""
    enabled: bool
    camera_id: Optional[str] = None
    alpha: Optional[float] = Field(default=None, ge=0.1, le=0.85)


class CurfewPolicyUpdate(BaseModel):
    """Update After-Hours Curfew Escalation policy (Phase 22)"""
    enabled: Optional[bool] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    active_days: Optional[List[int]] = None


class TripwireCreateRequest(BaseModel):
    """Add directional virtual tripwire line to a camera (Phase 23)"""
    name: str = Field(..., min_length=1, max_length=64)
    start_point: List[int] = Field(..., min_length=2, max_length=2)
    end_point: List[int] = Field(..., min_length=2, max_length=2)
    allowed_direction: str = Field(default="both", description="both | a_to_b | b_to_a")


class IncidentAckRequest(BaseModel):
    """Acknowledge & assign an incident to a responder (Phase 24)"""
    assigned_to: Optional[str] = Field(default=None, max_length=64)
    notes: str = Field(default="", max_length=300)


class EmergencyDeclareRequest(BaseModel):
    """Declare campus-wide emergency lockdown / evacuation (Phase 24)"""
    mode: str = Field(..., description="EVACUATION | LOCKDOWN | MEDICAL_CODE")
    reason: str = Field(..., min_length=2, max_length=300)


class MusterUpdateRequest(BaseModel):
    """Update emergency muster sector clearance status (Phase 24)"""
    status: str = Field(..., description="PENDING | CLEAR | ASSISTANCE_NEEDED")
    note: str = Field(default="", max_length=200)


class EmergencyClearRequest(BaseModel):
    """Clear active emergency back to NORMAL posture (Phase 24)"""
    summary_note: str = Field(default="", max_length=300)


class AssistantQueryRequest(BaseModel):
    """RAG Knowledge Search & Operator Guide Query (Phase 25)"""
    query: str = Field(..., min_length=1, max_length=500)
    top_k: int = Field(default=3, ge=1, le=8)
    history: Optional[List[dict[str, Any]]] = None
    session_id: Optional[str] = Field(default=None, max_length=128)


class AssistantClearRequest(BaseModel):
    """Clear RAG conversation history for a session"""
    session_id: Optional[str] = Field(default=None, max_length=128)

