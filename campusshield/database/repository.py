"""Dekhbal.ai — Database Repositories (CRUD Operations)

Plan Part 8: Incident, Event, Zone, and Camera Persistence
"""

from __future__ import annotations

import datetime
from typing import Any, List, Optional
from loguru import logger
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from campusshield.database.models import (
    AlertAuditLogModel,
    AlertChannelConfigModel,
    AlertModel,
    CameraModel,
    EventModel,
    IncidentModel,
    SecurityAuditLogModel,
    UserModel,
    ZoneModel,
    utc_now,
)
from campusshield.events.incident import Incident


class CameraRepository:
    """ক্যামেরা সংক্রান্ত CRUD অপারেশন"""

    @staticmethod
    async def create_or_update(
        session: AsyncSession,
        camera_id: str,
        name: str,
        source_type: str,
        source_uri: str,
        is_active: bool = True,
    ) -> CameraModel:
        stmt = select(CameraModel).where(CameraModel.id == camera_id)
        result = await session.execute(stmt)
        cam = result.scalar_one_or_none()

        if cam is None:
            cam = CameraModel(
                id=camera_id,
                name=name,
                source_type=source_type,
                source_uri=source_uri,
                is_active=is_active,
            )
            session.add(cam)
        else:
            cam.name = name
            cam.source_type = source_type
            cam.source_uri = source_uri
            cam.is_active = is_active

        await session.commit()
        await session.refresh(cam)
        return cam

    @staticmethod
    async def get_by_id(session: AsyncSession, camera_id: str) -> Optional[CameraModel]:
        stmt = select(CameraModel).where(CameraModel.id == camera_id)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_all(session: AsyncSession) -> List[CameraModel]:
        stmt = select(CameraModel).order_by(CameraModel.created_at.desc())
        result = await session.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def delete(session: AsyncSession, camera_id: str) -> bool:
        stmt = select(CameraModel).where(CameraModel.id == camera_id)
        result = await session.execute(stmt)
        cam = result.scalar_one_or_none()
        if cam is not None:
            await session.delete(cam)
            await session.commit()
            return True
        return False


class ZoneRepository:
    """জোন সংক্রান্ত CRUD অপারেশন"""

    @staticmethod
    async def create_or_update(
        session: AsyncSession,
        zone_id: str,
        name: str,
        polygon: list[list[int]],
        zone_type: str = "restricted",
        severity: str = "high",
        camera_id: str | None = None,
        max_capacity: int | None = None,
    ) -> ZoneModel:
        stmt = select(ZoneModel).where(ZoneModel.id == zone_id)
        result = await session.execute(stmt)
        zone = result.scalar_one_or_none()

        if zone is None:
            zone = ZoneModel(
                id=zone_id,
                camera_id=camera_id,
                name=name,
                polygon=polygon,
                zone_type=zone_type,
                severity=severity,
                max_capacity=max_capacity,
            )
            session.add(zone)
        else:
            zone.name = name
            zone.polygon = polygon
            zone.zone_type = zone_type
            zone.severity = severity
            zone.camera_id = camera_id
            zone.max_capacity = max_capacity

        await session.commit()
        await session.refresh(zone)
        return zone

    # create কে create_or_update এর alias হিসেবে রাখা
    create = create_or_update

    @staticmethod
    async def get_all(session: AsyncSession, camera_id: str | None = None) -> List[ZoneModel]:
        stmt = select(ZoneModel)
        if camera_id:
            stmt = stmt.where(ZoneModel.camera_id == camera_id)
        stmt = stmt.order_by(ZoneModel.created_at.desc())
        result = await session.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def get_by_id(session: AsyncSession, zone_id: str) -> Optional[ZoneModel]:
        stmt = select(ZoneModel).where(ZoneModel.id == zone_id)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()


class IncidentRepository:
    """ইনসিডেন্ট সংরক্ষণ ও জীবনচক্র অপারেশন"""

    @staticmethod
    async def save_or_update(
        session: AsyncSession,
        incident: Incident,
        camera_id: str | None = "cam_001",
        ai_summary: str | None = None,
    ) -> IncidentModel:
        """ডোমেইন Incident অবজেক্টকে ডাটাবেজে সংরক্ষণ বা আপডেট করো"""
        stmt = select(IncidentModel).where(IncidentModel.id == incident.incident_id)
        result = await session.execute(stmt)
        record = result.scalar_one_or_none()

        opened_dt = datetime.datetime.fromtimestamp(incident.start_time, tz=datetime.timezone.utc)
        closed_dt = None
        if incident.status.value.upper() == "RESOLVED":
            closed_dt = datetime.datetime.fromtimestamp(incident.last_seen_time, tz=datetime.timezone.utc)

        if record is None:
            record = IncidentModel(
                id=incident.incident_id,
                camera_id=camera_id,
                event_type=incident.event_type,
                rule_name=incident.rule_name,
                severity=incident.severity,
                status=incident.status.value.lower(),
                max_confidence=incident.confidence,
                track_id=incident.track_id,
                duration_seconds=incident.duration_seconds,
                start_frame=incident.start_frame,
                last_frame=incident.last_frame,
                alert_count=incident.alert_count,
                bbox=list(incident.bbox) if incident.bbox else None,
                clip_reference=incident.clip_reference,
                snapshot_path=incident.snapshot_path,
                ai_summary=ai_summary,
                metadata_json=dict(incident.metadata),
                opened_at=opened_dt,
                closed_at=closed_dt,
            )
            session.add(record)
        else:
            record.status = incident.status.value.lower()
            record.severity = incident.severity
            record.duration_seconds = incident.duration_seconds
            record.last_frame = incident.last_frame
            record.alert_count = incident.alert_count
            if incident.clip_reference:
                record.clip_reference = incident.clip_reference
            if incident.snapshot_path:
                record.snapshot_path = incident.snapshot_path
            if incident.bbox:
                record.bbox = list(incident.bbox)
            if ai_summary:
                record.ai_summary = ai_summary
            record.metadata_json = dict(incident.metadata)
            if closed_dt:
                record.closed_at = closed_dt

        await session.commit()
        await session.refresh(record)
        return record

    @staticmethod
    async def update_clip(
        session: AsyncSession,
        incident_id: str,
        clip_reference: str,
        snapshot_path: str | None = None,
    ) -> Optional[IncidentModel]:
        """ইনসিডেন্টে ভিডিও ক্লিপ এবং স্ন্যাপশটের পাথ আপডেট করো"""
        stmt = select(IncidentModel).where(IncidentModel.id == incident_id)
        result = await session.execute(stmt)
        record = result.scalar_one_or_none()
        if record is None:
            return None
        record.clip_reference = clip_reference
        if snapshot_path:
            record.snapshot_path = snapshot_path
        await session.commit()
        await session.refresh(record)
        return record

    @staticmethod
    async def get_by_id(session: AsyncSession, incident_id: str) -> Optional[IncidentModel]:
        stmt = select(IncidentModel).where(IncidentModel.id == incident_id)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_all(
        session: AsyncSession,
        status: str | None = None,
        limit: int = 100,
    ) -> List[IncidentModel]:
        stmt = select(IncidentModel)
        if status:
            stmt = stmt.where(IncidentModel.status == status.lower())
        stmt = stmt.order_by(IncidentModel.opened_at.desc()).limit(limit)
        result = await session.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def update_status(
        session: AsyncSession,
        incident_id: str,
        new_status: str,
    ) -> Optional[IncidentModel]:
        stmt = select(IncidentModel).where(IncidentModel.id == incident_id)
        result = await session.execute(stmt)
        record = result.scalar_one_or_none()
        if record:
            record.status = new_status.lower()
            if new_status.lower() in ("resolved", "false_positive"):
                record.closed_at = utc_now()
            await session.commit()
            await session.refresh(record)
        return record

    @staticmethod
    async def get_summary_stats(session: AsyncSession) -> dict[str, Any]:
        """অ্যানালিটিক্স মেট্রিক্স সমষ্টিকরণ"""
        all_incs = await IncidentRepository.get_all(session, limit=1000)
        total = len(all_incs)
        active = sum(1 for i in all_incs if i.status in ("open", "in_progress"))
        resolved = total - active

        by_severity: dict[str, int] = {}
        by_type: dict[str, int] = {}
        by_status: dict[str, int] = {}

        for i in all_incs:
            by_severity[i.severity] = by_severity.get(i.severity, 0) + 1
            by_type[i.event_type] = by_type.get(i.event_type, 0) + 1
            by_status[i.status] = by_status.get(i.status, 0) + 1

        return {
            "total_incidents": total,
            "active_incidents": active,
            "resolved_incidents": resolved,
            "by_severity": by_severity,
            "by_type": by_type,
            "by_status": by_status,
        }


class EventRepository:
    """কাঁচা ইভেন্ট রেকর্ড অপারেশন"""

    @staticmethod
    async def create(
        session: AsyncSession,
        event_id: str,
        event_type: str,
        rule_name: str,
        severity: str,
        confidence: float,
        camera_id: str | None = "cam_001",
        zone_id: str | None = None,
        incident_id: str | None = None,
        track_id: int | None = None,
        frame_index: int = 0,
        evidence: dict | None = None,
    ) -> EventModel:
        stmt = select(EventModel).where(EventModel.id == event_id)
        result = await session.execute(stmt)
        ev = result.scalar_one_or_none()

        if ev is None:
            ev = EventModel(
                id=event_id,
                camera_id=camera_id,
                zone_id=zone_id,
                incident_id=incident_id,
                track_id=track_id,
                event_type=event_type,
                rule_name=rule_name,
                severity=severity,
                confidence=confidence,
                frame_index=frame_index,
                evidence=evidence,
            )
            session.add(ev)
        else:
            ev.severity = severity
            ev.confidence = confidence
            ev.evidence = evidence

        await session.commit()
        await session.refresh(ev)
        return ev

    @staticmethod
    async def get_recent(
        session: AsyncSession,
        limit: int = 50,
        event_type: str | None = None,
    ) -> List[EventModel]:
        stmt = select(EventModel)
        if event_type:
            stmt = stmt.where(EventModel.event_type == event_type)
        stmt = stmt.order_by(EventModel.created_at.desc()).limit(limit)
        result = await session.execute(stmt)
        return list(result.scalars().all())


class AlertRepository:
    """অ্যালার্ট ডিস্ট্রিবিউশন অপারেশন"""

    @staticmethod
    async def create(
        session: AsyncSession,
        incident_id: str,
        channel: str = "dashboard",
    ) -> AlertModel:
        stmt = select(AlertModel).where(
            AlertModel.incident_id == incident_id,
            AlertModel.channel == channel,
        )
        result = await session.execute(stmt)
        alert = result.scalar_one_or_none()

        if alert is None:
            alert = AlertModel(
                incident_id=incident_id,
                channel=channel,
            )
            session.add(alert)
            await session.commit()
            await session.refresh(alert)
        return alert

    @staticmethod
    async def get_by_incident(session: AsyncSession, incident_id: str) -> List[AlertModel]:
        stmt = select(AlertModel).where(AlertModel.incident_id == incident_id)
        result = await session.execute(stmt)
        return list(result.scalars().all())


class AlertAuditRepository:
    """মাল্টি-চ্যানেল অ্যালার্ট ডেলিভারি অডিট লগ অপারেশন (Phase 17)"""

    @staticmethod
    async def create(
        session: AsyncSession,
        delivery_id: str,
        incident_id: str,
        camera_id: str,
        event_type: str,
        severity: str,
        channel: str,
        status: str,
        recipient: str = "",
        attempts: int = 1,
        latency_ms: float = 0.0,
        http_status: int | None = None,
        error_message: str | None = None,
        summary: str = "",
        is_test: bool = False,
    ) -> AlertAuditLogModel:
        record = AlertAuditLogModel(
            id=delivery_id,
            incident_id=incident_id,
            camera_id=camera_id,
            event_type=event_type,
            severity=severity,
            channel=channel,
            status=status,
            recipient=recipient,
            attempts=attempts,
            latency_ms=latency_ms,
            http_status=http_status,
            error_message=error_message,
            summary=summary,
            is_test=is_test,
        )
        session.add(record)
        await session.commit()
        await session.refresh(record)
        return record

    @staticmethod
    async def get_recent(
        session: AsyncSession,
        limit: int = 50,
        channel: str | None = None,
        status: str | None = None,
    ) -> List[AlertAuditLogModel]:
        stmt = select(AlertAuditLogModel)
        if channel and channel.upper() != "ALL":
            stmt = stmt.where(AlertAuditLogModel.channel == channel.lower())
        if status and status.upper() != "ALL":
            stmt = stmt.where(AlertAuditLogModel.status == status.upper())
        stmt = stmt.order_by(AlertAuditLogModel.created_at.desc()).limit(limit)
        result = await session.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def get_stats(session: AsyncSession) -> dict[str, Any]:
        logs = await AlertAuditRepository.get_recent(session, limit=500)
        total = len(logs)
        delivered = sum(1 for l in logs if l.status == "DELIVERED")
        failed = sum(1 for l in logs if l.status == "FAILED")
        skipped = sum(1 for l in logs if l.status == "SKIPPED_COOLDOWN")
        by_channel: dict[str, int] = {}
        for l in logs:
            by_channel[l.channel] = by_channel.get(l.channel, 0) + 1
        return {
            "total": total,
            "delivered": delivered,
            "failed": failed,
            "skipped_cooldown": skipped,
            "success_rate": round((delivered / max(delivered + failed, 1)) * 100.0, 1) if (delivered + failed) > 0 else 100.0,
            "by_channel": by_channel,
        }


class AlertChannelConfigRepository:
    """অ্যাডমিন অ্যালার্ট চ্যানেল কনফিগারেশন পারসিসটেন্স (Phase 17)"""

    @staticmethod
    async def save_config(
        session: AsyncSession,
        channel: str,
        enabled: bool,
        config_json: dict[str, Any],
    ) -> AlertChannelConfigModel:
        stmt = select(AlertChannelConfigModel).where(AlertChannelConfigModel.channel == channel)
        result = await session.execute(stmt)
        rec = result.scalar_one_or_none()
        if rec is None:
            rec = AlertChannelConfigModel(
                channel=channel,
                enabled=enabled,
                config_json=config_json,
            )
            session.add(rec)
        else:
            rec.enabled = enabled
            rec.config_json = config_json
        await session.commit()
        await session.refresh(rec)
        return rec

    @staticmethod
    async def get_all(session: AsyncSession) -> List[AlertChannelConfigModel]:
        stmt = select(AlertChannelConfigModel)
        result = await session.execute(stmt)
        return list(result.scalars().all())


class UserRepository:
    """ব্যবহারকারী ও RBAC রোল CRUD অপারেশন (Phase 18)"""

    @staticmethod
    async def get_by_username(session: AsyncSession, username: str) -> Optional[UserModel]:
        stmt = select(UserModel).where(UserModel.username == username.strip().lower())
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_by_id(session: AsyncSession, user_id: str) -> Optional[UserModel]:
        stmt = select(UserModel).where(UserModel.id == user_id)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_all(session: AsyncSession) -> List[UserModel]:
        stmt = select(UserModel).order_by(UserModel.created_at.asc())
        result = await session.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def create_user(
        session: AsyncSession,
        username: str,
        full_name: str,
        role: str,
        password_hash: str,
        is_active: bool = True,
    ) -> UserModel:
        norm_user = username.strip().lower()
        existing = await UserRepository.get_by_username(session, norm_user)
        if existing is not None:
            raise ValueError(f"ব্যবহারকারী '{norm_user}' ইতিমধ্যে বিদ্যমান")

        user = UserModel(
            username=norm_user,
            full_name=full_name.strip() or norm_user,
            role=role.strip().lower(),
            password_hash=password_hash,
            is_active=is_active,
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)
        return user

    @staticmethod
    async def update_user(
        session: AsyncSession,
        user_id: str,
        full_name: str | None = None,
        role: str | None = None,
        is_active: bool | None = None,
        password_hash: str | None = None,
    ) -> Optional[UserModel]:
        user = await UserRepository.get_by_id(session, user_id)
        if user is None:
            return None
        if full_name is not None:
            user.full_name = full_name.strip()
        if role is not None:
            user.role = role.strip().lower()
        if is_active is not None:
            user.is_active = bool(is_active)
        if password_hash is not None:
            user.password_hash = password_hash
        await session.commit()
        await session.refresh(user)
        return user

    @staticmethod
    async def mark_login(session: AsyncSession, user: UserModel) -> None:
        user.last_login_at = utc_now()
        await session.commit()

    @staticmethod
    async def seed_default_users(session: AsyncSession, defaults: list[tuple[str, str, str, str]]) -> int:
        """ডিফল্ট Admin, Operator, Auditor, Viewer একাউন্ট তৈরি (যদি না থাকে)"""
        created = 0
        for username, full_name, role, pw_hash in defaults:
            existing = await UserRepository.get_by_username(session, username)
            if existing is None:
                session.add(
                    UserModel(
                        username=username.lower(),
                        full_name=full_name,
                        role=role.lower(),
                        password_hash=pw_hash,
                        is_active=True,
                    )
                )
                created += 1
        if created > 0:
            await session.commit()
        return created


class SecurityAuditRepository:
    """সিকিউরিটি অ্যাক্সেস ও অ্যাকশন অডিট লগ (Phase 18)"""

    @staticmethod
    async def log_event(
        session: AsyncSession,
        actor_username: str,
        actor_role: str,
        action: str,
        resource_type: str = "system",
        resource_id: str | None = None,
        status: str = "SUCCESS",
        ip_address: str = "127.0.0.1",
        details: dict[str, Any] | None = None,
    ) -> SecurityAuditLogModel:
        rec = SecurityAuditLogModel(
            actor_username=actor_username,
            actor_role=actor_role,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            status=status.upper(),
            ip_address=ip_address,
            details_json=details or {},
        )
        session.add(rec)
        await session.commit()
        await session.refresh(rec)
        return rec

    @staticmethod
    async def get_recent(
        session: AsyncSession,
        limit: int = 100,
        status: str | None = None,
        action: str | None = None,
        actor: str | None = None,
    ) -> List[SecurityAuditLogModel]:
        stmt = select(SecurityAuditLogModel)
        if status and status.upper() != "ALL":
            stmt = stmt.where(SecurityAuditLogModel.status == status.upper())
        if action and action.upper() != "ALL":
            stmt = stmt.where(SecurityAuditLogModel.action == action.upper())
        if actor:
            stmt = stmt.where(SecurityAuditLogModel.actor_username == actor.strip().lower())
        stmt = stmt.order_by(SecurityAuditLogModel.created_at.desc()).limit(limit)
        result = await session.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def get_stats(session: AsyncSession) -> dict[str, Any]:
        logs = await SecurityAuditRepository.get_recent(session, limit=500)
        total = len(logs)
        success = sum(1 for l in logs if l.status == "SUCCESS")
        denied = sum(1 for l in logs if l.status == "DENIED")
        failed = sum(1 for l in logs if l.status == "FAILED")
        return {
            "total": total,
            "success": success,
            "denied": denied,
            "failed": failed,
        }
