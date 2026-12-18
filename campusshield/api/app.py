"""Dekhbal.ai — FastAPI Application & REST Endpoints with DB Persistence

Plan Part 8: PostgreSQL / SQLite Database Persistence
Plan Part 10: FastAPI Endpoints
Plan Part 14: Phase 8 & Phase 9
"""

from __future__ import annotations

import asyncio
import csv
import io
import json
import time
from contextlib import asynccontextmanager
from typing import Any, List, Optional

from pathlib import Path
from pydantic import BaseModel

from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
import cv2
import numpy as np
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from campusshield.alerts import AlertDeliveryResult, AlertDispatcher
from campusshield.api.schemas import (
    AlertChannelUpdate,
    AlertGlobalSettingsUpdate,
    AlertTestRequest,
    AnalyticsSummaryResponse,
    AssistantClearRequest,
    AssistantQueryRequest,
    CameraCreate,
    CameraCrowdConfigRequest,
    CameraResponse,
    CameraSourceUpdate,
    CrowdAnalyticsResponse,
    CurfewPolicyUpdate,
    EmergencyClearRequest,
    EmergencyDeclareRequest,
    EventResponse,
    HealthResponse,
    HeatmapOverlayUpdate,
    IncidentAckRequest,
    IncidentReportResponse,
    IncidentResponse,
    IncidentStatusUpdate,
    LoginRequest,
    MusterUpdateRequest,
    PrivacyConfigUpdate,
    RetentionPolicyUpdate,
    SecurityPolicyUpdate,
    TripwireCreateRequest,
    UserCreateRequest,
    UserUpdateRequest,
    ZoneCreate,
    ZoneResponse,
)
from campusshield.api.worker import VideoPipelineWorker
from campusshield.assistant import DekhbalRAG
from campusshield.reports.briefing import generate_shift_briefing
from campusshield.reports.generator import report_generator
from campusshield.reports.schema import IncidentReport
from campusshield.storage.retention import RetentionManager
from campusshield.config.settings import settings
from campusshield.database.connection import (
    async_session_maker,
    close_db,
    get_db,
    init_db,
)
from campusshield.database.repository import (
    AlertAuditRepository,
    AlertChannelConfigRepository,
    AlertRepository,
    CameraRepository,
    EventRepository,
    IncidentRepository,
    SecurityAuditRepository,
    UserRepository,
    ZoneRepository,
)
from campusshield.events.incident import Incident
from campusshield.security import (
    ROLE_PERMISSIONS,
    AuthenticatedUser,
    Role,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)

# গ্লোবাল ভিডিও পাইপলাইন ওয়ার্কার, অ্যালার্ট ডিসপ্যাচার ও সিকিউরিটি পলিসি
worker = VideoPipelineWorker()
alert_dispatcher = AlertDispatcher()
retention_manager = RetentionManager()
assistant_rag = DekhbalRAG()
security_policy: dict[str, Any] = {
    "enforce_auth": settings.security.enforce_auth,
}


def _extract_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "127.0.0.1"


async def _audit_action(
    user: AuthenticatedUser,
    action: str,
    resource_type: str = "system",
    resource_id: str | None = None,
    status: str = "SUCCESS",
    ip_address: str = "127.0.0.1",
    details: dict[str, Any] | None = None,
) -> None:
    try:
        async with async_session_maker() as session:
            await SecurityAuditRepository.log_event(
                session=session,
                actor_username=user.username,
                actor_role=user.role,
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                status=status,
                ip_address=ip_address,
                details=details,
            )
    except Exception as exc:
        logger.debug(f"Security audit write warning: {exc}")


async def get_current_user(request: Request) -> AuthenticatedUser:
    """Bearer JWT টোকেন যাচাই করো; enforce_auth=False হলে ডেভ ফলব্যাক ব্যবহার করো।"""
    auth_header = request.headers.get("authorization") or ""
    token: str | None = None
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
    elif request.query_params.get("token"):
        token = request.query_params.get("token", "").strip()

    if token:
        try:
            payload = decode_access_token(token)
        except ValueError as exc:
            raise HTTPException(status_code=401, detail=str(exc))

        return AuthenticatedUser(
            user_id=str(payload.get("sub", "")),
            username=str(payload.get("username", "unknown")),
            full_name=str(payload.get("full_name", "")),
            role=str(payload.get("role", "viewer")),
            is_authenticated=True,
        )

    if security_policy.get("enforce_auth"):
        raise HTTPException(status_code=401, detail="Authentication required (Valid Bearer token missing)")

    return AuthenticatedUser(
        user_id="dev_local",
        username="dev-admin",
        full_name="Local Dev Admin",
        role=Role.ADMIN.value,
        is_authenticated=False,
    )


def require_permission(permission: str):
    """নির্দিষ্ট RBAC পারমিশন যাচাইকারী FastAPI ডিপেন্ডেন্সি"""
    async def _checker(
        request: Request,
        user: AuthenticatedUser = Depends(get_current_user),
    ) -> AuthenticatedUser:
        if not user.has_permission(permission):
            await _audit_action(
                user=user,
                action="PERMISSION_DENIED",
                resource_type="endpoint",
                resource_id=request.url.path,
                status="DENIED",
                ip_address=_extract_client_ip(request),
                details={"required_permission": permission, "method": request.method},
            )
            raise HTTPException(
                status_code=403,
                detail=f"অনুমতি নেই (Forbidden): '{user.role}' রোলের জন্য '{permission}' পারমিশন অনুমোদিত নয়।",
            )
        return user
    return _checker

# কানেক্টেড ওয়েবসকেট ক্লায়েন্টদের সেট
active_websockets: set[WebSocket] = set()
server_loop: Optional[asyncio.AbstractEventLoop] = None


async def _async_ws_broadcast(msg: dict[str, Any]) -> None:
    for ws in list(active_websockets):
        try:
            await ws.send_json(msg)
        except Exception:
            pass


def _incident_ws_broadcaster(incident: Incident) -> None:
    """নতুন ইনসিডেন্ট তৈরি হলে ওয়েবসকেটের মাধ্যমে ব্রডকাস্ট করো"""
    if not active_websockets:
        return
    msg = {
        "type": "NEW_INCIDENT",
        "data": incident.to_dict(),
    }
    global server_loop
    if server_loop and server_loop.is_running():
        asyncio.run_coroutine_threadsafe(_async_ws_broadcast(msg), server_loop)


async def _async_persist_alert_delivery(result: AlertDeliveryResult) -> None:
    """ডেলিভারি অডিট লগ ডাটাবেজে সংরক্ষণ ও ওয়েবসকেটে ব্রডকাস্ট করো (Phase 17)"""
    try:
        async with async_session_maker() as session:
            await AlertAuditRepository.create(
                session=session,
                delivery_id=result.delivery_id,
                incident_id=result.incident_id,
                camera_id=result.camera_id,
                event_type=result.event_type,
                severity=result.severity,
                channel=result.channel,
                status=result.status.value,
                recipient=result.recipient,
                attempts=result.attempts,
                latency_ms=result.latency_ms,
                http_status=result.http_status,
                error_message=result.error_message,
                summary=result.summary,
                is_test=result.is_test,
            )
    except Exception as e:
        logger.warning(f"Alert audit DB save warning: {e}")

    if active_websockets:
        await _async_ws_broadcast({"type": "ALERT_DISPATCHED", "data": result.to_dict()})


alert_dispatcher.register_audit_callback(_async_persist_alert_delivery)


async def _async_persist_incident(incident: Incident) -> None:
    """ডাটাবেজে ইনসিডেন্ট, অ্যালার্ট সংরক্ষণ ও এক্সটার্নাল অ্যালার্ট ডিসপ্যাচ করো (Phase 9, 11 & 17)"""
    ai_sum = ""
    cid = getattr(incident, "camera_id", worker.camera_id)
    try:
        async with async_session_maker() as session:
            ai_sum = worker._generate_ai_summary(incident)
            await IncidentRepository.save_or_update(
                session=session,
                incident=incident,
                camera_id=cid,
                ai_summary=ai_sum,
            )
            # অ্যালার্ট রেকর্ড সেভ
            await AlertRepository.create(
                session=session,
                incident_id=incident.incident_id,
                channel="dashboard",
            )
            logger.info(f"✓ ইনসিডেন্ট #{incident.incident_id} ডাটাবেজে পারসিস্ট হয়েছে (Clip: {incident.clip_reference})")
    except Exception as e:
        logger.error(f"ডাটাবেজে ইনসিডেন্ট পারসিস্ট করতে ত্রুটি: {e}", exc_info=True)

    # Phase 17: নন-ব্লকিং এক্সটার্নাল মাল্টি-চ্যানেল অ্যালার্ট ডিসপ্যাচ
    try:
        cam_info = worker.get_camera(cid)
        cname = cam_info["name"] if cam_info else f"Camera {cid}"
        await alert_dispatcher.dispatch_incident(
            incident=incident,
            camera_name=cname,
            ai_summary=ai_sum,
        )
    except Exception as disp_err:
        logger.error(f"External alert dispatch error: {disp_err}")


def _incident_db_persister(incident: Incident) -> None:
    """ওয়ার্কারের কলব্যাক থেকে ডাটাবেজে সেভ করার কাজ শিডিউল করো"""
    global server_loop
    if server_loop and server_loop.is_running():
        asyncio.run_coroutine_threadsafe(_async_persist_incident(incident), server_loop)
    else:
        try:
            asyncio.run(_async_persist_incident(incident))
        except Exception as e:
            logger.error(f"Sync fallback incident persist error: {e}")


worker.register_incident_callback(_incident_ws_broadcaster)
worker.register_incident_callback(_incident_db_persister)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """অ্যাপ্লিকেশন লাইফস্প্যান — সার্ভার চালু হলে DB ইনিশিয়ালাইজ ও ওয়ার্কার শুরু"""
    global server_loop
    server_loop = asyncio.get_running_loop()
    logger.info("FastAPI ব্যাকএন্ড সার্ভার চালু হচ্ছে...")

    # ১. ডাটাবেজ টেবিল সিনক্রোনাইজেশন ও সিডিং (Phase 9)
    await init_db()
    try:
        async with async_session_maker() as session:
            # ডিফল্ট ক্যামেরা সিড
            for cam in worker.get_cameras():
                await CameraRepository.create_or_update(
                    session=session,
                    camera_id=cam["id"],
                    name=cam["name"],
                    source_type=cam["source_type"],
                    source_uri=cam["source_uri"],
                    is_active=cam["is_active"],
                )
            # ডিফল্ট জোন সিড
            existing_zones = await ZoneRepository.get_all(session)
            if not existing_zones:
                for z in worker.get_zones():
                    await ZoneRepository.create(
                        session=session,
                        zone_id=z["zone_id"],
                        name=z["name"],
                        polygon=z["polygon"],
                        zone_type=z["zone_type"],
                        severity=z["severity"],
                        camera_id=worker.camera_id,
                    )
            # Phase 17 & 18: ডাটাবেজে সংরক্ষিত অ্যালার্ট ও সিকিউরিটি পলিসি রিস্টোর
            saved_alert_cfgs = await AlertChannelConfigRepository.get_all(session)
            for ac in saved_alert_cfgs:
                cfg_data = dict(ac.config_json or {})
                if ac.channel == "_global":
                    alert_dispatcher.update_global_settings(
                        enabled=ac.enabled,
                        min_severity=cfg_data.get("min_severity"),
                        cooldown_seconds=cfg_data.get("cooldown_seconds"),
                    )
                elif ac.channel == "_security":
                    security_policy["enforce_auth"] = bool(ac.enabled)
                elif ac.channel == "_retention":
                    retention_manager.update_policy(
                        auto_cleanup_enabled=ac.enabled,
                        clips_max_age_days=cfg_data.get("clips_max_age_days"),
                        snapshots_max_age_days=cfg_data.get("snapshots_max_age_days"),
                        uploads_max_age_hours=cfg_data.get("uploads_max_age_hours"),
                        max_storage_mb=cfg_data.get("max_storage_mb"),
                    )
                elif ac.channel == "_privacy":
                    try:
                        worker.privacy_shield.update_config(
                            mode=cfg_data.get("mode", "off"),
                            blur_strength=cfg_data.get("blur_strength"),
                            pixel_block_size=cfg_data.get("pixel_block_size"),
                            exempt_active_incidents=cfg_data.get("exempt_active_incidents"),
                        )
                    except ValueError:
                        pass
                elif ac.channel == "_curfew":
                    try:
                        worker.curfew_manager.update_config(
                            enabled=ac.enabled,
                            start_time=cfg_data.get("start_time"),
                            end_time=cfg_data.get("end_time"),
                            active_days=cfg_data.get("active_days"),
                        )
                    except ValueError:
                        pass
                elif ac.channel == "_emergency" and ac.enabled:
                    try:
                        worker.declare_emergency(
                            mode=cfg_data.get("mode", "LOCKDOWN"),
                            reason=cfg_data.get("reason", "Restored active emergency"),
                            declared_by=cfg_data.get("declared_by", "system"),
                        )
                    except ValueError:
                        pass
                elif alert_dispatcher.get_provider(ac.channel):
                    cfg_data["enabled"] = ac.enabled
                    alert_dispatcher.update_channel_config(ac.channel, cfg_data)

            # Phase 18: ডিফল্ট RBAC ব্যবহারকারী সিডিং (Admin, Operator, Auditor, Viewer)
            seeded_users = await UserRepository.seed_default_users(
                session=session,
                defaults=[
                    (
                        settings.security.default_admin_username,
                        "Dekhbal.ai System Admin",
                        Role.ADMIN.value,
                        hash_password(settings.security.default_admin_password),
                    ),
                    (
                        settings.security.default_operator_username,
                        "Control Room Security Operator",
                        Role.OPERATOR.value,
                        hash_password(settings.security.default_operator_password),
                    ),
                    (
                        settings.security.default_auditor_username,
                        "Safety Compliance Auditor",
                        Role.AUDITOR.value,
                        hash_password(settings.security.default_auditor_password),
                    ),
                    (
                        settings.security.default_viewer_username,
                        "Read-Only Stakeholder Viewer",
                        Role.VIEWER.value,
                        hash_password(settings.security.default_viewer_password),
                    ),
                ],
            )
            if seeded_users:
                logger.info(f"✓ {seeded_users}টি ডিফল্ট RBAC ব্যবহারকারী ডাটাবেজে সিড হয়েছে")
            logger.info("ডাটাবেজ সিডিং সম্পন্ন ✅")
    except Exception as e:
        logger.error(f"ডাটাবেজ সিডিং ত্রুটি: {e}")

    # ২. ওয়ার্কার শুরু
    worker.start()
    yield

    # ৩. বন্ধের সময় ক্লিনআপ
    logger.info("FastAPI ব্যাকএন্ড সার্ভার বন্ধ হচ্ছে...")
    worker.stop()
    await close_db()


app = FastAPI(
    title=settings.project_name,
    version=settings.version,
    description="Dekhbal.ai — AI-Powered Video Intelligence & Safety Platform API",
    lifespan=lifespan,
)

# CORS Middleware (Plan Part 10)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.api.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 1. Health & Status
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@app.get("/health", response_model=HealthResponse, tags=["System"])
async def get_health():
    """সিস্টেম স্বাস্থ্য, ফ্রেম রেট ও এআই ওয়ার্কার মেট্রিক্স"""
    return worker.get_health()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 2. Camera Management (Plan Part 10 & Phase 9 DB)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@app.get("/cameras", response_model=List[CameraResponse], tags=["Cameras"])
async def get_cameras(
    user: AuthenticatedUser = Depends(require_permission("monitoring:read")),
    session: AsyncSession = Depends(get_db),
):
    """সব কনফিগার করা ক্যামেরা তালিকা (ডাটাবেজ থেকে — পরিবর্তন হলে কেবল তখনই DB আপডেট)"""
    cams = await CameraRepository.get_all(session)
    db_map = {c.id: c for c in cams}
    needs_reload = False

    for w_cam in worker.get_cameras():
        existing = db_map.get(w_cam["id"])
        if (
            existing is None
            or existing.name != w_cam["name"]
            or existing.source_type != w_cam["source_type"]
            or existing.source_uri != w_cam["source_uri"]
            or existing.is_active != w_cam["is_active"]
        ):
            await CameraRepository.create_or_update(
                session=session,
                camera_id=w_cam["id"],
                name=w_cam["name"],
                source_type=w_cam["source_type"],
                source_uri=w_cam["source_uri"],
                is_active=w_cam["is_active"],
            )
            needs_reload = True

    if needs_reload:
        cams = await CameraRepository.get_all(session)
    return [c.to_dict() for c in cams]


@app.get("/api/cameras/health", tags=["Cameras"])
async def get_cameras_health(
    stall_threshold: float = Query(10.0, ge=2.0, le=120.0),
    user: AuthenticatedUser = Depends(require_permission("monitoring:read")),
):
    """সকল ক্যামেরার হেলথ ওয়াচডগ, FPS, রেজোলিউশন এবং রিকানেক্ট মেট্রিক্স (Phase 19)"""
    return worker.get_camera_fleet_health(stall_threshold_sec=stall_threshold)


@app.get("/api/cameras/{camera_id}/snapshot", tags=["Cameras"])
async def get_camera_snapshot(
    camera_id: str,
    user: AuthenticatedUser = Depends(require_permission("monitoring:read")),
):
    """ভিজ্যুয়াল জোন এডিটরের জন্য ক্যামেরার পরিষ্কার স্ন্যাপশট JPEG (Phase 19)"""
    try:
        jpeg_bytes, (w, h) = worker.get_latest_raw_snapshot(camera_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    if not jpeg_bytes:
        jpeg_bytes = _generate_placeholder_frame(camera_id, "Waiting for live camera frame...")
        w, h = 640, 480

    return Response(
        content=jpeg_bytes,
        media_type="image/jpeg",
        headers={
            "X-Frame-Width": str(w),
            "X-Frame-Height": str(h),
            "Cache-Control": "no-store, no-cache, must-revalidate",
        },
    )


@app.post("/api/cameras/{camera_id}/restart", tags=["Cameras"])
async def restart_camera_pipeline(
    camera_id: str,
    request: Request,
    user: AuthenticatedUser = Depends(require_permission("cameras:write")),
):
    """আটকে যাওয়া বা অফলাইন ক্যামেরা স্ট্রিম রিস্টার্ট করো (Phase 19)"""
    try:
        health_detail = await asyncio.to_thread(worker.restart_camera, camera_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    await _audit_action(
        user, "CAMERA_RESTARTED", "camera", camera_id, ip_address=_extract_client_ip(request),
    )
    return {
        "status": "success",
        "message": f"Camera '{camera_id}' পুনরায় চালু করা হয়েছে ✅",
        "camera": health_detail,
    }


@app.get("/cameras/{camera_id}", response_model=CameraResponse, tags=["Cameras"])
async def get_camera_detail(camera_id: str, session: AsyncSession = Depends(get_db)):
    """নির্দিষ্ট ক্যামেরার তথ্য"""
    cam = await CameraRepository.get_by_id(session, camera_id)
    if not cam:
        worker_cam = worker.get_camera(camera_id)
        if not worker_cam:
            raise HTTPException(status_code=404, detail=f"Camera '{camera_id}' পাওয়া যায়নি")
        return worker_cam
    return cam.to_dict()


@app.post("/cameras", response_model=CameraResponse, status_code=201, tags=["Cameras"])
async def create_camera(
    payload: CameraCreate,
    request: Request,
    user: AuthenticatedUser = Depends(require_permission("cameras:write")),
    session: AsyncSession = Depends(get_db),
):
    """নতুন ক্যামেরা যুক্ত করো এবং সমান্তরালে লাইভ প্রসেসিং শুরু করো (Phase 14)"""
    cid = payload.id or f"cam_{int(time.time())}"
    pipeline = worker.add_camera(
        camera_id=cid,
        name=payload.name,
        source_uri=payload.source_uri,
        source_type=payload.source_type,
        auto_start=payload.is_active,
    )
    db_cam = await CameraRepository.create_or_update(
        session=session,
        camera_id=cid,
        name=payload.name,
        source_type=payload.source_type,
        source_uri=payload.source_uri,
        is_active=payload.is_active,
    )
    await _audit_action(
        user, "CAMERA_CREATED", "camera", cid, ip_address=_extract_client_ip(request),
        details={"name": payload.name, "source_type": payload.source_type},
    )
    return db_cam.to_dict()


@app.delete("/cameras/{camera_id}", tags=["Cameras"])
async def delete_camera(
    camera_id: str,
    request: Request,
    user: AuthenticatedUser = Depends(require_permission("cameras:write")),
    session: AsyncSession = Depends(get_db),
):
    """ক্যামেরা পাইপলাইন বন্ধ ও অপসারণ করো (Phase 14)"""
    worker.remove_camera(camera_id)
    await CameraRepository.delete(session, camera_id)
    await _audit_action(user, "CAMERA_DELETED", "camera", camera_id, ip_address=_extract_client_ip(request))
    return {"status": "success", "message": f"Camera '{camera_id}' সরানো হয়েছে"}


@app.post("/cameras/{camera_id}/source", response_model=CameraResponse, tags=["Cameras"])
@app.post("/api/cameras/{camera_id}/change-source", response_model=CameraResponse, tags=["Cameras"])
async def update_camera_source(
    camera_id: str,
    payload: CameraSourceUpdate,
    request: Request,
    user: AuthenticatedUser = Depends(require_permission("cameras:write")),
    session: AsyncSession = Depends(get_db),
):
    """ক্যামেরার লাইভ ভিডিও সোর্স পরিবর্তন করো (ভিডিও ফাইল, মোবাইল ক্যামেরা, বা সিসিটিভি)"""
    stype = payload.source_type
    suri = payload.source_uri.strip()
    if not stype:
        if suri.isdigit():
            stype = "webcam"
        elif suri.startswith("rtsp://") or suri.startswith("rtmp://"):
            stype = "rtsp"
        elif suri.startswith("http://") or suri.startswith("https://"):
            stype = "stream"
        else:
            stype = "mp4"

    try:
        updated_status = await asyncio.to_thread(
            worker.update_camera_source,
            camera_id=camera_id,
            source_uri=suri,
            source_type=stype,
            name=payload.name,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    db_cam = await CameraRepository.create_or_update(
        session=session,
        camera_id=camera_id,
        name=payload.name or updated_status["name"],
        source_type=stype,
        source_uri=suri,
        is_active=True,
    )
    return db_cam.to_dict()


@app.post("/cameras/{camera_id}/upload-video", tags=["Cameras"])
@app.post("/api/cameras/{camera_id}/upload-video", tags=["Cameras"])
async def upload_camera_video(
    camera_id: str,
    file: UploadFile = File(...),
    user: AuthenticatedUser = Depends(require_permission("cameras:write")),
    session: AsyncSession = Depends(get_db),
):
    """ফ্রন্টএন্ড থেকে সরাসরি ভিডিও ফাইল আপলোড করে নির্বাচিত ক্যামেরায় এআই অ্যানালাইসিস শুরু করো"""
    upload_dir = Path("output") / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)

    safe_name = f"{int(time.time())}_{file.filename.replace(' ', '_')}"
    target_path = upload_dir / safe_name

    contents = await file.read()
    with open(target_path, "wb") as f:
        f.write(contents)

    logger.info(f"ভিডিও আপলোড সম্পন্ন: {target_path} ({len(contents)} bytes)")

    cname = f"Upload: {file.filename}"
    try:
        worker.update_camera_source(
            camera_id=camera_id,
            source_uri=str(target_path),
            source_type="mp4",
            name=cname,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    db_cam = await CameraRepository.create_or_update(
        session=session,
        camera_id=camera_id,
        name=cname,
        source_type="mp4",
        source_uri=str(target_path),
        is_active=True,
    )

    return {
        "status": "success",
        "message": f"ভিডিও '{file.filename}' সফলভাবে আপলোড ও সংযুক্ত হয়েছে",
        "camera": db_cam.to_dict(),
    }


@app.get("/api/available-sources", tags=["Cameras"])
async def get_available_sources():
    """ইউজারের জন্য সহজে সিলেক্ট করার উপযোগী ডেমো ও টেমপ্লেট সোর্স তালিকা"""
    benchmarks = []
    bench_dir = Path("output") / "benchmarks"
    if (Path("output") / "sample_test.mp4").exists():
        benchmarks.append({
            "name": "Main Campus Walkway / Intrusion",
            "uri": "output/sample_test.mp4",
            "type": "mp4",
            "description": "মাল্টি-পার্সন ট্র্যাকিং ও রেস্ট্রিক্টেড জোন টেস্ট",
        })
    if (bench_dir / "zone_intrusion.mp4").exists():
        benchmarks.append({
            "name": "Chemical Lab Zone Intrusion",
            "uri": str(bench_dir / "zone_intrusion.mp4"),
            "type": "mp4",
            "description": "সংরক্ষিত জোনে অনধিকার প্রবেশ ও অ্যালার্ট",
        })
    if (bench_dir / "fall_forward.mp4").exists():
        benchmarks.append({
            "name": "Person Fall Forward Accident",
            "uri": str(bench_dir / "fall_forward.mp4"),
            "type": "mp4",
            "description": "পড়ে যাওয়া শনাক্তকরণ ও BlazePose অ্যানালাইসিস",
        })

    # আপলোড ফোল্ডারের ফাইলসমূহ
    uploads_dir = Path("output") / "uploads"
    if uploads_dir.exists():
        for f in uploads_dir.glob("*.mp4"):
            benchmarks.append({
                "name": f"Uploaded: {f.name}",
                "uri": str(f),
                "type": "mp4",
                "description": "ব্যবহারকারীর পূর্বে আপলোডকৃত ভিডিও",
            })

    return {
        "benchmarks": benchmarks,
        "webcam_options": [
            {"name": "Default Built-in Webcam", "uri": "0", "type": "webcam"},
            {"name": "Secondary / USB Webcam", "uri": "1", "type": "webcam"},
        ],
        "templates": {
            "mobile": "http://192.168.1.15:8080/video",
            "cctv": "rtsp://admin:password@192.168.1.100:554/stream1",
        }
    }


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 3. Polygon Zones (Plan Part 10 & Phase 9 DB)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@app.get("/zones", response_model=List[ZoneResponse], tags=["Zones"])
async def get_zones(session: AsyncSession = Depends(get_db)):
    """সকল সক্রিয় রেস্ট্রিক্টেড ও মনিটরিং জোনের তালিকা (ডাটাবেজ থেকে)"""
    zones = await ZoneRepository.get_all(session)
    if not zones:
        return worker.get_zones()
    return [
        {
            "zone_id": z.id,
            "name": z.name,
            "polygon": z.polygon,
            "zone_type": z.zone_type,
            "severity": z.severity,
            "debounce_frames": settings.zone.debounce_frames,
        }
        for z in zones
    ]


@app.post("/zones", response_model=ZoneResponse, status_code=201, tags=["Zones"])
async def create_zone(
    payload: ZoneCreate,
    user: AuthenticatedUser = Depends(require_permission("zones:write")),
    session: AsyncSession = Depends(get_db),
):
    """নতুন রেস্ট্রিক্টেড জোন তৈরি ও ডাটাবেজে পারসিস্ট করো"""
    if len(payload.polygon) < 3:
        raise HTTPException(status_code=400, detail="জোনে ন্যূনতম ৩টি শীর্ষবিন্দু (points) থাকতে হবে")

    new_zone = worker.add_zone(payload.model_dump())
    db_zone = await ZoneRepository.create(
        session=session,
        zone_id=new_zone["zone_id"],
        name=new_zone["name"],
        polygon=new_zone["polygon"],
        zone_type=new_zone["zone_type"],
        severity=new_zone["severity"],
        camera_id=worker.camera_id,
    )
    return {
        "zone_id": db_zone.id,
        "name": db_zone.name,
        "polygon": db_zone.polygon,
        "zone_type": db_zone.zone_type,
        "severity": db_zone.severity,
        "debounce_frames": settings.zone.debounce_frames,
    }


class CameraZoneConfigRequest(BaseModel):
    is_active: bool = True
    zone_preset: str = "none"  # "none", "bottom_bay", "chemical_bay", "left_corridor", "right_security", "custom"
    name: Optional[str] = None
    polygon: Optional[list[list[int]]] = None
    zone_type: str = "restricted"
    severity: str = "high"


ZONE_PRESETS = {
    "bottom_bay": {
        "name": "Bus Lane / Restricted Bay",
        "polygon": [[150, 320], [520, 320], [520, 480], [150, 480]],
        "zone_type": "restricted",
        "severity": "high",
    },
    "chemical_bay": {
        "name": "Hazardous Chemical Storage",
        "polygon": [[200, 200], [450, 200], [450, 400], [200, 400]],
        "zone_type": "restricted",
        "severity": "critical",
    },
    "left_corridor": {
        "name": "Left Gate / Corridor Entry",
        "polygon": [[0, 100], [240, 100], [240, 480], [0, 480]],
        "zone_type": "restricted",
        "severity": "high",
    },
    "right_security": {
        "name": "Right Perimeter Security Zone",
        "polygon": [[400, 100], [640, 100], [640, 480], [400, 480]],
        "zone_type": "restricted",
        "severity": "high",
    },
}


@app.get("/api/cameras/{camera_id}/zones", tags=["Zones"])
async def get_camera_zones(camera_id: str):
    """নির্দিষ্ট ক্যামেরার বর্তমান রেস্ট্রিক্টেড জোনসমূহ রিটার্ন করো"""
    zones = worker.get_zones(camera_id=camera_id)
    return {
        "camera_id": camera_id,
        "is_zone_active": len(zones) > 0,
        "zones_count": len(zones),
        "zones": zones,
    }


@app.post("/api/cameras/{camera_id}/zones", tags=["Zones"])
async def configure_camera_zone(
    camera_id: str,
    payload: CameraZoneConfigRequest,
    request: Request,
    user: AuthenticatedUser = Depends(require_permission("zones:write")),
    session: AsyncSession = Depends(get_db),
):
    """এডমিন কর্তৃক ক্যামেরার রেস্ট্রিক্টেড জোন সক্রিয়/নিষ্ক্রিয় ও সিলেক্ট করো"""
    await _audit_action(
        user, "ZONE_CONFIGURED", "zone", camera_id, ip_address=_extract_client_ip(request),
        details={"is_active": payload.is_active, "zone_preset": payload.zone_preset},
    )
    if not payload.is_active or payload.zone_preset == "none":
        worker.clear_camera_zones(camera_id)
        return {
            "status": "success",
            "message": f"Camera '{camera_id}'-এ রেস্ট্রিক্টেড জোন নিষ্ক্রিয় করা হয়েছে (স্বাভাবিক মনিটরিং)",
            "is_zone_active": False,
            "zones": [],
        }

    preset = ZONE_PRESETS.get(payload.zone_preset)
    if preset:
        polygon = preset["polygon"]
        name = payload.name or preset["name"]
        zone_type = preset["zone_type"]
        severity = preset["severity"]
    elif payload.polygon and len(payload.polygon) >= 3:
        polygon = payload.polygon
        name = payload.name or "Custom Restricted Area"
        zone_type = payload.zone_type
        severity = payload.severity
    else:
        worker.clear_camera_zones(camera_id)
        return {
            "status": "success",
            "message": "কোনো বৈধ জোন সীমানা না থাকায় রেস্ট্রিক্টেড জোন বন্ধ রাখা হয়েছে",
            "is_zone_active": False,
            "zones": [],
        }

    zone_data = [{
        "zone_id": f"zone_{camera_id}_admin",
        "name": name,
        "polygon": polygon,
        "zone_type": zone_type,
        "severity": severity,
        "is_active": True,
    }]

    saved = worker.set_camera_zones(camera_id, zone_data)
    try:
        await ZoneRepository.create_or_update(
            session=session,
            zone_id=f"zone_{camera_id}_admin",
            name=name,
            polygon=polygon,
            zone_type=zone_type,
            severity=severity,
            camera_id=camera_id,
        )
    except Exception as e:
        logger.warning(f"DB zone save warning: {e}")

    return {
        "status": "success",
        "message": f"Camera '{camera_id}'-এ রেস্ট্রিক্টেড জোন '{name}' সফলভাবে সক্রিয় করা হয়েছে ✅",
        "is_zone_active": True,
        "zones": saved,
    }


@app.delete("/api/cameras/{camera_id}/zones", tags=["Zones"])
async def delete_camera_zones(
    camera_id: str,
    user: AuthenticatedUser = Depends(require_permission("zones:write")),
):
    """ক্যামেরার সব জোন মুছে স্বাভাবিক ক্যামেরায় ফিরিয়ে আনো"""
    worker.clear_camera_zones(camera_id)
    return {
        "status": "success",
        "message": f"Camera '{camera_id}'-এর রেস্ট্রিক্টেড জোন অপসারণ করা হয়েছে",
        "is_zone_active": False,
        "zones": [],
    }


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 4. Raw Events (Plan Part 10)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@app.get("/events", response_model=List[EventResponse], tags=["Events"])
async def get_events(
    limit: int = Query(50, ge=1, le=500),
    type: Optional[str] = Query(None, description="Event type filter"),
):
    """সাম্প্রতিক কাঁচা ইভেন্ট হিস্টোরি"""
    return worker.get_events(limit=limit, event_type=type)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 5. Incidents (Plan Part 7, 8, 10 & Phase 9 DB)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@app.get("/incidents", response_model=List[IncidentResponse], tags=["Incidents"])
async def get_incidents(
    status: Optional[str] = Query(None, description="Filter by status: OPEN, IN_PROGRESS, RESOLVED"),
    user: AuthenticatedUser = Depends(require_permission("incidents:read")),
    session: AsyncSession = Depends(get_db),
):
    """সকল ইনসিডেন্টের তালিকা (ডাটাবেজ থেকে স্থায়ী সংরক্ষণ)"""
    incs = await IncidentRepository.get_all(session, status=status)
    if not incs:
        return worker.get_incidents(status=status)
    return [i.to_dict() for i in incs]


@app.get("/incidents/{incident_id}", response_model=IncidentResponse, tags=["Incidents"])
async def get_incident_detail(incident_id: str, session: AsyncSession = Depends(get_db)):
    """নির্দিষ্ট ইনসিডেন্টের বিস্তারিত প্রমাণ, এআই সামারি ও টাইমলাইন"""
    inc = await IncidentRepository.get_by_id(session, incident_id)
    if not inc:
        worker_inc = worker.get_incident(incident_id)
        if not worker_inc:
            raise HTTPException(status_code=404, detail=f"Incident '{incident_id}' পাওয়া যায়নি")
        return worker_inc
    return inc.to_dict()


@app.patch("/incidents/{incident_id}", response_model=IncidentResponse, tags=["Incidents"])
async def update_incident_status(
    incident_id: str,
    payload: IncidentStatusUpdate,
    request: Request,
    user: AuthenticatedUser = Depends(require_permission("incidents:write")),
    session: AsyncSession = Depends(get_db),
):
    """ইনসিডেন্ট স্ট্যাটাস আপডেট করো (ডাটাবেজে এবং মেমরিতে)"""
    worker.update_incident_status(incident_id, payload.status)
    updated = await IncidentRepository.update_status(session, incident_id, payload.status)
    await _audit_action(
        user, "INCIDENT_STATUS_UPDATE", "incident", incident_id, ip_address=_extract_client_ip(request),
        details={"new_status": payload.status},
    )
    if not updated:
        # মেমরি থেকে চেক
        worker_inc = worker.get_incident(incident_id)
        if worker_inc:
            return worker_inc
        raise HTTPException(status_code=404, detail=f"Incident '{incident_id}' পাওয়া যায়নি")
    return updated.to_dict()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 5.1 AI Incident Reports (Phase 15)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@app.get("/incidents/{incident_id}/report", response_model=IncidentReportResponse, tags=["Incidents"])
async def get_incident_report(incident_id: str, session: AsyncSession = Depends(get_db)):
    """নির্দিষ্ট ইনসিডেন্টের জন্য বিস্তারিত AI অডিট ও ইনভেস্টিগেশন রিপোর্ট (Phase 15)"""
    # ১. ওয়ার্কার মেমরি বা ক্যাশ থেকে খোঁজা
    rep = worker.get_incident_report(incident_id)
    if rep:
        return rep.to_dict()

    # ২. ডাটাবেজ থেকে খোঁজা
    db_inc = await IncidentRepository.get_by_id(session, incident_id)
    if not db_inc:
        raise HTTPException(status_code=404, detail=f"ইনসিডেন্ট '{incident_id}' পাওয়া যায়নি")

    # ৩. ডাটাবেজের metadata_json-এ আগে থেকে সংরক্ষিত রিপোর্ট থাকলে রিটার্ন করো
    meta = dict(db_inc.metadata_json or {})
    if "ai_report" in meta:
        return meta["ai_report"]

    # ৪. অন্যথায় অন-দ্য-ফ্লাই তৈরি করো
    dom_inc = Incident(
        incident_id=db_inc.id,
        event_type=db_inc.event_type,
        rule_name=db_inc.rule_name,
        severity=db_inc.severity,
        track_id=db_inc.track_id,
        start_time=db_inc.opened_at.timestamp() if db_inc.opened_at else time.time(),
        confidence=db_inc.max_confidence,
        clip_reference=db_inc.clip_reference,
        snapshot_path=db_inc.snapshot_path,
        metadata=meta,
    )
    dom_inc.camera_id = db_inc.camera_id or worker.default_camera_id
    cam_info = worker.get_camera(dom_inc.camera_id)
    cname = cam_info["name"] if cam_info else f"Camera {dom_inc.camera_id}"
    new_rep = report_generator.generate(dom_inc, camera_name=cname)

    # ডাটাবেজে আপডেট সংরক্ষণ
    meta["ai_report"] = new_rep.to_dict()
    db_inc.metadata_json = meta
    db_inc.ai_summary = new_rep.summary
    await session.commit()

    return new_rep.to_dict()


@app.post("/incidents/{incident_id}/generate-report", response_model=IncidentReportResponse, tags=["Incidents"])
async def regenerate_incident_report(
    incident_id: str,
    provider: Optional[str] = Query(None, description="Report provider: offline, ollama, openai, mock"),
    user: AuthenticatedUser = Depends(require_permission("reports:generate")),
    session: AsyncSession = Depends(get_db),
):
    """অন-ডিমান্ড AI ইনসিডেন্ট রিপোর্ট পুনরায় তৈরি করো (Phase 15)"""
    db_inc = await IncidentRepository.get_by_id(session, incident_id)
    dom_inc = worker.get_incident_by_id(incident_id)

    if not dom_inc and not db_inc:
        raise HTTPException(status_code=404, detail=f"ইনসিডেন্ট '{incident_id}' পাওয়া যায়নি")

    if not dom_inc and db_inc:
        dom_inc = Incident(
            incident_id=db_inc.id,
            event_type=db_inc.event_type,
            rule_name=db_inc.rule_name,
            severity=db_inc.severity,
            track_id=db_inc.track_id,
            start_time=db_inc.opened_at.timestamp() if db_inc.opened_at else time.time(),
            confidence=db_inc.max_confidence,
            clip_reference=db_inc.clip_reference,
            snapshot_path=db_inc.snapshot_path,
            metadata=dict(db_inc.metadata_json or {}),
        )
        dom_inc.camera_id = db_inc.camera_id or worker.default_camera_id

    cid = getattr(dom_inc, "camera_id", worker.default_camera_id)
    cam_info = worker.get_camera(cid)
    cname = cam_info["name"] if cam_info else f"Camera {cid}"

    new_rep = report_generator.generate(
        incident=dom_inc,
        camera_name=cname,
        provider_name=provider,
        force_regenerate=True,
    )

    if db_inc:
        meta = dict(db_inc.metadata_json or {})
        meta["ai_report"] = new_rep.to_dict()
        db_inc.metadata_json = meta
        db_inc.ai_summary = new_rep.summary
        await session.commit()

    return new_rep.to_dict()


@app.get("/incidents/{incident_id}/report/markdown", response_class=PlainTextResponse, tags=["Incidents"])
async def get_incident_report_markdown(incident_id: str, session: AsyncSession = Depends(get_db)):
    """প্রিন্ট বা এক্সপোর্টের জন্য ফরম্যাটেড মার্কডাউন টেক্সট রিপোর্ট (Phase 15)"""
    rep_dict = await get_incident_report(incident_id, session)
    if isinstance(rep_dict, dict):
        rep = worker.get_incident_report(incident_id)
        if rep:
            return rep.to_markdown()
        rep_obj = IncidentReport(
            report_id=rep_dict.get("report_id", "rep_000"),
            incident_id=rep_dict.get("incident_id", incident_id),
            timestamp=rep_dict.get("timestamp", ""),
            camera_id=rep_dict.get("camera_id", "cam_001"),
            camera_name=rep_dict.get("camera_name", "Main Camera"),
            event_type=rep_dict.get("event_type", "general"),
            severity=rep_dict.get("severity", "medium"),
            status=rep_dict.get("status", "OPEN"),
            track_id=rep_dict.get("track_id"),
            duration_seconds=rep_dict.get("duration_seconds", 0.0),
            title=rep_dict.get("title", ""),
            summary=rep_dict.get("summary", ""),
            narrative=rep_dict.get("narrative", ""),
            observable_facts=rep_dict.get("observable_facts", []),
            metrics=rep_dict.get("metrics", []),
            recommended_actions=rep_dict.get("recommended_actions", []),
            compliance_category=rep_dict.get("compliance_category", "General Safety"),
            risk_score=rep_dict.get("risk_score", 0.5),
            clip_reference=rep_dict.get("clip_reference"),
            snapshot_path=rep_dict.get("snapshot_path"),
            provider=rep_dict.get("provider", "offline"),
            model_name=rep_dict.get("model_name", "deterministic-v1"),
            created_at=rep_dict.get("created_at", time.time()),
        )
        return rep_obj.to_markdown()
    return "# ইনসিডেন্ট রিপোর্ট পাওয়া যায়নি"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 6. Analytics (Plan Part 10 & Phase 9 DB)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@app.get("/analytics/summary", response_model=AnalyticsSummaryResponse, tags=["Analytics"])
async def get_analytics_summary(session: AsyncSession = Depends(get_db)):
    """ড্যাশবোর্ড সামারি মেট্রিক্স (ডাটাবেজ থেকে)"""
    stats = await IncidentRepository.get_summary_stats(session)
    if stats["total_incidents"] == 0:
        return worker.get_analytics_summary()
    return stats


@app.get("/analytics/by-type", tags=["Analytics"])
async def get_analytics_by_type(session: AsyncSession = Depends(get_db)):
    """ইভেন্ট টাইপ অনুযায়ী ইনসিডেন্ট বন্টন"""
    stats = await IncidentRepository.get_summary_stats(session)
    return stats["by_type"] if stats["total_incidents"] > 0 else worker.get_analytics_summary()["by_type"]


@app.get("/analytics/by-camera", tags=["Analytics"])
async def get_analytics_by_camera(session: AsyncSession = Depends(get_db)):
    """ক্যামেরা অনুযায়ী ইনসিডেন্ট পরিসংখ্যান"""
    stats = await IncidentRepository.get_summary_stats(session)
    if stats["total_incidents"] > 0 and stats.get("by_camera"):
        return stats["by_camera"]
    return worker.get_analytics_summary()["by_camera"]


CROWD_ZONE_PRESETS = {
    "gate_queue": {
        "name": "Gate Entry Queue Zone",
        "polygon": [[100, 220], [540, 220], [540, 460], [100, 460]],
    },
    "hall_center": {
        "name": "Central Assembly Area",
        "polygon": [[140, 140], [500, 140], [500, 420], [140, 420]],
    },
    "corridor_chokepoint": {
        "name": "Corridor Chokepoint Monitor",
        "polygon": [[180, 80], [460, 80], [460, 470], [180, 470]],
    },
}


@app.get("/analytics/crowd", response_model=CrowdAnalyticsResponse, tags=["Analytics"])
async def get_crowd_analytics(
    camera_id: Optional[str] = Query(None, description="Specific camera ID (optional)"),
    limit: int = Query(60, ge=1, le=300, description="Timeline points per camera"),
):
    """রিয়েল-টাইম ক্রাউড ডেনসিটি, অকুপেন্সি কাউন্ট ও টাইম-সিরিজ অ্যানালিটিক্স (Phase 16)"""
    try:
        return worker.get_crowd_analytics(camera_id=camera_id, limit=limit)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.post("/api/cameras/{camera_id}/crowd-config", tags=["Analytics"])
async def configure_camera_crowd(
    camera_id: str,
    payload: CameraCrowdConfigRequest,
    request: Request,
    user: AuthenticatedUser = Depends(require_permission("crowd:write")),
):
    """এডমিন কর্তৃক ক্যামেরার ক্রাউড ক্যাপাসিটি, অ্যালার্ট টগল ও মনিটরিং জোন কনফিগার করো (Phase 16)"""
    await _audit_action(
        user, "CROWD_CONFIGURED", "camera", camera_id, ip_address=_extract_client_ip(request),
        details={"max_capacity": payload.max_capacity, "enabled": payload.enabled, "zone_preset": payload.zone_preset},
    )
    crowd_zones_data: list[dict[str, Any]] | None = None

    if payload.zone_preset == "scene" or payload.zone_preset == "none":
        crowd_zones_data = []
    elif payload.zone_preset in CROWD_ZONE_PRESETS:
        preset = CROWD_ZONE_PRESETS[payload.zone_preset]
        crowd_zones_data = [{
            "zone_id": f"crowd_{camera_id}_{payload.zone_preset}",
            "name": payload.zone_name or preset["name"],
            "polygon": preset["polygon"],
            "max_capacity": payload.max_capacity or settings.crowd.default_max_capacity,
            "is_active": True,
        }]
    elif payload.zone_preset == "custom" and payload.polygon and len(payload.polygon) >= 3:
        crowd_zones_data = [{
            "zone_id": f"crowd_{camera_id}_custom",
            "name": payload.zone_name or "Custom Crowd Area",
            "polygon": payload.polygon,
            "max_capacity": payload.max_capacity or settings.crowd.default_max_capacity,
            "is_active": True,
        }]

    try:
        snapshot = worker.configure_camera_crowd(
            camera_id=camera_id,
            max_capacity=payload.max_capacity,
            enabled=payload.enabled,
            confirmation_seconds=payload.confirmation_seconds,
            crowd_zones_data=crowd_zones_data,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    return {
        "status": "success",
        "message": f"Camera '{camera_id}' ক্রাউড অ্যানালিটিক্স কনফিগারেশন হালনাগাদ হয়েছে ✅",
        "camera_id": camera_id,
        "occupancy": snapshot,
    }


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 7. Live Video Streaming (MJPEG /video_feed)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def _generate_placeholder_frame(camera_id: str, message: str = "Connecting Live AI Stream...") -> bytes:
    """ক্যামেরা ফ্রেম আসার পূর্ব পর্যন্ত একটি ডার্ক থিম প্লেসহোল্ডার ফ্রেম তৈরি করো"""
    img = np.zeros((480, 640, 3), dtype=np.uint8)
    img[:] = (22, 15, 11)  # Dekhbal.ai #0B0F16 dark theme

    cv2.rectangle(img, (10, 10), (630, 470), (45, 35, 25), 1)
    header = f"Dekhbal.ai -- {camera_id.upper()}"
    cv2.putText(img, header, (30, 220), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (240, 240, 240), 2, cv2.LINE_AA)
    cv2.putText(img, message, (30, 260), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (160, 160, 160), 1, cv2.LINE_AA)

    ret, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 75])
    return buf.tobytes() if ret else b""


STREAM_HEADERS = {
    "Cache-Control": "no-cache, no-store, must-revalidate, pre-check=0, post-check=0, max-age=0",
    "Pragma": "no-cache",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "*",
}


async def _mjpeg_generator(camera_id: Optional[str] = None):
    """MJPEG স্ট্রিমিং জেনারেটর — নতুন ফ্রেম তৈরি হলে কেবল তখনই ফ্রেম পাঠায় (ব্যান্ডউইডথ ও CPU অপ্টিমাইজড)"""
    cid = camera_id or worker.default_camera_id
    placeholder = _generate_placeholder_frame(cid, "Initializing AI Vision Pipeline...")

    try:
        # অবিলম্বে প্রথম ফ্রেম পাঠাও যাতে HTTP 200 রেসপন্স হেডারের জন্য ব্রাউজার ব্লক না হয়
        first_frame = worker.get_latest_frame_jpeg(camera_id=cid) or placeholder
        yield (
            b"--frame\r\n"
            b"Content-Type: image/jpeg\r\n\r\n" + first_frame + b"\r\n"
        )
        last_sent = first_frame
        await asyncio.sleep(0.04)

        no_change_count = 0
        poll_sleep = 0.08 if settings.api.low_memory_mode else 0.03
        keepalive_limit = 20 if settings.api.low_memory_mode else 50
        while True:
            jpeg_bytes = worker.get_latest_frame_jpeg(camera_id=cid)
            if jpeg_bytes is not None and jpeg_bytes is not last_sent:
                last_sent = jpeg_bytes
                no_change_count = 0
                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n\r\n" + jpeg_bytes + b"\r\n"
                )
                await asyncio.sleep(poll_sleep)
            elif jpeg_bytes is None:
                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n\r\n" + placeholder + b"\r\n"
                )
                await asyncio.sleep(0.4)
            else:
                # ফ্রেম এখনো পরিবর্তিত হয়নি — অপ্রয়োজনীয় ডুপ্লিকেট পাঠানো এড়িয়ে সকেট শান্ত রাখো
                no_change_count += 1
                if no_change_count >= keepalive_limit:  # ~1.5s পর কানেকশন লাইভ রাখতে একটা কিপ-অ্যালাইভ ফ্রেম পাঠাও
                    yield (
                        b"--frame\r\n"
                        b"Content-Type: image/jpeg\r\n\r\n" + last_sent + b"\r\n"
                    )
                    no_change_count = 0
                await asyncio.sleep(poll_sleep)
    except (asyncio.CancelledError, GeneratorExit):
        pass
    except Exception as e:
        logger.debug(f"MJPEG client disconnected [{cid}]: {e}")


@app.get("/video_feed", tags=["Streaming"])
async def video_feed(camera_id: Optional[str] = Query(None, description="Camera ID (e.g. cam_001, cam_002)")):
    """লাইভ এআই অ্যানোটেটেড ভিডিও স্ট্রিম (MJPEG) — ডিফল্ট বা নির্দিষ্ট ক্যামেরা"""
    return StreamingResponse(
        _mjpeg_generator(camera_id=camera_id),
        media_type="multipart/x-mixed-replace; boundary=frame",
        headers=STREAM_HEADERS,
    )


@app.get("/video_feed/{camera_id}", tags=["Streaming"])
async def video_feed_by_camera_id(camera_id: str):
    """নির্দিষ্ট ক্যামেরার লাইভ এআই অ্যানোটেটেড ভিডিও স্ট্রিম (MJPEG) (Phase 14)"""
    return StreamingResponse(
        _mjpeg_generator(camera_id=camera_id),
        media_type="multipart/x-mixed-replace; boundary=frame",
        headers=STREAM_HEADERS,
    )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 8. Real-time WebSocket (Plan Part 10: /ws/live-events)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@app.websocket("/ws/live-events")
async def websocket_live_events(websocket: WebSocket):
    """ড্যাশবোর্ডের জন্য রিয়েল-টাইম ইভেন্ট ব্রডকাস্ট সকেট"""
    await websocket.accept()
    active_websockets.add(websocket)
    logger.info(f"WebSocket কানেক্টেড: {websocket.client}")

    try:
        await websocket.send_json({
            "type": "INIT",
            "active_incidents": worker.get_incidents(status="OPEN"),
            "fps": worker.get_health()["fps"],
        })

        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        logger.info(f"WebSocket ডিসকানেক্ট হয়েছে: {websocket.client}")
    finally:
        active_websockets.discard(websocket)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 9. Incident Video Clips & Snapshots (Phase 11)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

from pathlib import Path
from pydantic import BaseModel
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

settings.clip.clips_dir.mkdir(parents=True, exist_ok=True)
settings.clip.snapshots_dir.mkdir(parents=True, exist_ok=True)

app.mount("/clips", StaticFiles(directory=str(settings.clip.clips_dir)), name="clips")
app.mount("/snapshots", StaticFiles(directory=str(settings.clip.snapshots_dir)), name="snapshots")


@app.get("/incidents/{incident_id}/clip", tags=["Incidents"])
async def get_incident_clip(incident_id: str, session: AsyncSession = Depends(get_db)):
    """নির্দিষ্ট ইনসিডেন্টের এভিডেন্স ভিডিও ক্লিপ ডাউনলোড বা ব্রাউজারে স্ট্রিম"""
    clip_file = settings.clip.clips_dir / f"{incident_id}.mp4"
    if not clip_file.exists():
        inc = await IncidentRepository.get_by_id(session, incident_id)
        if inc and inc.clip_reference:
            ref_path = Path(inc.clip_reference.lstrip("/"))
            if ref_path.exists():
                return FileResponse(ref_path, media_type="video/mp4", filename=ref_path.name)
        raise HTTPException(status_code=404, detail=f"Incident #{incident_id}-এর ভিডিও ক্লিপ এখনো প্রক্রিয়াধীন বা পাওয়া যায়নি")

    return FileResponse(
        path=clip_file,
        media_type="video/mp4",
        filename=f"{incident_id}.mp4",
    )


@app.get("/incidents/{incident_id}/snapshot", tags=["Incidents"])
async def get_incident_snapshot(incident_id: str, session: AsyncSession = Depends(get_db)):
    """নির্দিষ্ট ইনসিডেন্টের এভিডেন্স স্ন্যাপশট ইমেজ"""
    snap_file = settings.clip.snapshots_dir / f"{incident_id}.jpg"
    if not snap_file.exists():
        inc = await IncidentRepository.get_by_id(session, incident_id)
        if inc and inc.snapshot_path:
            ref_path = Path(inc.snapshot_path.lstrip("/"))
            if ref_path.exists():
                return FileResponse(ref_path, media_type="image/jpeg")
        raise HTTPException(status_code=404, detail=f"Incident #{incident_id}-এর স্ন্যাপশট পাওয়া যায়নি")

    return FileResponse(
        path=snap_file,
        media_type="image/jpeg",
    )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 10. Model Validation & Threshold Tuning (Phase 13)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

from campusshield.evaluation.benchmark import BenchmarkSuite
from campusshield.evaluation.evaluator import PipelineEvaluator
from campusshield.evaluation.tuner import ThresholdTuner


@app.get("/api/v1/evaluation/cases", tags=["Evaluation"])
async def get_evaluation_cases():
    """স্ট্যান্ডার্ড বেঞ্চমার্ক ভ্যালিডেশন কেসসমূহের তালিকা"""
    cases = BenchmarkSuite.get_standard_cases()
    return [
        {
            "case_id": c.case_id,
            "name": c.name,
            "category": c.category,
            "expected_event": c.expected_event_type,
            "duration_sec": c.duration_sec,
            "description": c.description,
        }
        for c in cases
    ]


@app.post("/api/v1/evaluation/run", tags=["Evaluation"])
async def run_evaluation():
    """বেঞ্চমার্ক স্যুটের উপর ফুল পাইপলাইন ভ্যালিডেশন পরিচালনা করে মেট্রিক্স রিটার্ন করে"""
    evaluator = PipelineEvaluator(fall_rule=worker.fall_rule, zone_rule=worker.zone_rule)
    report = evaluator.evaluate_suite()
    return {
        "metrics": report.metrics.to_dict(),
        "cases": [
            {
                "case_id": r.case_id,
                "name": r.name,
                "category": r.category,
                "expected_event": r.expected_event,
                "detected_events": r.detected_events,
                "classification": r.classification,
                "is_correct": r.is_correct,
                "latency_sec": r.latency_sec,
            }
            for r in report.case_results
        ],
        "config": report.config_summary,
    }


@app.post("/api/v1/evaluation/tune", tags=["Evaluation"])
async def tune_thresholds():
    """ফলস পজিটিভ হ্রাসে গ্রিড সার্চ চালিয়ে অপ্টিমাইজড থ্রেশহোল্ড বের করে"""
    tuner = ThresholdTuner()
    result = tuner.run_grid_search()
    return {
        "best_params": result.best_params,
        "best_metrics": result.best_metrics.to_dict(),
        "baseline_params": result.baseline_params,
        "baseline_metrics": result.baseline_metrics.to_dict(),
        "trials_count": result.trials_count,
    }


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 10.5 Multi-Channel Alert Dispatcher & Audit Logs (Phase 17)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@app.get("/api/alerts/channels", tags=["Alerts"])
async def get_alert_channels(
    user: AuthenticatedUser = Depends(require_permission("alerts:read")),
):
    """সব অ্যালার্ট চ্যানেল ও গ্লোবাল পলিসির বর্তমান অবস্থা (সিক্রেট মাস্ককৃত)"""
    return alert_dispatcher.get_status_summary()


@app.put("/api/alerts/settings", tags=["Alerts"])
async def update_alert_global_settings(
    payload: AlertGlobalSettingsUpdate,
    request: Request,
    user: AuthenticatedUser = Depends(require_permission("alerts:write")),
    session: AsyncSession = Depends(get_db),
):
    """গ্লোবাল অ্যালার্ট পলিসি (Enabled, Min Severity, Cooldown) আপডেট ও পারসিস্ট করো"""
    summary = alert_dispatcher.update_global_settings(
        enabled=payload.enabled,
        min_severity=payload.min_severity,
        cooldown_seconds=payload.cooldown_seconds,
    )
    await AlertChannelConfigRepository.save_config(
        session=session,
        channel="_global",
        enabled=summary["enabled"],
        config_json={
            "min_severity": summary["min_severity"],
            "cooldown_seconds": summary["cooldown_seconds"],
        },
    )
    await _audit_action(
        user, "ALERT_POLICY_UPDATED", "alerts", "_global", ip_address=_extract_client_ip(request),
        details={"enabled": summary["enabled"], "min_severity": summary["min_severity"]},
    )
    return {"status": "success", "message": "অ্যালার্ট পলিসি সফলভাবে সেভ হয়েছে ✅", "dispatcher": summary}


@app.put("/api/alerts/channels/{channel}", tags=["Alerts"])
async def update_alert_channel(
    channel: str,
    payload: AlertChannelUpdate,
    request: Request,
    user: AuthenticatedUser = Depends(require_permission("alerts:write")),
    session: AsyncSession = Depends(get_db),
):
    """নির্দিষ্ট চ্যানেল (email, webhook, slack, telegram) কনফিগার ও সেভ করো"""
    try:
        public_cfg = alert_dispatcher.update_channel_config(
            channel=channel,
            cfg=payload.model_dump(exclude_none=True),
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    provider = alert_dispatcher.get_provider(channel)
    if provider is not None:
        await AlertChannelConfigRepository.save_config(
            session=session,
            channel=provider.channel_name,
            enabled=provider.enabled,
            config_json=provider.get_raw_config(),
        )

    await _audit_action(
        user, "ALERT_CHANNEL_UPDATED", "alert_channel", channel, ip_address=_extract_client_ip(request),
        details={"enabled": public_cfg.get("enabled")},
    )
    return {
        "status": "success",
        "message": f"'{channel}' চ্যানেল কনফিগারেশন সংরক্ষিত হয়েছে ✅",
        "channel_config": public_cfg,
        "dispatcher": alert_dispatcher.get_status_summary(),
    }


@app.post("/api/alerts/test", tags=["Alerts"])
async def trigger_test_alert(
    payload: AlertTestRequest,
    request: Request,
    user: AuthenticatedUser = Depends(require_permission("alerts:write")),
):
    """নির্বাচিত চ্যানেল বা সব চ্যানেলে লাইভ টেস্ট অ্যালার্ট পাঠিয়ে পরীক্ষা করো"""
    try:
        results = await alert_dispatcher.send_test_alert(channel=payload.channel)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    await _audit_action(
        user, "ALERT_TEST_TRIGGERED", "alert_channel", str(payload.channel),
        ip_address=_extract_client_ip(request),
    )
    return {
        "status": "success",
        "results": [r.to_dict() for r in results],
        "dispatcher": alert_dispatcher.get_status_summary(),
    }


@app.get("/api/alerts/logs", tags=["Alerts"])
async def get_alert_audit_logs(
    limit: int = Query(50, ge=1, le=200),
    channel: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    user: AuthenticatedUser = Depends(require_permission("alerts:read")),
    session: AsyncSession = Depends(get_db),
):
    """অ্যালার্ট ডেলিভারি অডিট লগ এবং ডেলিভারি পরিসংখ্যান (DB + মেমরি)"""
    db_logs = await AlertAuditRepository.get_recent(session, limit=limit, channel=channel, status=status)
    db_stats = await AlertAuditRepository.get_stats(session)
    if db_logs:
        logs = [l.to_dict() for l in db_logs]
        stats = db_stats
    else:
        logs = alert_dispatcher.get_audit_logs(limit=limit, channel=channel, status=status)
        summary = alert_dispatcher.get_status_summary()
        delivered = summary["delivered_count"]
        failed = summary["failed_count"]
        stats = {
            "total": summary["total_dispatched"],
            "delivered": delivered,
            "failed": failed,
            "skipped_cooldown": sum(1 for l in logs if l["status"] == "SKIPPED_COOLDOWN"),
            "success_rate": round((delivered / max(delivered + failed, 1)) * 100.0, 1) if (delivered + failed) > 0 else 100.0,
            "by_channel": {},
        }
    return {"logs": logs, "stats": stats}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 10.6 Authentication, RBAC, Security Audit & Export (Phase 18)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@app.post("/api/auth/login", tags=["Security"])
async def auth_login(
    payload: LoginRequest,
    request: Request,
    session: AsyncSession = Depends(get_db),
):
    """ইউজারনেম ও পাসওয়ার্ড যাচাই করে JWT Bearer টোকেন প্রদান করো"""
    ip = _extract_client_ip(request)
    uname = payload.username.strip().lower()
    user = await UserRepository.get_by_username(session, uname)

    if user is None or not verify_password(payload.password, user.password_hash):
        await SecurityAuditRepository.log_event(
            session=session,
            actor_username=uname or "anonymous",
            actor_role="unknown",
            action="LOGIN_FAILED",
            resource_type="auth",
            status="FAILED",
            ip_address=ip,
            details={"reason": "invalid_credentials"},
        )
        raise HTTPException(status_code=401, detail="ভুল ইউজারনেম অথবা পাসওয়ার্ড")

    if not user.is_active:
        await SecurityAuditRepository.log_event(
            session=session,
            actor_username=user.username,
            actor_role=user.role,
            action="LOGIN_FAILED",
            resource_type="auth",
            status="DENIED",
            ip_address=ip,
            details={"reason": "account_disabled"},
        )
        raise HTTPException(status_code=403, detail="এই অ্যাকাউন্টটি নিষ্ক্রিয় করা হয়েছে")

    await UserRepository.mark_login(session, user)
    token, exp_ts = create_access_token(
        user_id=user.id,
        username=user.username,
        role=user.role,
        full_name=user.full_name,
    )
    auth_user = AuthenticatedUser(
        user_id=user.id,
        username=user.username,
        full_name=user.full_name,
        role=user.role,
        is_authenticated=True,
    )
    await SecurityAuditRepository.log_event(
        session=session,
        actor_username=user.username,
        actor_role=user.role,
        action="LOGIN_SUCCESS",
        resource_type="auth",
        resource_id=user.id,
        status="SUCCESS",
        ip_address=ip,
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_at": exp_ts,
        "user": auth_user.to_dict(),
        "enforce_auth": security_policy["enforce_auth"],
    }


@app.get("/api/auth/me", tags=["Security"])
async def auth_me(request: Request):
    """বর্তমান ব্যবহারকারীর সেশন, রোল এবং সিস্টেম অথ পলিসি"""
    auth_header = request.headers.get("authorization") or ""
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        try:
            payload = decode_access_token(token)
            user = AuthenticatedUser(
                user_id=str(payload.get("sub", "")),
                username=str(payload.get("username", "unknown")),
                full_name=str(payload.get("full_name", "")),
                role=str(payload.get("role", "viewer")),
                is_authenticated=True,
            )
            return {"user": user.to_dict(), "enforce_auth": security_policy["enforce_auth"]}
        except ValueError as exc:
            raise HTTPException(status_code=401, detail=str(exc))

    if security_policy["enforce_auth"]:
        return {"user": None, "enforce_auth": True}

    dev_user = AuthenticatedUser(
        user_id="dev_local",
        username="dev-admin",
        full_name="Local Dev Admin",
        role=Role.ADMIN.value,
        is_authenticated=False,
    )
    return {"user": dev_user.to_dict(), "enforce_auth": False}


@app.get("/api/security/policy", tags=["Security"])
async def get_security_policy():
    """বর্তমান API অথেনটিকেশন এনফোর্সমেন্ট পলিসি ও রোল পারমিশন ম্যাট্রিক্স"""
    return {
        "enforce_auth": security_policy["enforce_auth"],
        "role_permissions": ROLE_PERMISSIONS,
    }


@app.put("/api/security/policy", tags=["Security"])
async def update_security_policy(
    payload: SecurityPolicyUpdate,
    request: Request,
    user: AuthenticatedUser = Depends(require_permission("users:write")),
    session: AsyncSession = Depends(get_db),
):
    """Strict JWT Enforcement টগল ও ডাটাবেজে সংরক্ষণ"""
    security_policy["enforce_auth"] = bool(payload.enforce_auth)
    await AlertChannelConfigRepository.save_config(
        session=session,
        channel="_security",
        enabled=bool(payload.enforce_auth),
        config_json={"enforce_auth": bool(payload.enforce_auth)},
    )
    await SecurityAuditRepository.log_event(
        session=session,
        actor_username=user.username,
        actor_role=user.role,
        action="AUTH_POLICY_UPDATED",
        resource_type="security_policy",
        status="SUCCESS",
        ip_address=_extract_client_ip(request),
        details={"enforce_auth": security_policy["enforce_auth"]},
    )
    return {
        "status": "success",
        "enforce_auth": security_policy["enforce_auth"],
        "message": (
            "Strict JWT Authentication সক্রিয় হয়েছে 🔒"
            if security_policy["enforce_auth"]
            else "Dev Fallback Mode চালু করা হয়েছে 🔓"
        ),
    }


@app.get("/api/security/users", tags=["Security"])
async def list_security_users(
    user: AuthenticatedUser = Depends(require_permission("users:write")),
    session: AsyncSession = Depends(get_db),
):
    """সব নিবন্ধিত RBAC ব্যবহারকারীর তালিকা"""
    users = await UserRepository.get_all(session)
    return {
        "users": [u.to_dict() for u in users],
        "role_permissions": ROLE_PERMISSIONS,
    }


@app.post("/api/security/users", status_code=201, tags=["Security"])
async def create_security_user(
    payload: UserCreateRequest,
    request: Request,
    actor: AuthenticatedUser = Depends(require_permission("users:write")),
    session: AsyncSession = Depends(get_db),
):
    """নতুন Admin / Operator / Auditor / Viewer তৈরি করো"""
    norm_role = payload.role.strip().lower()
    if norm_role not in ROLE_PERMISSIONS:
        raise HTTPException(status_code=400, detail=f"অবৈধ রোল '{payload.role}'")
    try:
        new_u = await UserRepository.create_user(
            session=session,
            username=payload.username,
            full_name=payload.full_name,
            role=norm_role,
            password_hash=hash_password(payload.password),
            is_active=payload.is_active,
        )
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))

    await SecurityAuditRepository.log_event(
        session=session,
        actor_username=actor.username,
        actor_role=actor.role,
        action="USER_CREATED",
        resource_type="user",
        resource_id=new_u.username,
        status="SUCCESS",
        ip_address=_extract_client_ip(request),
        details={"role": new_u.role},
    )
    return {"status": "success", "user": new_u.to_dict()}


@app.patch("/api/security/users/{user_id}", tags=["Security"])
async def update_security_user(
    user_id: str,
    payload: UserUpdateRequest,
    request: Request,
    actor: AuthenticatedUser = Depends(require_permission("users:write")),
    session: AsyncSession = Depends(get_db),
):
    """ব্যবহারকারীর রোল, স্ট্যাটাস বা পাসওয়ার্ড হালনাগাদ করো"""
    if payload.role is not None and payload.role.strip().lower() not in ROLE_PERMISSIONS:
        raise HTTPException(status_code=400, detail=f"অবৈধ রোল '{payload.role}'")

    pw_hash = hash_password(payload.password) if payload.password else None
    updated = await UserRepository.update_user(
        session=session,
        user_id=user_id,
        full_name=payload.full_name,
        role=payload.role,
        is_active=payload.is_active,
        password_hash=pw_hash,
    )
    if updated is None:
        raise HTTPException(status_code=404, detail="ব্যবহারকারী পাওয়া যায়নি")

    await SecurityAuditRepository.log_event(
        session=session,
        actor_username=actor.username,
        actor_role=actor.role,
        action="USER_UPDATED",
        resource_type="user",
        resource_id=updated.username,
        status="SUCCESS",
        ip_address=_extract_client_ip(request),
        details={"role": updated.role, "is_active": updated.is_active},
    )
    return {"status": "success", "user": updated.to_dict()}


@app.get("/api/security/audit-logs", tags=["Security"])
async def get_security_audit_logs(
    limit: int = Query(100, ge=1, le=500),
    status: Optional[str] = Query(None),
    action: Optional[str] = Query(None),
    actor: AuthenticatedUser = Depends(require_permission("audit:read")),
    session: AsyncSession = Depends(get_db),
):
    """অপরিবর্তনীয় সিকিউরিটি ও অ্যাক্সেস অডিট লগ"""
    logs = await SecurityAuditRepository.get_recent(session, limit=limit, status=status, action=action)
    stats = await SecurityAuditRepository.get_stats(session)
    return {
        "logs": [l.to_dict() for l in logs],
        "stats": stats,
    }


@app.get("/api/incidents/export", tags=["Incidents", "Compliance"])
async def export_incidents_compliance(
    format: str = Query("csv", description="csv or json"),
    status: Optional[str] = Query(None),
    request: Request = None,
    actor: AuthenticatedUser = Depends(require_permission("export:read")),
    session: AsyncSession = Depends(get_db),
):
    """ইনসিডেন্ট কমপ্লায়েন্স এক্সপোর্ট (Excel-ready UTF-8 BOM CSV বা JSON)"""
    db_incs = await IncidentRepository.get_all(session, status=status, limit=500)
    rows = [i.to_dict() for i in db_incs] if db_incs else worker.get_incidents(status=status, limit=500)

    await SecurityAuditRepository.log_event(
        session=session,
        actor_username=actor.username,
        actor_role=actor.role,
        action="INCIDENTS_EXPORTED",
        resource_type="compliance_export",
        status="SUCCESS",
        ip_address=_extract_client_ip(request) if request else "127.0.0.1",
        details={"format": format, "count": len(rows)},
    )

    if format.lower() == "json":
        content = json.dumps(
            {
                "exported_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "exported_by": actor.username,
                "total": len(rows),
                "incidents": rows,
            },
            ensure_ascii=False,
            indent=2,
        )
        return Response(
            content=content.encode("utf-8"),
            media_type="application/json; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="dekhbal_incidents.json"'},
        )

    buf = io.StringIO()
    buf.write("\ufeff")  # UTF-8 BOM যাতে Microsoft Excel-এ বাংলা লেখা নির্ভুলভাবে দেখা যায়
    writer = csv.writer(buf)
    writer.writerow([
        "Incident ID", "Camera ID", "Event Type", "Rule", "Severity", "Status",
        "Track ID", "Duration (s)", "Confidence", "Opened At", "AI Summary",
    ])
    for r in rows:
        writer.writerow([
            r.get("incident_id", ""),
            r.get("camera_id", ""),
            r.get("event_type", ""),
            r.get("rule_name", ""),
            r.get("severity", ""),
            r.get("status", ""),
            r.get("track_id") if r.get("track_id") is not None else "Scene",
            r.get("duration_seconds", 0),
            r.get("confidence", 0),
            r.get("opened_at", ""),
            (r.get("ai_summary") or "").replace("\n", " "),
        ])
    return Response(
        content=buf.getvalue().encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="dekhbal_incidents.csv"'},
    )


@app.get("/api/security/audit-logs/export", tags=["Security", "Compliance"])
async def export_security_audit_logs(
    actor: AuthenticatedUser = Depends(require_permission("audit:read")),
    session: AsyncSession = Depends(get_db),
):
    """সিকিউরিটি অডিট ট্রেইল CSV এক্সপোর্ট"""
    logs = await SecurityAuditRepository.get_recent(session, limit=500)
    buf = io.StringIO()
    buf.write("\ufeff")
    writer = csv.writer(buf)
    writer.writerow(["Audit ID", "Timestamp", "Actor", "Role", "Action", "Resource", "Resource ID", "Status", "IP"])
    for l in logs:
        writer.writerow([
            l.id,
            l.created_at.isoformat() if l.created_at else "",
            l.actor_username,
            l.actor_role,
            l.action,
            l.resource_type,
            l.resource_id or "",
            l.status,
            l.ip_address,
        ])
    return Response(
        content=buf.getvalue().encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="dekhbal_security_audit.csv"'},
    )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 10.5 Storage Lifecycle & Automated Shift Safety Briefing (Phase 20)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@app.get("/api/storage/status", tags=["Storage", "Compliance"])
async def get_storage_status(
    actor: AuthenticatedUser = Depends(require_permission("monitoring:read")),
):
    """ভিডিও ক্লিপ, স্ন্যাপশট ও আপলোড ডিরেক্টরির ডিস্ক ব্যবহার ও রিটেনশন পলিসি"""
    return retention_manager.get_storage_status()


@app.put("/api/storage/policy", tags=["Storage", "Compliance"])
async def update_storage_policy(
    payload: RetentionPolicyUpdate,
    request: Request,
    actor: AuthenticatedUser = Depends(require_permission("users:write")),
    session: AsyncSession = Depends(get_db),
):
    """ডেটা রিটেনশন পলিসি ও ডিস্ক কোটা আপডেট এবং ডাটাবেজে সংরক্ষণ"""
    updated = retention_manager.update_policy(
        auto_cleanup_enabled=payload.auto_cleanup_enabled,
        clips_max_age_days=payload.clips_max_age_days,
        snapshots_max_age_days=payload.snapshots_max_age_days,
        uploads_max_age_hours=payload.uploads_max_age_hours,
        max_storage_mb=payload.max_storage_mb,
    )
    policy = updated["policy"]
    await AlertChannelConfigRepository.save_config(
        session=session,
        channel="_retention",
        enabled=bool(policy["auto_cleanup_enabled"]),
        config_json=policy,
    )
    await _audit_action(
        user=actor,
        action="RETENTION_POLICY_UPDATED",
        resource_type="storage",
        resource_id="_retention",
        ip_address=_extract_client_ip(request),
        details=policy,
    )
    return {"status": "updated", **updated}


@app.post("/api/storage/cleanup", tags=["Storage", "Compliance"])
async def trigger_storage_cleanup(
    request: Request,
    dry_run: bool = Query(default=False, description="True হলে ফাইল না মুছে প্রিভিউ দেখাবে"),
    actor: AuthenticatedUser = Depends(require_permission("users:write")),
):
    """রিটেনশন পলিসি অনুযায়ী পুরনো মিডিয়া ক্লিনআপ (বা Dry-Run প্রিভিউ) চালাও"""
    result = retention_manager.run_cleanup(dry_run=dry_run)
    if not dry_run:
        await _audit_action(
            user=actor,
            action="RETENTION_CLEANUP_EXECUTED",
            resource_type="storage",
            resource_id="_retention",
            ip_address=_extract_client_ip(request),
            details={"files_deleted": result["files_deleted"], "mb_freed": result["mb_freed"]},
        )
    return result


@app.get("/api/reports/shift-briefing", tags=["Reports", "Analytics"])
async def get_shift_safety_briefing(
    actor: AuthenticatedUser = Depends(require_permission("analytics:read")),
):
    """অ্যাডমিন/ম্যানেজমেন্টের জন্য পুরো শিফটের অটোমেটেড সেফটি ব্রিফিং (JSON + Markdown)"""
    return generate_shift_briefing(
        analytics_summary=worker.get_analytics_summary(),
        crowd_analytics=worker.get_crowd_analytics(),
        fleet_health=worker.get_camera_fleet_health(),
        alert_summary=alert_dispatcher.get_status_summary(),
        storage_status=retention_manager.get_storage_status(),
        generated_by=actor.username,
    )


@app.get("/api/reports/shift-briefing/markdown", tags=["Reports", "Analytics"])
async def export_shift_safety_briefing_markdown(
    actor: AuthenticatedUser = Depends(require_permission("analytics:read")),
):
    """শিফট সেফটি ব্রিফিং ডাউনলোডযোগ্য Markdown ফাইল হিসেবে"""
    briefing = generate_shift_briefing(
        analytics_summary=worker.get_analytics_summary(),
        crowd_analytics=worker.get_crowd_analytics(),
        fleet_health=worker.get_camera_fleet_health(),
        alert_summary=alert_dispatcher.get_status_summary(),
        storage_status=retention_manager.get_storage_status(),
        generated_by=actor.username,
    )
    return PlainTextResponse(
        content=briefing["markdown"],
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="dekhbal_shift_briefing.md"'},
    )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 10.6 Privacy Shield Configuration (Phase 21)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@app.get("/api/privacy/config", tags=["Privacy", "Security"])
async def get_privacy_config(
    actor: AuthenticatedUser = Depends(require_permission("monitoring:read")),
):
    """বর্তমান GDPR ভিজ্যুয়াল প্রাইভেসি শিল্ড কনফিগারেশন"""
    return worker.privacy_shield.get_config()


@app.put("/api/privacy/config", tags=["Privacy", "Security"])
async def update_privacy_config(
    payload: PrivacyConfigUpdate,
    request: Request,
    actor: AuthenticatedUser = Depends(require_permission("users:write")),
    session: AsyncSession = Depends(get_db),
):
    """লাইভ প্রাইভেসি শিল্ড মোড (off / face_blur / pixelate_body) আপডেট ও সংরক্ষণ"""
    try:
        cfg = worker.privacy_shield.update_config(
            mode=payload.mode,
            blur_strength=payload.blur_strength,
            pixel_block_size=payload.pixel_block_size,
            exempt_active_incidents=payload.exempt_active_incidents,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    await AlertChannelConfigRepository.save_config(
        session=session,
        channel="_privacy",
        enabled=cfg["mode"] != "off",
        config_json=cfg,
    )
    await _audit_action(
        user=actor,
        action="PRIVACY_POLICY_UPDATED",
        resource_type="privacy",
        resource_id="_privacy",
        ip_address=_extract_client_ip(request),
        details=cfg,
    )
    return {"status": "updated", "config": cfg}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 10.7 Spatial Motion Heatmap & After-Hours Curfew (Phase 22)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@app.get("/api/analytics/heatmap", tags=["Analytics", "Spatial"])
async def get_spatial_heatmap(
    camera_id: Optional[str] = Query(default=None, description="টার্গেট ক্যামেরা আইডি"),
    actor: AuthenticatedUser = Depends(require_permission("analytics:read")),
):
    """নির্দিষ্ট ক্যামেরার লাইভ স্পেশাল মোশন হিটম্যাপ গ্রিড ও শীর্ষ হটস্পট"""
    try:
        return worker.get_heatmap_analytics(camera_id=camera_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.put("/api/analytics/heatmap/overlay", tags=["Analytics", "Cameras"])
async def toggle_heatmap_overlay(
    payload: HeatmapOverlayUpdate,
    actor: AuthenticatedUser = Depends(require_permission("cameras:write")),
):
    """লাইভ MJPEG স্ট্রিমে হিটম্যাপ ওভারলে চালু/বন্ধ করো"""
    try:
        return worker.set_heatmap_overlay(
            enabled=payload.enabled,
            camera_id=payload.camera_id,
            alpha=payload.alpha,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.post("/api/analytics/heatmap/reset", tags=["Analytics", "Cameras"])
async def reset_spatial_heatmap(
    camera_id: Optional[str] = Query(default=None),
    actor: AuthenticatedUser = Depends(require_permission("cameras:write")),
):
    """হিটম্যাপ ট্রাফিক কাউন্টার রিসেট করো"""
    try:
        return worker.reset_heatmap(camera_id=camera_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.get("/api/security/curfew", tags=["Security"])
async def get_curfew_policy(
    actor: AuthenticatedUser = Depends(require_permission("monitoring:read")),
):
    """আফটার-আওয়ার্স কারফিউ শিডিউল ও বর্তমান আর্মড স্ট্যাটাস"""
    return worker.curfew_manager.get_config()


@app.put("/api/security/curfew", tags=["Security"])
async def update_curfew_policy(
    payload: CurfewPolicyUpdate,
    request: Request,
    actor: AuthenticatedUser = Depends(require_permission("users:write")),
    session: AsyncSession = Depends(get_db),
):
    """আফটার-আওয়ার্স কারফিউ শিডিউল আপডেট ও ডাটাবেজে সংরক্ষণ"""
    try:
        cfg = worker.curfew_manager.update_config(
            enabled=payload.enabled,
            start_time=payload.start_time,
            end_time=payload.end_time,
            active_days=payload.active_days,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    await AlertChannelConfigRepository.save_config(
        session=session,
        channel="_curfew",
        enabled=bool(cfg["enabled"]),
        config_json=cfg,
    )
    await _audit_action(
        user=actor,
        action="CURFEW_POLICY_UPDATED",
        resource_type="curfew",
        resource_id="_curfew",
        ip_address=_extract_client_ip(request),
        details=cfg,
    )
    return {"status": "updated", "config": cfg}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 10.8 Virtual Tripwires & Forensic Evidence Custody (Phase 23)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@app.get("/api/tripwires", tags=["Tripwires", "Analytics"])
async def list_tripwires(
    camera_id: Optional[str] = Query(default=None),
    actor: AuthenticatedUser = Depends(require_permission("monitoring:read")),
):
    """সব বা নির্দিষ্ট ক্যামেরার ভার্চুয়াল গেট ট্রিপওয়্যার ও IN/OUT ফুটফল কাউন্টার"""
    try:
        return worker.get_tripwires(camera_id=camera_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.post("/api/cameras/{camera_id}/tripwires", status_code=201, tags=["Tripwires", "Cameras"])
async def add_camera_tripwire(
    camera_id: str,
    payload: TripwireCreateRequest,
    request: Request,
    actor: AuthenticatedUser = Depends(require_permission("zones:write")),
):
    """ক্যামেরায় নতুন দিকনির্দেশক গেট ট্রিপওয়্যার যোগ করো"""
    try:
        tw = worker.add_tripwire(
            camera_id=camera_id,
            name=payload.name,
            start_point=(payload.start_point[0], payload.start_point[1]),
            end_point=(payload.end_point[0], payload.end_point[1]),
            allowed_direction=payload.allowed_direction,
        )
    except ValueError as exc:
        code = 404 if "পাওয়া যায়নি" in str(exc) else 400
        raise HTTPException(status_code=code, detail=str(exc))

    await _audit_action(
        user=actor,
        action="TRIPWIRE_ADDED",
        resource_type="tripwire",
        resource_id=tw["tripwire_id"],
        ip_address=_extract_client_ip(request),
        details={"camera_id": camera_id, "name": tw["name"], "allowed_direction": tw["allowed_direction"]},
    )
    return {"status": "created", "tripwire": tw}


@app.delete("/api/cameras/{camera_id}/tripwires/{tripwire_id}", tags=["Tripwires", "Cameras"])
async def delete_camera_tripwire(
    camera_id: str,
    tripwire_id: str,
    request: Request,
    actor: AuthenticatedUser = Depends(require_permission("zones:write")),
):
    """ক্যামেরা থেকে ট্রিপওয়্যার অপসারণ করো"""
    try:
        removed = worker.remove_tripwire(camera_id=camera_id, tripwire_id=tripwire_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    if not removed:
        raise HTTPException(status_code=404, detail=f"Tripwire '{tripwire_id}' পাওয়া যায়নি")

    await _audit_action(
        user=actor,
        action="TRIPWIRE_REMOVED",
        resource_type="tripwire",
        resource_id=tripwire_id,
        ip_address=_extract_client_ip(request),
        details={"camera_id": camera_id},
    )
    return {"status": "deleted", "tripwire_id": tripwire_id}


@app.post("/api/tripwires/reset", tags=["Tripwires", "Analytics"])
async def reset_tripwire_counters(
    camera_id: Optional[str] = Query(default=None),
    actor: AuthenticatedUser = Depends(require_permission("cameras:write")),
):
    """ট্রিপওয়্যার IN/OUT কাউন্টার রিসেট করো"""
    try:
        return worker.reset_tripwires(camera_id=camera_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.get("/api/evidence/ledger", tags=["Evidence", "Compliance"])
async def get_evidence_custody_ledger(
    limit: int = Query(default=50, ge=1, le=200),
    actor: AuthenticatedUser = Depends(require_permission("monitoring:read")),
):
    """SHA-256 + HMAC দ্বারা সিলকৃত এভিডেন্স চেইন-অব-কাস্টডি লেজার"""
    return worker.custody_manager.get_ledger(limit=limit)


@app.get("/api/evidence/{incident_id}/verify", tags=["Evidence", "Compliance"])
async def verify_incident_evidence(
    incident_id: str,
    actor: AuthenticatedUser = Depends(require_permission("monitoring:read")),
):
    """নির্দিষ্ট ইনসিডেন্টের ক্লিপ ও স্ন্যাপশট ফাইলের ক্রিপ্টোগ্রাফিক SHA-256 অখণ্ডতা যাচাই"""
    return worker.custody_manager.verify_evidence(incident_id)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 10.9 Incident Response SLA & Emergency Muster Command (Phase 24)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@app.get("/api/incidents/sla/summary", tags=["Incidents", "Compliance"])
async def get_incidents_sla_summary(
    actor: AuthenticatedUser = Depends(require_permission("monitoring:read")),
    session: AsyncSession = Depends(get_db),
):
    """ইনসিডেন্ট রেসপন্স SLA কমপ্লায়েন্স ও ব্রীচ ওয়াচডগ সারাংশ"""
    db_incs = await IncidentRepository.get_all(session)
    inc_dicts = [i.to_dict() for i in db_incs] if db_incs else worker.get_incidents()
    return worker.get_sla_status(inc_dicts)


@app.post("/api/incidents/{incident_id}/acknowledge", tags=["Incidents"])
async def acknowledge_incident_sla(
    incident_id: str,
    payload: IncidentAckRequest,
    request: Request,
    actor: AuthenticatedUser = Depends(require_permission("incidents:write")),
    session: AsyncSession = Depends(get_db),
):
    """অপারেটর ইনসিডেন্ট গ্রহণ (ACK) ও রেসপন্ডার অ্যাসাইন করলে SLA লক করো"""
    db_inc = await IncidentRepository.get_by_id(session, incident_id)
    worker_inc = worker.get_incident(incident_id)
    if not db_inc and not worker_inc:
        raise HTTPException(status_code=404, detail=f"Incident '{incident_id}' পাওয়া যায়নি")

    ack = worker.acknowledge_incident(
        incident_id=incident_id,
        operator=actor.username,
        assigned_to=payload.assigned_to,
        notes=payload.notes,
    )
    if db_inc and db_inc.status == "OPEN":
        await IncidentRepository.update_status(session, incident_id, "IN_PROGRESS")

    await _audit_action(
        user=actor,
        action="INCIDENT_ACKNOWLEDGED",
        resource_type="incident",
        resource_id=incident_id,
        ip_address=_extract_client_ip(request),
        details=ack,
    )
    if active_websockets:
        await _async_ws_broadcast({"type": "INCIDENT_ACKNOWLEDGED", "data": ack})
    return {"status": "acknowledged", "ack": ack}


@app.get("/api/emergency/status", tags=["Emergency", "Operations"])
async def get_emergency_command_status(
    actor: AuthenticatedUser = Depends(require_permission("monitoring:read")),
):
    """ক্যাম্পাসের বর্তমান জরুরি অবস্থা (Lockdown/Evacuation) ও সেক্টর মাস্টার রোল-কল"""
    return worker.get_emergency_status()


@app.post("/api/emergency/declare", tags=["Emergency", "Operations"])
async def declare_emergency_mode(
    payload: EmergencyDeclareRequest,
    request: Request,
    actor: AuthenticatedUser = Depends(require_permission("incidents:write")),
    session: AsyncSession = Depends(get_db),
):
    """জরুরি অবস্থা (EVACUATION / LOCKDOWN / MEDICAL_CODE) ঘোষণা করো"""
    try:
        status_data = worker.declare_emergency(
            mode=payload.mode,
            reason=payload.reason,
            declared_by=actor.username,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    await AlertChannelConfigRepository.save_config(
        session=session,
        channel="_emergency",
        enabled=True,
        config_json={
            "mode": status_data["mode"],
            "reason": status_data["reason"],
            "declared_by": actor.username,
        },
    )
    await _audit_action(
        user=actor,
        action="EMERGENCY_DECLARED",
        resource_type="emergency",
        resource_id=status_data["mode"],
        ip_address=_extract_client_ip(request),
        details={"mode": status_data["mode"], "reason": status_data["reason"]},
    )
    if active_websockets:
        await _async_ws_broadcast({"type": "EMERGENCY_UPDATE", "data": status_data})
    return status_data


@app.post("/api/emergency/muster/{sector_id}", tags=["Emergency", "Operations"])
async def update_emergency_sector_muster(
    sector_id: str,
    payload: MusterUpdateRequest,
    request: Request,
    actor: AuthenticatedUser = Depends(require_permission("incidents:write")),
):
    """ইভাকুয়েশন মাস্টার সেক্টরের অবস্থা (PENDING / CLEAR / ASSISTANCE_NEEDED) আপডেট করো"""
    try:
        status_data = worker.update_emergency_muster(
            sector_id=sector_id,
            status=payload.status,
            updated_by=actor.username,
            note=payload.note,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    await _audit_action(
        user=actor,
        action="MUSTER_SECTOR_UPDATED",
        resource_type="emergency",
        resource_id=sector_id,
        ip_address=_extract_client_ip(request),
        details={"status": payload.status, "note": payload.note},
    )
    if active_websockets:
        await _async_ws_broadcast({"type": "EMERGENCY_UPDATE", "data": status_data})
    return status_data


@app.post("/api/emergency/clear", tags=["Emergency", "Operations"])
async def clear_emergency_mode(
    payload: EmergencyClearRequest,
    request: Request,
    actor: AuthenticatedUser = Depends(require_permission("incidents:write")),
    session: AsyncSession = Depends(get_db),
):
    """জরুরি অবস্থা প্রত্যাহার (All-Clear Stand Down -> NORMAL)"""
    status_data = worker.clear_emergency(
        cleared_by=actor.username,
        summary_note=payload.summary_note,
    )
    await AlertChannelConfigRepository.save_config(
        session=session,
        channel="_emergency",
        enabled=False,
        config_json={"mode": "NORMAL", "cleared_by": actor.username},
    )
    await _audit_action(
        user=actor,
        action="EMERGENCY_CLEARED",
        resource_type="emergency",
        resource_id="NORMAL",
        ip_address=_extract_client_ip(request),
        details={"summary_note": payload.summary_note},
    )
    if active_websockets:
        await _async_ws_broadcast({"type": "EMERGENCY_UPDATE", "data": status_data})
    return status_data


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 10.10 RAG-Based Operator Search & Interactive Guide (Phase 25)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@app.get("/api/assistant/topics", tags=["Assistant", "RAG"])
async def get_assistant_topics(
    actor: AuthenticatedUser = Depends(require_permission("monitoring:read")),
):
    """RAG নলেজ বেসে ইনডেক্সকৃত ফিচার ও স্টার্টার প্রশ্ন তালিকা"""
    return assistant_rag.get_topics_catalog()


@app.post("/api/assistant/query", tags=["Assistant", "RAG"])
async def query_assistant_rag(
    payload: AssistantQueryRequest,
    actor: AuthenticatedUser = Depends(require_permission("monitoring:read")),
):
    """চ্যাটজিপিটি-স্টাইল সাইটেশনসহ RAG সার্চ ইঞ্জিন"""
    return assistant_rag.answer(
        query=payload.query,
        top_k=payload.top_k,
        history=payload.history,
        session_id=payload.session_id,
    )


@app.post("/api/assistant/stream", tags=["Assistant", "RAG"])
async def stream_assistant_rag(
    payload: AssistantQueryRequest,
    actor: AuthenticatedUser = Depends(require_permission("monitoring:read")),
):
    """টোকেন-বাই-টোকেন স্ট্রিমিং RAG সার্চ রেসপন্স (NDJSON: meta -> token* -> done)"""
    return StreamingResponse(
        assistant_rag.stream_answer(
            query=payload.query,
            top_k=payload.top_k,
            history=payload.history,
            session_id=payload.session_id,
        ),
        media_type="application/x-ndjson",
    )


@app.post("/api/assistant/clear", tags=["Assistant", "RAG"])
async def clear_assistant_rag_session(
    payload: AssistantClearRequest,
    actor: AuthenticatedUser = Depends(require_permission("monitoring:read")),
):
    """সেশনের RAG কনভারসেশন হিস্ট্রি ক্লিয়ার করো"""
    assistant_rag.clear_session(payload.session_id)
    return {"cleared": True, "session_id": payload.session_id}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 11. Frontend Static Files (Phase 10: React Dashboard)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

frontend_dist = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"

@app.get("/dashboard", include_in_schema=False)
async def serve_dashboard():
    """React ড্যাশবোর্ড SPA এন্ট্রি পয়েন্ট"""
    index_file = frontend_dist / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    raise HTTPException(status_code=404, detail="React ড্যাশবোর্ড বিল্ড পাওয়া যায়নি। প্রথমে 'npm run build' চালান।")


if frontend_dist.exists():
    assets_dir = frontend_dist / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")
    app.mount("/", StaticFiles(directory=str(frontend_dist), html=True), name="frontend")
    logger.info(f"React Frontend স্ট্যাটিক মাউন্ট সম্পন্ন: {frontend_dist}")
else:
    logger.warning(f"Frontend dist ফোল্ডার পাওয়া যায়নি: {frontend_dist}")
