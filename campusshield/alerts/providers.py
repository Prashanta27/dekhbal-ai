"""Dekhbal.ai — Multi-Channel Alert Providers (Phase 17)

Production-grade asynchronous alert delivery providers:
  1. WebhookAlertProvider (HTTP POST JSON + HMAC-SHA256 signature verification header)
  2. SlackAlertProvider (Rich Slack attachment / Block Kit message)
  3. TelegramAlertProvider (Telegram Bot API sendMessage / sendPhoto)
  4. EmailAlertProvider (Non-blocking SMTP/TLS multipart HTML + snapshot attachment)
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import html
import json
import smtplib
import time
from abc import ABC, abstractmethod
from email.mime.image import MIMEImage
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from typing import Any

import httpx
from loguru import logger

from campusshield.alerts.schema import AlertDeliveryResult, AlertPayload, DeliveryStatus, mask_secret
from campusshield.config.settings import settings


class BaseAlertProvider(ABC):
    """সব অ্যালার্ট চ্যানেল প্রোভাইডারের বেস ক্লাস"""

    channel_name: str = "base"

    def __init__(self, enabled: bool = False, timeout_seconds: float | None = None):
        self.enabled = enabled
        self.timeout_seconds = timeout_seconds or settings.alert.timeout_seconds

    @abstractmethod
    def is_configured(self) -> bool:
        """প্রয়োজনীয় ক্রেডেনশিয়াল বা URL কনফিগার করা আছে কি না"""
        ...

    @abstractmethod
    async def send(self, payload: AlertPayload) -> AlertDeliveryResult:
        """অ্যালার্ট পাঠাও এবং বিস্তারিত ডেলিভারি রেজাল্ট রিটার্ন করো"""
        ...

    @abstractmethod
    def get_public_config(self) -> dict[str, Any]:
        """সিক্রেট মাস্ক করে ফ্রন্টএন্ড/API-এর জন্য নিরাপদ কনফিগারেশন রিটার্ন করো"""
        ...

    @abstractmethod
    def get_raw_config(self) -> dict[str, Any]:
        """ডাটাবেজে পারসিস্ট করার জন্য পূর্ণাঙ্গ কনফিগারেশন"""
        ...

    @abstractmethod
    def update_config(self, cfg: dict[str, Any]) -> None:
        """রানটাইমে চ্যানেল কনফিগারেশন হালনাগাদ করো (ফাঁকা সিক্রেট পুরনো মান সংরক্ষণ করবে)"""
        ...

    @property
    def is_ready(self) -> bool:
        return bool(self.enabled and self.is_configured())

    def _build_result(
        self,
        payload: AlertPayload,
        status: DeliveryStatus,
        recipient: str = "",
        attempts: int = 1,
        latency_ms: float = 0.0,
        http_status: int | None = None,
        error_message: str | None = None,
    ) -> AlertDeliveryResult:
        return AlertDeliveryResult(
            incident_id=payload.incident_id,
            camera_id=payload.camera_id,
            event_type=payload.event_type,
            severity=payload.severity,
            channel=self.channel_name,
            status=status,
            recipient=recipient,
            attempts=attempts,
            latency_ms=latency_ms,
            http_status=http_status,
            error_message=error_message,
            summary=payload.ai_summary[:240],
            is_test=payload.is_test,
        )


class WebhookAlertProvider(BaseAlertProvider):
    """Generic HTTP POST JSON Webhook with optional HMAC-SHA256 signing"""

    channel_name = "webhook"

    def __init__(
        self,
        enabled: bool | None = None,
        webhook_url: str | None = None,
        webhook_secret: str | None = None,
        timeout_seconds: float | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        super().__init__(
            enabled=settings.alert.webhook_enabled if enabled is None else enabled,
            timeout_seconds=timeout_seconds,
        )
        self.webhook_url = (webhook_url if webhook_url is not None else settings.alert.webhook_url).strip()
        self.webhook_secret = webhook_secret if webhook_secret is not None else settings.alert.webhook_secret
        self._transport = transport

    def is_configured(self) -> bool:
        return bool(self.webhook_url and self.webhook_url.startswith(("http://", "https://")))

    def get_public_config(self) -> dict[str, Any]:
        return {
            "channel": self.channel_name,
            "enabled": self.enabled,
            "configured": self.is_configured(),
            "webhook_url": self.webhook_url,
            "has_secret": bool(self.webhook_secret),
            "webhook_secret_masked": mask_secret(self.webhook_secret),
        }

    def get_raw_config(self) -> dict[str, Any]:
        return {
            "webhook_url": self.webhook_url,
            "webhook_secret": self.webhook_secret,
        }

    def update_config(self, cfg: dict[str, Any]) -> None:
        if "enabled" in cfg and cfg["enabled"] is not None:
            self.enabled = bool(cfg["enabled"])
        if "webhook_url" in cfg and cfg["webhook_url"] is not None:
            self.webhook_url = str(cfg["webhook_url"]).strip()
        if cfg.get("webhook_secret"):
            self.webhook_secret = str(cfg["webhook_secret"]).strip()

    async def send(self, payload: AlertPayload) -> AlertDeliveryResult:
        if not self.is_configured():
            return self._build_result(
                payload, DeliveryStatus.FAILED, recipient="unconfigured",
                error_message="Webhook URL কনফিগার করা নেই অথবা বৈধ http/https URL নয়",
            )

        body_dict = {
            "source": "Dekhbal.ai",
            "event": "incident.alert",
            "data": payload.to_dict(),
        }
        body_bytes = json.dumps(body_dict, ensure_ascii=False, separators=(",", ":")).encode("utf-8")

        headers = {
            "Content-Type": "application/json",
            "User-Agent": "Dekhbal-AlertDispatcher/1.0",
            "X-Dekhbal-Event": payload.event_type,
            "X-Dekhbal-Severity": payload.severity,
        }
        if self.webhook_secret:
            sig = hmac.new(self.webhook_secret.encode("utf-8"), body_bytes, hashlib.sha256).hexdigest()
            headers["X-Dekhbal-Signature"] = f"sha256={sig}"

        start = time.perf_counter()
        try:
            client_kwargs: dict[str, Any] = {"timeout": self.timeout_seconds}
            if self._transport is not None:
                client_kwargs["transport"] = self._transport
            async with httpx.AsyncClient(**client_kwargs) as client:
                resp = await client.post(self.webhook_url, content=body_bytes, headers=headers)
            latency_ms = (time.perf_counter() - start) * 1000.0

            if 200 <= resp.status_code < 300:
                return self._build_result(
                    payload, DeliveryStatus.DELIVERED,
                    recipient=self.webhook_url, latency_ms=latency_ms, http_status=resp.status_code,
                )
            return self._build_result(
                payload, DeliveryStatus.FAILED,
                recipient=self.webhook_url, latency_ms=latency_ms, http_status=resp.status_code,
                error_message=f"HTTP {resp.status_code}: {resp.text[:200]}",
            )
        except Exception as exc:
            latency_ms = (time.perf_counter() - start) * 1000.0
            return self._build_result(
                payload, DeliveryStatus.FAILED,
                recipient=self.webhook_url, latency_ms=latency_ms, error_message=str(exc),
            )


class SlackAlertProvider(BaseAlertProvider):
    """Slack Incoming Webhook Alert Provider"""

    channel_name = "slack"

    def __init__(
        self,
        enabled: bool | None = None,
        slack_webhook_url: str | None = None,
        timeout_seconds: float | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        super().__init__(
            enabled=settings.alert.slack_enabled if enabled is None else enabled,
            timeout_seconds=timeout_seconds,
        )
        self.slack_webhook_url = (
            slack_webhook_url if slack_webhook_url is not None else settings.alert.slack_webhook_url
        ).strip()
        self._transport = transport

    def is_configured(self) -> bool:
        return bool(self.slack_webhook_url and self.slack_webhook_url.startswith(("http://", "https://")))

    def get_public_config(self) -> dict[str, Any]:
        return {
            "channel": self.channel_name,
            "enabled": self.enabled,
            "configured": self.is_configured(),
            "has_webhook_url": bool(self.slack_webhook_url),
            "slack_webhook_url_masked": mask_secret(self.slack_webhook_url, visible_tail=8),
        }

    def get_raw_config(self) -> dict[str, Any]:
        return {"slack_webhook_url": self.slack_webhook_url}

    def update_config(self, cfg: dict[str, Any]) -> None:
        if "enabled" in cfg and cfg["enabled"] is not None:
            self.enabled = bool(cfg["enabled"])
        if cfg.get("slack_webhook_url"):
            self.slack_webhook_url = str(cfg["slack_webhook_url"]).strip()

    async def send(self, payload: AlertPayload) -> AlertDeliveryResult:
        if not self.is_configured():
            return self._build_result(
                payload, DeliveryStatus.FAILED, recipient="unconfigured",
                error_message="Slack Webhook URL কনফিগার করা নেই",
            )

        color = "#E11D48" if payload.severity == "critical" else "#F59E0B" if payload.severity == "high" else "#3B82F6"
        track_str = f"Track #{payload.track_id}" if payload.track_id is not None else "Scene-wide"
        slack_body = {
            "text": f"{payload.severity_emoji} *Dekhbal.ai Alert — {payload.event_title}*",
            "attachments": [
                {
                    "color": color,
                    "blocks": [
                        {
                            "type": "section",
                            "text": {
                                "type": "mrkdwn",
                                "text": (
                                    f"*{payload.severity_emoji} {payload.event_title}*\n"
                                    f"{payload.ai_summary}"
                                ),
                            },
                        },
                        {
                            "type": "section",
                            "fields": [
                                {"type": "mrkdwn", "text": f"*Incident ID:*\n`#{payload.incident_id}`"},
                                {"type": "mrkdwn", "text": f"*Camera:*\n{payload.camera_name} (`{payload.camera_id}`)"},
                                {"type": "mrkdwn", "text": f"*Severity:*\n`{payload.severity.upper()}`"},
                                {"type": "mrkdwn", "text": f"*Target / Confidence:*\n{track_str} ({payload.confidence:.0%})"},
                            ],
                        },
                    ],
                }
            ],
        }

        start = time.perf_counter()
        try:
            client_kwargs: dict[str, Any] = {"timeout": self.timeout_seconds}
            if self._transport is not None:
                client_kwargs["transport"] = self._transport
            async with httpx.AsyncClient(**client_kwargs) as client:
                resp = await client.post(self.slack_webhook_url, json=slack_body)
            latency_ms = (time.perf_counter() - start) * 1000.0

            if 200 <= resp.status_code < 300:
                return self._build_result(
                    payload, DeliveryStatus.DELIVERED,
                    recipient="Slack Channel", latency_ms=latency_ms, http_status=resp.status_code,
                )
            return self._build_result(
                payload, DeliveryStatus.FAILED,
                recipient="Slack Channel", latency_ms=latency_ms, http_status=resp.status_code,
                error_message=f"Slack HTTP {resp.status_code}: {resp.text[:200]}",
            )
        except Exception as exc:
            latency_ms = (time.perf_counter() - start) * 1000.0
            return self._build_result(
                payload, DeliveryStatus.FAILED,
                recipient="Slack Channel", latency_ms=latency_ms, error_message=str(exc),
            )


class TelegramAlertProvider(BaseAlertProvider):
    """Telegram Bot API Alert Provider (supports text + optional snapshot photo)"""

    channel_name = "telegram"

    def __init__(
        self,
        enabled: bool | None = None,
        bot_token: str | None = None,
        chat_id: str | None = None,
        timeout_seconds: float | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        api_base: str = "https://api.telegram.org",
    ):
        super().__init__(
            enabled=settings.alert.telegram_enabled if enabled is None else enabled,
            timeout_seconds=timeout_seconds,
        )
        self.bot_token = (bot_token if bot_token is not None else settings.alert.telegram_bot_token).strip()
        self.chat_id = (chat_id if chat_id is not None else settings.alert.telegram_chat_id).strip()
        self._transport = transport
        self.api_base = api_base.rstrip("/")

    def is_configured(self) -> bool:
        return bool(self.bot_token and self.chat_id)

    def get_public_config(self) -> dict[str, Any]:
        return {
            "channel": self.channel_name,
            "enabled": self.enabled,
            "configured": self.is_configured(),
            "chat_id": self.chat_id,
            "has_bot_token": bool(self.bot_token),
            "bot_token_masked": mask_secret(self.bot_token),
        }

    def get_raw_config(self) -> dict[str, Any]:
        return {
            "telegram_bot_token": self.bot_token,
            "telegram_chat_id": self.chat_id,
        }

    def update_config(self, cfg: dict[str, Any]) -> None:
        if "enabled" in cfg and cfg["enabled"] is not None:
            self.enabled = bool(cfg["enabled"])
        if "telegram_chat_id" in cfg and cfg["telegram_chat_id"] is not None:
            self.chat_id = str(cfg["telegram_chat_id"]).strip()
        if cfg.get("telegram_bot_token"):
            self.bot_token = str(cfg["telegram_bot_token"]).strip()

    async def send(self, payload: AlertPayload) -> AlertDeliveryResult:
        if not self.is_configured():
            return self._build_result(
                payload, DeliveryStatus.FAILED, recipient="unconfigured",
                error_message="Telegram Bot Token অথবা Chat ID কনফিগার করা নেই",
            )

        text_msg = (
            f"{payload.severity_emoji} <b>Dekhbal.ai — {html.escape(payload.event_title)}</b>\n\n"
            f"<b>Incident:</b> <code>#{html.escape(payload.incident_id)}</code>\n"
            f"<b>Camera:</b> {html.escape(payload.camera_name)} (<code>{html.escape(payload.camera_id)}</code>)\n"
            f"<b>Severity:</b> <code>{html.escape(payload.severity.upper())}</code> | "
            f"<b>Confidence:</b> {payload.confidence:.0%}\n"
            f"<b>Time:</b> {time.strftime('%H:%M:%S', time.localtime(payload.timestamp))}\n\n"
            f"<i>{html.escape(payload.ai_summary)}</i>"
        )

        snap_file: Path | None = None
        if payload.snapshot_path:
            candidate = Path(payload.snapshot_path.lstrip("/"))
            if candidate.exists() and candidate.is_file():
                snap_file = candidate

        start = time.perf_counter()
        try:
            client_kwargs: dict[str, Any] = {"timeout": self.timeout_seconds}
            if self._transport is not None:
                client_kwargs["transport"] = self._transport

            async with httpx.AsyncClient(**client_kwargs) as client:
                if snap_file is not None and len(text_msg) <= 1000:
                    url = f"{self.api_base}/bot{self.bot_token}/sendPhoto"
                    with open(snap_file, "rb") as f:
                        files = {"photo": (snap_file.name, f, "image/jpeg")}
                        data = {"chat_id": self.chat_id, "caption": text_msg, "parse_mode": "HTML"}
                        resp = await client.post(url, data=data, files=files)
                else:
                    url = f"{self.api_base}/bot{self.bot_token}/sendMessage"
                    resp = await client.post(
                        url,
                        json={
                            "chat_id": self.chat_id,
                            "text": text_msg,
                            "parse_mode": "HTML",
                            "disable_web_page_preview": True,
                        },
                    )
            latency_ms = (time.perf_counter() - start) * 1000.0

            if 200 <= resp.status_code < 300:
                return self._build_result(
                    payload, DeliveryStatus.DELIVERED,
                    recipient=f"chat:{self.chat_id}", latency_ms=latency_ms, http_status=resp.status_code,
                )
            return self._build_result(
                payload, DeliveryStatus.FAILED,
                recipient=f"chat:{self.chat_id}", latency_ms=latency_ms, http_status=resp.status_code,
                error_message=f"Telegram HTTP {resp.status_code}: {resp.text[:200]}",
            )
        except Exception as exc:
            latency_ms = (time.perf_counter() - start) * 1000.0
            return self._build_result(
                payload, DeliveryStatus.FAILED,
                recipient=f"chat:{self.chat_id}", latency_ms=latency_ms, error_message=str(exc),
            )


class EmailAlertProvider(BaseAlertProvider):
    """Production SMTP Email Alert Provider (TLS + HTML template + snapshot attachment)"""

    channel_name = "email"

    def __init__(
        self,
        enabled: bool | None = None,
        smtp_host: str | None = None,
        smtp_port: int | None = None,
        smtp_username: str | None = None,
        smtp_password: str | None = None,
        smtp_use_tls: bool | None = None,
        email_from: str | None = None,
        email_recipients: list[str] | None = None,
        timeout_seconds: float | None = None,
    ):
        super().__init__(
            enabled=settings.alert.email_enabled if enabled is None else enabled,
            timeout_seconds=timeout_seconds,
        )
        self.smtp_host = (smtp_host if smtp_host is not None else settings.alert.smtp_host).strip()
        self.smtp_port = int(smtp_port if smtp_port is not None else settings.alert.smtp_port)
        self.smtp_username = (smtp_username if smtp_username is not None else settings.alert.smtp_username).strip()
        self.smtp_password = smtp_password if smtp_password is not None else settings.alert.smtp_password
        self.smtp_use_tls = settings.alert.smtp_use_tls if smtp_use_tls is None else bool(smtp_use_tls)
        self.email_from = (email_from if email_from is not None else settings.alert.email_from).strip()
        self.email_recipients = list(
            email_recipients if email_recipients is not None else settings.alert.email_recipients
        )

    def is_configured(self) -> bool:
        return bool(self.smtp_host and self.email_from and len(self.email_recipients) > 0)

    def get_public_config(self) -> dict[str, Any]:
        return {
            "channel": self.channel_name,
            "enabled": self.enabled,
            "configured": self.is_configured(),
            "smtp_host": self.smtp_host,
            "smtp_port": self.smtp_port,
            "smtp_username": self.smtp_username,
            "has_password": bool(self.smtp_password),
            "smtp_password_masked": mask_secret(self.smtp_password),
            "smtp_use_tls": self.smtp_use_tls,
            "email_from": self.email_from,
            "email_recipients": self.email_recipients,
        }

    def get_raw_config(self) -> dict[str, Any]:
        return {
            "smtp_host": self.smtp_host,
            "smtp_port": self.smtp_port,
            "smtp_username": self.smtp_username,
            "smtp_password": self.smtp_password,
            "smtp_use_tls": self.smtp_use_tls,
            "email_from": self.email_from,
            "email_recipients": self.email_recipients,
        }

    def update_config(self, cfg: dict[str, Any]) -> None:
        if "enabled" in cfg and cfg["enabled"] is not None:
            self.enabled = bool(cfg["enabled"])
        if "smtp_host" in cfg and cfg["smtp_host"] is not None:
            self.smtp_host = str(cfg["smtp_host"]).strip()
        if "smtp_port" in cfg and cfg["smtp_port"] is not None:
            self.smtp_port = int(cfg["smtp_port"])
        if "smtp_username" in cfg and cfg["smtp_username"] is not None:
            self.smtp_username = str(cfg["smtp_username"]).strip()
        if cfg.get("smtp_password"):
            self.smtp_password = str(cfg["smtp_password"])
        if "smtp_use_tls" in cfg and cfg["smtp_use_tls"] is not None:
            self.smtp_use_tls = bool(cfg["smtp_use_tls"])
        if "email_from" in cfg and cfg["email_from"] is not None:
            self.email_from = str(cfg["email_from"]).strip()
        if "email_recipients" in cfg and cfg["email_recipients"] is not None:
            raw_rec = cfg["email_recipients"]
            if isinstance(raw_rec, str):
                self.email_recipients = [r.strip() for r in raw_rec.split(",") if r.strip()]
            elif isinstance(raw_rec, list):
                self.email_recipients = [str(r).strip() for r in raw_rec if str(r).strip()]

    def _build_mime_message(self, payload: AlertPayload) -> MIMEMultipart:
        msg = MIMEMultipart("related")
        msg["Subject"] = f"{payload.severity_emoji} [{payload.severity.upper()}] Dekhbal.ai: {payload.event_title}"
        msg["From"] = self.email_from
        msg["To"] = ", ".join(self.email_recipients)

        t_str = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(payload.timestamp))
        plain_body = (
            f"Dekhbal.ai Security Alert\n"
            f"Event: {payload.event_title}\n"
            f"Incident ID: #{payload.incident_id}\n"
            f"Camera: {payload.camera_name} ({payload.camera_id})\n"
            f"Severity: {payload.severity.upper()} | Confidence: {payload.confidence:.0%}\n"
            f"Time: {t_str}\n\n"
            f"Summary:\n{payload.ai_summary}\n"
        )

        badge_color = "#dc2626" if payload.severity == "critical" else "#d97706"
        html_body = f"""
        <div style="font-family:Segoe UI,Arial,sans-serif;max-width:600px;margin:auto;background:#0f172a;color:#e2e8f0;border-radius:12px;overflow:hidden;border:1px solid #1e293b;">
          <div style="background:{badge_color};padding:16px 20px;color:#ffffff;">
            <h2 style="margin:0;font-size:18px;">{payload.severity_emoji} {html.escape(payload.event_title)}</h2>
            <p style="margin:4px 0 0;font-size:12px;opacity:0.9;">Dekhbal.ai Command Center &bull; {html.escape(t_str)}</p>
          </div>
          <div style="padding:20px;">
            <p style="font-size:14px;line-height:1.6;color:#f8fafc;">{html.escape(payload.ai_summary)}</p>
            <table style="width:100%;border-collapse:collapse;font-size:13px;margin-top:14px;">
              <tr><td style="padding:6px 0;color:#94a3b8;">Incident ID</td><td style="padding:6px 0;font-family:monospace;">#{html.escape(payload.incident_id)}</td></tr>
              <tr><td style="padding:6px 0;color:#94a3b8;">Camera</td><td style="padding:6px 0;">{html.escape(payload.camera_name)} ({html.escape(payload.camera_id)})</td></tr>
              <tr><td style="padding:6px 0;color:#94a3b8;">Severity</td><td style="padding:6px 0;text-transform:uppercase;font-weight:bold;">{html.escape(payload.severity)}</td></tr>
              <tr><td style="padding:6px 0;color:#94a3b8;">Confidence</td><td style="padding:6px 0;">{payload.confidence:.0%}</td></tr>
            </table>
          </div>
        </div>
        """

        alt = MIMEMultipart("alternative")
        alt.attach(MIMEText(plain_body, "plain", "utf-8"))
        alt.attach(MIMEText(html_body, "html", "utf-8"))
        msg.attach(alt)

        if payload.snapshot_path:
            snap_file = Path(payload.snapshot_path.lstrip("/"))
            if snap_file.exists() and snap_file.is_file():
                try:
                    with open(snap_file, "rb") as f:
                        img = MIMEImage(f.read(), name=snap_file.name)
                        img.add_header("Content-Disposition", "attachment", filename=snap_file.name)
                        msg.attach(img)
                except Exception as img_err:
                    logger.debug(f"Email snapshot attach warning: {img_err}")

        return msg

    def _send_sync(self, msg: MIMEMultipart) -> None:
        if self.smtp_port == 465:
            with smtplib.SMTP_SSL(self.smtp_host, self.smtp_port, timeout=self.timeout_seconds) as server:
                if self.smtp_username and self.smtp_password:
                    server.login(self.smtp_username, self.smtp_password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=self.timeout_seconds) as server:
                if self.smtp_use_tls:
                    server.starttls()
                if self.smtp_username and self.smtp_password:
                    server.login(self.smtp_username, self.smtp_password)
                server.send_message(msg)

    async def send(self, payload: AlertPayload) -> AlertDeliveryResult:
        if not self.is_configured():
            return self._build_result(
                payload, DeliveryStatus.FAILED, recipient="unconfigured",
                error_message="SMTP হোস্ট বা প্রাপকের ইমেইল ঠিকানা কনফিগার করা নেই",
            )

        msg = self._build_mime_message(payload)
        recipients_str = ", ".join(self.email_recipients)
        start = time.perf_counter()
        try:
            await asyncio.to_thread(self._send_sync, msg)
            latency_ms = (time.perf_counter() - start) * 1000.0
            return self._build_result(
                payload, DeliveryStatus.DELIVERED,
                recipient=recipients_str, latency_ms=latency_ms,
            )
        except Exception as exc:
            latency_ms = (time.perf_counter() - start) * 1000.0
            return self._build_result(
                payload, DeliveryStatus.FAILED,
                recipient=recipients_str, latency_ms=latency_ms, error_message=str(exc),
            )
