"""Dekhbal.ai — Central Configuration

সব configurable parameter এখানে থাকবে।
.env ফাইল থেকে override করা যাবে।
"""

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Project root (campusshield/campusshield/config/settings.py → ৩ লেভেল উপরে)
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
ENV_FILE = PROJECT_ROOT / ".env"


def _config(prefix: str = "") -> SettingsConfigDict:
    """সব settings class-এর জন্য common config।

    - env_file absolute path: যেকোনো folder থেকে চালালেও .env পাবে
    - extra="ignore": .env-এ অন্য prefix-এর key থাকলে crash করবে না
    """
    return SettingsConfigDict(
        env_prefix=prefix,
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )


class DetectionSettings(BaseSettings):
    """YOLO Detection parameters (Plan Part 3)"""
    model: str = Field(default="yolov8n.pt", description="YOLO model path/name")
    confidence: float = Field(default=0.45, ge=0.0, le=1.0, description="Detection confidence threshold")
    iou: float = Field(default=0.45, ge=0.0, le=1.0, description="NMS IoU threshold")
    person_class_id: int = Field(default=0, description="COCO person class ID")
    imgsz: int = Field(default=640, description="YOLO input image size")

    model_config = _config("DETECTION_")


class VideoSettings(BaseSettings):
    """Video pipeline parameters (Plan Part 3)"""
    frame_skip: int = Field(default=2, ge=0, description="প্রতি N ফ্রেম skip করবে (0=skip নেই)")
    target_width: int = Field(default=640, description="Resize target width")
    target_height: int = Field(default=640, description="Resize target height")
    display_width: int = Field(default=1280, description="Display window width")
    display_height: int = Field(default=720, description="Display window height")

    model_config = _config("VIDEO_")


class TrackingSettings(BaseSettings):
    """Tracking parameters (Plan Part 3) — Phase 2 এ ব্যবহার হবে"""
    tracker: str = Field(default="bytetrack.yaml", description="Tracker config")
    track_thresh: float = Field(default=0.5, description="Tracking confidence threshold")
    track_buffer: int = Field(default=30, description="Track হারালে কত ফ্রেম মনে রাখবে")
    match_thresh: float = Field(default=0.8, description="Tracking match threshold")

    model_config = _config("TRACKING_")


class FallDetectionSettings(BaseSettings):
    """Fall detection thresholds (Plan Part 4) — Phase 5 এ ব্যবহার হবে"""
    torso_angle_threshold: float = Field(default=60.0, description="Torso angle (degrees) for horizontal")
    aspect_ratio_threshold: float = Field(default=1.2, description="BBox width/height ratio for fall")
    velocity_threshold: float = Field(default=50.0, description="Vertical velocity spike threshold (px/frame)")
    confirmation_seconds: float = Field(default=2.5, description="কত সেকেন্ড ধরে horizontal থাকলে confirm")
    bbox_height_drop_pct: float = Field(default=0.4, description="BBox height 40% drop = fall candidate")
    confidence_min: float = Field(default=0.6, description="Minimum confidence to create event")

    model_config = _config("FALL_")


class PoseSettings(BaseSettings):
    """MediaPipe Pose parameters (Plan Part 3) — Phase 3 এ ব্যবহার"""
    enabled: bool = Field(default=True, description="Enable MediaPipe BlazePose keypoint estimation")
    model_complexity: int = Field(default=1, ge=0, le=2, description="0=lite, 1=full, 2=heavy")
    min_detection_confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    min_tracking_confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    min_visibility: float = Field(default=0.5, ge=0.0, le=1.0, description="Keypoint visibility threshold")
    bbox_padding: float = Field(default=0.1, ge=0.0, le=0.5, description="BBox crop padding (10%)")

    model_config = _config("POSE_")


class ZoneSettings(BaseSettings):
    """Restricted Zone parameters (Plan Part 5 & 14) — Phase 6 এ ব্যবহার"""
    debounce_frames: int = Field(default=2, ge=1, description="কত ফ্রেম জোনের ভেতরে থাকলে অ্যালার্ট ট্রিগার হবে")
    default_severity: str = Field(default="high", description="Default alert severity: medium, high, critical")
    min_confidence: float = Field(default=0.7, ge=0.0, le=1.0)
    alpha: float = Field(default=0.25, ge=0.0, le=1.0, description="Zone polygon transparency alpha")

    model_config = _config("ZONE_")


class APISettings(BaseSettings):
    """FastAPI Server parameters (Plan Part 10 & Phase 8)"""
    host: str = Field(default="127.0.0.1", description="FastAPI host")
    port: int = Field(default=8000, description="FastAPI port")
    reload: bool = Field(default=False, description="Auto reload")
    cors_origins: list[str] = Field(default=["*"], description="Allowed CORS origins")
    default_source: str = Field(default="output/sample_test.mp4", description="Default video source for worker")
    max_cameras: int = Field(default=0, ge=0, description="Max default cameras to load (0 = all 3)")
    low_memory_mode: bool = Field(default=False, description="Optimize PyTorch threads/caches for 512MB free cloud hosts")

    model_config = _config("API_")


class DatabaseSettings(BaseSettings):
    """Database & Persistence parameters (Plan Part 8 & Phase 9)"""
    url: str = Field(
        default="sqlite+aiosqlite:///campusshield.db",
        description="Async database connection URL (PostgreSQL or SQLite)",
    )
    echo: bool = Field(default=False, description="Log SQL statements")
    pool_size: int = Field(default=10, description="Connection pool size")
    max_overflow: int = Field(default=20, description="Max overflow connections")

    model_config = _config("DB_")


class ClipSettings(BaseSettings):
    """Incident Video Clip & Snapshot parameters (Plan Part 14: Phase 11)"""
    pre_buffer_seconds: float = Field(default=3.0, ge=1.0, le=10.0, description="ঘটনার পূর্ববর্তী বাফার (সেকেন্ডে)")
    post_buffer_seconds: float = Field(default=4.0, ge=1.0, le=15.0, description="ঘটনার পরবর্তী রেকর্ডিং (সেকেন্ডে)")
    max_clip_seconds: float = Field(default=10.0, ge=3.0, le=30.0, description="সর্বোচ্চ ক্লিপ দৈর্ঘ্য (সেকেন্ডে)")
    fps: float = Field(default=20.0, ge=5.0, le=60.0, description="রেকর্ডেড ক্লিপের ফ্রেমরেট")
    save_annotated: bool = Field(default=True, description="অ্যানোটেটেড ফ্রেম দিয়ে ক্লিপ সেভ করবে কি না")
    clips_dir: Path = Field(default=PROJECT_ROOT / "output" / "clips", description="ক্লিপ সংরক্ষণের ফোল্ডার")
    snapshots_dir: Path = Field(default=PROJECT_ROOT / "output" / "snapshots", description="স্ন্যাপশট সংরক্ষণের ফোল্ডার")
    video_codec: str = Field(default="mp4v", description="ভিডিও কোডেক (mp4v, avc1)")

    model_config = _config("CLIP_")


class LLMSettings(BaseSettings):
    """LLM Incident Report parameters (Plan Part 14: Phase 15)"""
    enabled: bool = Field(default=True, description="Enable AI report generation")
    provider: str = Field(default="offline", description="Provider: offline, ollama, openai, mock")
    model: str = Field(default="llama3", description="LLM model name (for ollama/openai)")
    api_base: str = Field(default="http://localhost:11434/v1", description="OpenAI/Ollama API base URL")
    api_key: str = Field(default="", description="API key (optional for local Ollama)")
    timeout_seconds: float = Field(default=6.0, ge=1.0, le=60.0, description="LLM request timeout")
    language: str = Field(default="bn", description="Report primary language: bn or en")
    temperature: float = Field(default=0.2, ge=0.0, le=1.0, description="Sampling temperature")

    model_config = _config("LLM_")


class CrowdSettings(BaseSettings):
    """Crowd Density & Occupancy Analytics parameters (Phase 16)"""
    enabled: bool = Field(default=True, description="Enable crowd density & occupancy monitoring")
    default_max_capacity: int = Field(default=8, ge=1, le=500, description="ডিফল্ট সর্বোচ্চ ধারণক্ষমতা (জন)")
    warning_ratio: float = Field(default=0.75, ge=0.1, le=1.0, description="সতর্কতা অনুপাত (যেমন 0.75 = ৭৫%)")
    critical_ratio: float = Field(default=1.25, ge=1.0, le=3.0, description="ক্রিটিক্যাল ওভারলোড অনুপাত")
    confirmation_seconds: float = Field(default=2.0, ge=0.0, le=30.0, description="অ্যালার্ট কনফার্ম হতে একটানা যত সেকেন্ড লাগবে")
    history_window_seconds: float = Field(default=300.0, ge=30.0, le=3600.0, description="রোলিং টাইমলাইন বাফার সময় (সেকেন্ড)")
    sample_interval_seconds: float = Field(default=1.0, ge=0.2, le=10.0, description="অকুপেন্সি হিস্টোরি স্যাম্পলিং ব্যবধান")
    cluster_distance_px: float = Field(default=110.0, ge=20.0, le=500.0, description="ঘন জটলা (Cluster) শনাক্তকরণ দূরত্ব (px)")
    min_cluster_size: int = Field(default=3, ge=2, le=50, description="জটলা হিসেবে গণ্য করতে ন্যূনতম মানুষ")

    model_config = _config("CROWD_")


class AlertSettings(BaseSettings):
    """Multi-Channel Alert Dispatcher parameters (Phase 17)"""
    enabled: bool = Field(default=True, description="Master switch for external alert dispatching")
    min_severity: str = Field(default="high", description="Minimum incident severity to dispatch: low, medium, high, critical")
    cooldown_seconds: float = Field(default=15.0, ge=0.0, le=3600.0, description="Per-channel/camera/event cooldown in seconds")
    max_retries: int = Field(default=2, ge=0, le=5, description="Max retries on transient network/SMTP errors")
    timeout_seconds: float = Field(default=8.0, ge=1.0, le=30.0, description="Network/SMTP timeout per attempt")

    # Generic Webhook
    webhook_enabled: bool = Field(default=False, description="Enable generic HTTP POST webhook")
    webhook_url: str = Field(default="", description="Target webhook URL")
    webhook_secret: str = Field(default="", description="Optional HMAC-SHA256 signing secret")

    # Slack Webhook
    slack_enabled: bool = Field(default=False, description="Enable Slack incoming webhook")
    slack_webhook_url: str = Field(default="", description="Slack webhook URL")

    # Telegram Bot API
    telegram_enabled: bool = Field(default=False, description="Enable Telegram Bot alerts")
    telegram_bot_token: str = Field(default="", description="Telegram Bot API Token")
    telegram_chat_id: str = Field(default="", description="Target Telegram Chat or Channel ID")

    # SMTP Email
    email_enabled: bool = Field(default=False, description="Enable SMTP email alerts")
    smtp_host: str = Field(default="", description="SMTP server hostname (e.g. smtp.gmail.com)")
    smtp_port: int = Field(default=587, ge=1, le=65535, description="SMTP server port")
    smtp_username: str = Field(default="", description="SMTP login username")
    smtp_password: str = Field(default="", description="SMTP password / app password")
    smtp_use_tls: bool = Field(default=True, description="Use STARTTLS encryption")
    email_from: str = Field(default="alerts@dekhbal.ai", description="Sender email address")
    email_recipients: list[str] = Field(default_factory=list, description="List of recipient emails")

    model_config = _config("ALERT_")


class SecuritySettings(BaseSettings):
    """Authentication, RBAC & Security Audit parameters (Phase 18)"""
    enforce_auth: bool = Field(
        default=False,
        description="True হলে প্রতিটি API রিকোয়েস্টে বৈধ JWT Bearer টোকেন বাধ্যতামূলক হবে",
    )
    secret_key: str = Field(
        default="campusshield-production-secret-key-2026-change-via-env",
        description="HS256 JWT signing secret",
    )
    token_expire_minutes: int = Field(default=480, ge=5, le=43200, description="JWT টোকেন মেয়াদ (মিনিট)")
    default_admin_username: str = Field(default="admin")
    default_admin_password: str = Field(default="Admin@123")
    default_operator_username: str = Field(default="operator")
    default_operator_password: str = Field(default="Operator@123")
    default_auditor_username: str = Field(default="auditor")
    default_auditor_password: str = Field(default="Auditor@123")
    default_viewer_username: str = Field(default="viewer")
    default_viewer_password: str = Field(default="Viewer@123")

    model_config = _config("SECURITY_")


class InactivitySettings(BaseSettings):
    """Prolonged Inactivity / Worker-Down detection parameters (Phase 20)"""
    enabled: bool = Field(default=True, description="Enable prolonged inactivity detection")
    movement_radius_px: float = Field(default=22.0, ge=5.0, le=150.0, description="Stationary radius in pixels")
    warning_seconds: float = Field(default=25.0, ge=3.0, le=600.0, description="Seconds motionless before HIGH alert")
    critical_seconds: float = Field(default=60.0, ge=5.0, le=1800.0, description="Seconds motionless before CRITICAL escalation")

    model_config = _config("INACTIVITY_")


class RetentionSettings(BaseSettings):
    """Storage Lifecycle & Privacy-by-Default Retention parameters (Phase 20)"""
    auto_cleanup_enabled: bool = Field(default=True, description="Enable scheduled/on-demand data retention cleanup")
    clips_max_age_days: int = Field(default=90, ge=1, le=3650, description="Incident clips retention in days")
    snapshots_max_age_days: int = Field(default=90, ge=1, le=3650, description="Incident snapshots retention in days")
    uploads_max_age_hours: int = Field(default=72, ge=1, le=8760, description="Uploaded raw video retention in hours")
    max_storage_mb: float = Field(default=2048.0, ge=50.0, le=1048576.0, description="Soft disk quota in MB")

    model_config = _config("RETENTION_")


class LoiteringSettings(BaseSettings):
    """Perimeter Loitering & Abnormal Dwell-Time parameters (Phase 21)"""
    enabled: bool = Field(default=True, description="Enable loitering / pacing detection")
    roam_radius_px: float = Field(default=150.0, ge=30.0, le=600.0, description="Anchor bounding radius in pixels")
    min_movement_px: float = Field(default=35.0, ge=5.0, le=500.0, description="Min cumulative movement to distinguish pacing from stillness")
    dwell_seconds: float = Field(default=30.0, ge=3.0, le=600.0, description="Seconds loitering before HIGH alert")
    critical_seconds: float = Field(default=75.0, ge=5.0, le=1800.0, description="Seconds loitering before CRITICAL escalation")

    model_config = _config("LOITERING_")


class PrivacySettings(BaseSettings):
    """GDPR / Privacy-by-Default Real-Time Video Redaction (Phase 21)"""
    mode: str = Field(default="off", description="Redaction mode: off, face_blur, pixelate_body")
    blur_strength: int = Field(default=35, ge=5, le=99, description="Odd Gaussian kernel size for face blur")
    pixel_block_size: int = Field(default=14, ge=4, le=48, description="Pixelation block size for body mosaic")
    exempt_active_incidents: bool = Field(
        default=False,
        description="True হলে সক্রিয় ইনসিডেন্টে যুক্ত ব্যক্তির মুখ পরিষ্কার দেখাবে",
    )

    model_config = _config("PRIVACY_")


class HeatmapSettings(BaseSettings):
    """Spatial Motion Heatmap Analytics parameters (Phase 22)"""
    grid_cols: int = Field(default=24, ge=8, le=64, description="Heatmap spatial grid columns")
    grid_rows: int = Field(default=18, ge=6, le=48, description="Heatmap spatial grid rows")
    decay_factor: float = Field(default=0.996, ge=0.80, le=1.0, description="Per-frame exponential decay for recency weighting")
    overlay_alpha: float = Field(default=0.40, ge=0.1, le=0.85, description="Live video JET colormap alpha blend")
    overlay_enabled: bool = Field(default=False, description="Default live heatmap overlay state")

    model_config = _config("HEATMAP_")


class CurfewSettings(BaseSettings):
    """After-Hours Curfew & Elevated Sensitivity Schedule (Phase 22)"""
    enabled: bool = Field(default=False, description="Enable automatic after-hours severity escalation")
    start_time: str = Field(default="22:00", description="Curfew start HH:MM (24h local time)")
    end_time: str = Field(default="06:00", description="Curfew end HH:MM (24h local time)")
    active_days: list[int] = Field(default_factory=lambda: [0, 1, 2, 3, 4, 5, 6], description="0=Mon..6=Sun")

    model_config = _config("CURFEW_")


class TripwireSettings(BaseSettings):
    """Virtual Directional Tripwire & Footfall Counter parameters (Phase 23)"""
    enabled: bool = Field(default=True, description="Enable directional tripwire counters & wrong-way alerts")
    wrong_way_severity: str = Field(default="high", description="Severity when one-way tripwire is breached")
    cooldown_seconds: float = Field(default=3.0, ge=0.5, le=60.0, description="Per-track tripwire debounce")

    model_config = _config("TRIPWIRE_")


class CustodySettings(BaseSettings):
    """Cryptographic Evidence Chain-of-Custody parameters (Phase 23)"""
    enabled: bool = Field(default=True, description="Automatically seal incident clips/snapshots with SHA-256 + HMAC")
    ledger_path: Path = Field(
        default=PROJECT_ROOT / "output" / "custody_ledger.json",
        description="Tamper-evident custody ledger JSON file path",
    )

    model_config = _config("CUSTODY_")


class SLASettings(BaseSettings):
    """Incident Response SLA Watchdog thresholds (Phase 24)"""
    enabled: bool = Field(default=True, description="Enable automatic SLA breach tracking")
    critical_ack_seconds: float = Field(default=60.0, ge=5.0, le=3600.0)
    high_ack_seconds: float = Field(default=180.0, ge=5.0, le=3600.0)
    medium_ack_seconds: float = Field(default=300.0, ge=10.0, le=7200.0)
    low_ack_seconds: float = Field(default=600.0, ge=10.0, le=14400.0)

    model_config = _config("SLA_")


class Settings(BaseSettings):
    """Root configuration — সব sub-settings একত্রিত"""
    project_name: str = "Dekhbal.ai"
    version: str = "0.1.0"
    log_level: str = Field(default="INFO", description="Logging level")

    # Sub-configs (default_factory → instance তৈরির সময় .env পড়বে)
    detection: DetectionSettings = Field(default_factory=DetectionSettings)
    video: VideoSettings = Field(default_factory=VideoSettings)
    tracking: TrackingSettings = Field(default_factory=TrackingSettings)
    fall: FallDetectionSettings = Field(default_factory=FallDetectionSettings)
    pose: PoseSettings = Field(default_factory=PoseSettings)
    zone: ZoneSettings = Field(default_factory=ZoneSettings)
    api: APISettings = Field(default_factory=APISettings)
    db: DatabaseSettings = Field(default_factory=DatabaseSettings)
    clip: ClipSettings = Field(default_factory=ClipSettings)
    llm: LLMSettings = Field(default_factory=LLMSettings)
    crowd: CrowdSettings = Field(default_factory=CrowdSettings)
    alert: AlertSettings = Field(default_factory=AlertSettings)
    security: SecuritySettings = Field(default_factory=SecuritySettings)
    inactivity: InactivitySettings = Field(default_factory=InactivitySettings)
    retention: RetentionSettings = Field(default_factory=RetentionSettings)
    loitering: LoiteringSettings = Field(default_factory=LoiteringSettings)
    privacy: PrivacySettings = Field(default_factory=PrivacySettings)
    heatmap: HeatmapSettings = Field(default_factory=HeatmapSettings)
    curfew: CurfewSettings = Field(default_factory=CurfewSettings)
    tripwire: TripwireSettings = Field(default_factory=TripwireSettings)
    custody: CustodySettings = Field(default_factory=CustodySettings)
    sla: SLASettings = Field(default_factory=SLASettings)

    # Paths
    models_dir: Path = Field(default=PROJECT_ROOT / "models", description="Model weights directory")
    output_dir: Path = Field(default=PROJECT_ROOT / "output", description="Output directory")

    model_config = _config()


# Singleton — পুরো app-এ একটাই instance ব্যবহার করবে
settings = Settings()
