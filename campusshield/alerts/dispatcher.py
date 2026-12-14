"""Dekhbal.ai — Multi-Channel Alert Dispatcher (Phase 17)

Production-grade orchestrator:
  - Non-blocking parallel fan-out across enabled channels (Email, Webhook, Slack, Telegram)
  - Severity threshold gating & per-(channel, camera, event) cooldown rate limiting
  - Exponential backoff retry on transient HTTP / SMTP errors
  - Persistent delivery audit logging & safe masked configuration export
"""

from __future__ import annotations

import asyncio
import collections
import threading
import time
import uuid
from typing import Any, Awaitable, Callable

from loguru import logger

from campusshield.alerts.providers import (
    BaseAlertProvider,
    EmailAlertProvider,
    SlackAlertProvider,
    TelegramAlertProvider,
    WebhookAlertProvider,
)
from campusshield.alerts.schema import (
    AlertDeliveryResult,
    AlertPayload,
    DeliveryStatus,
    severity_meets_threshold,
)
from campusshield.config.settings import settings
from campusshield.events.incident import Incident


AuditCallback = Callable[[AlertDeliveryResult], Awaitable[None] | None]


class AlertDispatcher:
    """সকল এক্সটার্নাল অ্যালার্ট চ্যানেলের কেন্দ্রীয় ডিসপ্যাচার"""

    def __init__(
        self,
        enabled: bool | None = None,
        min_severity: str | None = None,
        cooldown_seconds: float | None = None,
        max_retries: int | None = None,
        retry_base_delay: float = 0.4,
    ):
        self.enabled = settings.alert.enabled if enabled is None else bool(enabled)
        self.min_severity = (min_severity or settings.alert.min_severity).lower()
        self.cooldown_seconds = (
            settings.alert.cooldown_seconds if cooldown_seconds is None else float(cooldown_seconds)
        )
        self.max_retries = settings.alert.max_retries if max_retries is None else int(max_retries)
        self.retry_base_delay = retry_base_delay

        self._lock = threading.RLock()
        self._providers: dict[str, BaseAlertProvider] = {
            "webhook": WebhookAlertProvider(),
            "slack": SlackAlertProvider(),
            "telegram": TelegramAlertProvider(),
            "email": EmailAlertProvider(),
        }

        # (channel, camera_id, event_type) -> last_sent_timestamp
        self._cooldown_map: dict[tuple[str, str, str], float] = {}
        # সাম্প্রতিক অ্যালার্ট ডেলিভারি অডিট বাফার
        self._audit_logs: collections.deque[AlertDeliveryResult] = collections.deque(maxlen=250)
        self._audit_callbacks: list[AuditCallback] = []

    def register_provider(self, provider: BaseAlertProvider) -> None:
        """কাস্টম বা টেস্ট প্রোভাইডার রেজিস্টার করো"""
        with self._lock:
            self._providers[provider.channel_name] = provider

    def get_provider(self, channel: str) -> BaseAlertProvider | None:
        with self._lock:
            return self._providers.get(channel.lower())

    def register_audit_callback(self, callback: AuditCallback) -> None:
        """প্রতিটি ডেলিভারি শেষে ডাটাবেজ বা ওয়েবসকেটে লগ পাঠানোর কলব্যাক যুক্ত করো"""
        with self._lock:
            self._audit_callbacks.append(callback)

    def update_global_settings(
        self,
        enabled: bool | None = None,
        min_severity: str | None = None,
        cooldown_seconds: float | None = None,
    ) -> dict[str, Any]:
        """গ্লোবাল অ্যালার্ট পলিসি হালনাগাদ করো"""
        with self._lock:
            if enabled is not None:
                self.enabled = bool(enabled)
            if min_severity is not None and min_severity.lower() in ("low", "medium", "high", "critical"):
                self.min_severity = min_severity.lower()
            if cooldown_seconds is not None and cooldown_seconds >= 0.0:
                self.cooldown_seconds = float(cooldown_seconds)
            logger.info(
                f"AlertDispatcher পলিসি আপডেট: enabled={self.enabled}, "
                f"min_severity={self.min_severity}, cooldown={self.cooldown_seconds}s"
            )
            return self.get_status_summary()

    def update_channel_config(self, channel: str, cfg: dict[str, Any]) -> dict[str, Any]:
        """নির্দিষ্ট চ্যানেলের কনফিগারেশন হালনাগাদ করো"""
        with self._lock:
            provider = self._providers.get(channel.lower())
            if provider is None:
                raise ValueError(f"অজানা অ্যালার্ট চ্যানেল: '{channel}'")
            provider.update_config(cfg)
            logger.info(f"Alert channel '{channel}' updated (enabled={provider.enabled}, configured={provider.is_configured()})")
            return provider.get_public_config()

    def get_channels_status(self) -> list[dict[str, Any]]:
        """সব চ্যানেলের নিরাপদ (মাস্ককৃত) কনফিগারেশন তালিকা"""
        with self._lock:
            return [p.get_public_config() for p in self._providers.values()]

    def get_status_summary(self) -> dict[str, Any]:
        """ডিসপ্যাচারের সার্বিক কনফিগারেশন ও পরিসংখ্যান"""
        with self._lock:
            logs = list(self._audit_logs)
            delivered = sum(1 for r in logs if r.status == DeliveryStatus.DELIVERED)
            failed = sum(1 for r in logs if r.status == DeliveryStatus.FAILED)
            active_channels = [name for name, p in self._providers.items() if p.is_ready]
            return {
                "enabled": self.enabled,
                "min_severity": self.min_severity,
                "cooldown_seconds": self.cooldown_seconds,
                "max_retries": self.max_retries,
                "active_channels": active_channels,
                "active_channels_count": len(active_channels),
                "total_dispatched": len(logs),
                "delivered_count": delivered,
                "failed_count": failed,
                "channels": [p.get_public_config() for p in self._providers.values()],
            }

    def get_audit_logs(
        self,
        limit: int = 50,
        channel: str | None = None,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        """সাম্প্রতিক ডেলিভারি অডিট লগ"""
        with self._lock:
            items = list(reversed(self._audit_logs))
        if channel and channel.upper() != "ALL":
            items = [i for i in items if i.channel.lower() == channel.lower()]
        if status and status.upper() != "ALL":
            items = [i for i in items if i.status.value.upper() == status.upper()]
        return [i.to_dict() for i in items[:limit]]

    async def _record_result(self, result: AlertDeliveryResult) -> None:
        with self._lock:
            self._audit_logs.append(result)
            callbacks = list(self._audit_callbacks)

        for cb in callbacks:
            try:
                maybe_coro = cb(result)
                if asyncio.iscoroutine(maybe_coro):
                    await maybe_coro
            except Exception as exc:
                logger.error(f"Alert audit callback error: {exc}")

    async def _send_with_retry(
        self,
        provider: BaseAlertProvider,
        payload: AlertPayload,
        force: bool = False,
    ) -> AlertDeliveryResult:
        """কুলডাউন চেক ও এক্সপোনেনশিয়াল ব্যাকঅফ রিট্রাই সহ অ্যালার্ট পাঠাও"""
        ch = provider.channel_name
        cooldown_key = (ch, payload.camera_id, payload.event_type)
        now = time.time()

        if not force and self.cooldown_seconds > 0:
            with self._lock:
                last_sent = self._cooldown_map.get(cooldown_key)
                if last_sent is not None and (now - last_sent) < self.cooldown_seconds:
                    remaining = round(self.cooldown_seconds - (now - last_sent), 1)
                    res = AlertDeliveryResult(
                        incident_id=payload.incident_id,
                        camera_id=payload.camera_id,
                        event_type=payload.event_type,
                        severity=payload.severity,
                        channel=ch,
                        status=DeliveryStatus.SKIPPED_COOLDOWN,
                        recipient="rate-limited",
                        attempts=0,
                        error_message=f"Cooldown active ({remaining}s remaining)",
                        summary=payload.ai_summary[:240],
                        is_test=payload.is_test,
                    )
                    await self._record_result(res)
                    return res

        if not provider.is_configured():
            res = await provider.send(payload)
            await self._record_result(res)
            return res

        last_result: AlertDeliveryResult | None = None
        max_attempts = 1 + max(0, self.max_retries)

        for attempt in range(1, max_attempts + 1):
            last_result = await provider.send(payload)
            last_result.attempts = attempt
            if last_result.status == DeliveryStatus.DELIVERED:
                if not force:
                    with self._lock:
                        self._cooldown_map[cooldown_key] = time.time()
                logger.info(
                    f"📨 Alert DELIVERED [{ch}] | Incident #{payload.incident_id} | "
                    f"Attempts={attempt} | Latency={last_result.latency_ms:.0f}ms"
                )
                await self._record_result(last_result)
                return last_result

            if attempt < max_attempts:
                backoff = self.retry_base_delay * (2 ** (attempt - 1))
                logger.warning(
                    f"Alert retry [{ch}] attempt {attempt}/{max_attempts} failed "
                    f"({last_result.error_message}). Retrying in {backoff:.2f}s..."
                )
                await asyncio.sleep(backoff)

        assert last_result is not None
        logger.error(
            f"❌ Alert FAILED [{ch}] after {last_result.attempts} attempts | "
            f"Incident #{payload.incident_id} | Error: {last_result.error_message}"
        )
        await self._record_result(last_result)
        return last_result

    async def dispatch_payload(
        self,
        payload: AlertPayload,
        channels: list[str] | None = None,
        force: bool = False,
    ) -> list[AlertDeliveryResult]:
        """সব সক্রিয় চ্যানেলে সমান্তরালে অ্যালার্ট পাঠাও"""
        if not force and not self.enabled:
            logger.debug(f"AlertDispatcher paused; skipping incident #{payload.incident_id}")
            return []

        if not force and not severity_meets_threshold(payload.severity, self.min_severity):
            logger.debug(
                f"Incident #{payload.incident_id} severity '{payload.severity}' "
                f"< min_severity '{self.min_severity}', skipping external dispatch."
            )
            return []

        with self._lock:
            if channels:
                targets = [
                    self._providers[c.lower()]
                    for c in channels
                    if c.lower() in self._providers
                ]
            else:
                targets = [p for p in self._providers.values() if p.enabled]

        if not targets:
            return []

        tasks = [self._send_with_retry(provider, payload, force=force) for provider in targets]
        results = await asyncio.gather(*tasks, return_exceptions=False)
        return list(results)

    async def dispatch_incident(
        self,
        incident: Incident,
        camera_name: str = "Main Camera",
        ai_summary: str = "",
    ) -> list[AlertDeliveryResult]:
        """ডোমেইন Incident থেকে AlertPayload তৈরি করে ডিসপ্যাচ করো"""
        payload = AlertPayload.from_incident(
            incident=incident,
            camera_name=camera_name,
            ai_summary=ai_summary,
            is_test=False,
        )
        return await self.dispatch_payload(payload)

    async def send_test_alert(self, channel: str | None = None) -> list[AlertDeliveryResult]:
        """অ্যাডমিন প্যানেল থেকে লাইভ টেস্ট অ্যালার্ট পাঠিয়ে ডেলিভারি পরীক্ষা করো"""
        test_id = f"test_{uuid.uuid4().hex[:6]}"
        payload = AlertPayload(
            incident_id=test_id,
            camera_id="cam_001",
            camera_name="Main Campus Gate / Test Diagnostics",
            event_type="fall_detected",
            severity="critical",
            status="OPEN",
            track_id=1,
            confidence=0.98,
            duration_seconds=3.0,
            ai_summary=(
                "Dekhbal.ai অ্যালার্ট ডিসপ্যাচার ডায়াগনস্টিক টেস্ট: "
                "এটি সিস্টেমের লাইভ নোটিফিকেশন ও কানেক্টিভিটি যাচাই করার একটি পরীক্ষামূলক সতর্কবার্তা।"
            ),
            is_test=True,
        )

        target_channels = [channel.lower()] if channel and channel.lower() != "all" else None
        if target_channels:
            with self._lock:
                for c in target_channels:
                    if c not in self._providers:
                        raise ValueError(f"অজানা অ্যালার্ট চ্যানেল: '{c}'")
        else:
            # 'all' মোডে কেবল সক্রিয় (বা অন্তত কনফিগার করা) চ্যানেলগুলো পরীক্ষা করো
            with self._lock:
                target_channels = [
                    name for name, p in self._providers.items() if p.enabled or p.is_configured()
                ]
                if not target_channels:
                    target_channels = list(self._providers.keys())

        return await self.dispatch_payload(payload, channels=target_channels, force=True)
