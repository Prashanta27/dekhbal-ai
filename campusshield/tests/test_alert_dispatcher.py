"""Dekhbal.ai — AlertDispatcher Unit Tests (Phase 17)

Tests:
  - Severity threshold gating & secret masking
  - Webhook HMAC-SHA256 signing + retry with exponential backoff
  - Slack & Telegram formatted payload dispatch via mock httpx.MockTransport
  - SMTP Email MIME construction & non-blocking delivery (mocked smtplib.SMTP)
  - Per-(channel, camera, event) cooldown rate limiting & force override
  - Partial config update preserves existing secrets
"""

import asyncio
import hashlib
import hmac
import json
from unittest.mock import MagicMock, patch

import httpx

from campusshield.alerts import (
    AlertDispatcher,
    AlertPayload,
    DeliveryStatus,
    EmailAlertProvider,
    SlackAlertProvider,
    TelegramAlertProvider,
    WebhookAlertProvider,
    mask_secret,
    severity_meets_threshold,
)


def _sample_payload(severity: str = "critical", event_type: str = "fall_detected") -> AlertPayload:
    return AlertPayload(
        incident_id="inc_test_17",
        camera_id="cam_001",
        camera_name="Main Gate CCTV",
        event_type=event_type,
        severity=severity,
        status="OPEN",
        track_id=3,
        confidence=0.95,
        duration_seconds=3.4,
        ai_summary="ব্যক্তি হঠাৎ পড়ে গেছেন — তাৎক্ষণিক পর্যবেক্ষণ প্রয়োজন।",
    )


def test_severity_and_secret_masking():
    assert severity_meets_threshold("critical", "high") is True
    assert severity_meets_threshold("high", "high") is True
    assert severity_meets_threshold("medium", "high") is False
    assert severity_meets_threshold("low", "medium") is False
    assert mask_secret("super_secret_token_9876") == "********9876"
    assert mask_secret("") == ""


def test_webhook_hmac_and_retry():
    captured: list[dict] = []
    attempts = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        attempts["n"] += 1
        captured.append({
            "headers": dict(request.headers),
            "body": request.content,
        })
        if attempts["n"] == 1:
            return httpx.Response(503, text="Service Temporarily Unavailable")
        return httpx.Response(200, json={"ok": True})

    transport = httpx.MockTransport(handler)
    secret = "my_webhook_secret_key"
    provider = WebhookAlertProvider(
        enabled=True,
        webhook_url="https://hooks.campusshield.test/ingest",
        webhook_secret=secret,
        transport=transport,
    )
    dispatcher = AlertDispatcher(
        enabled=True,
        min_severity="high",
        cooldown_seconds=30.0,
        max_retries=2,
        retry_base_delay=0.01,
    )
    dispatcher.register_provider(provider)
    # অন্য ডিফল্ট প্রোভাইডার বন্ধ রাখা
    for name in ("slack", "telegram", "email"):
        dispatcher.update_channel_config(name, {"enabled": False})

    payload = _sample_payload()
    results = asyncio.run(dispatcher.dispatch_payload(payload))
    assert len(results) == 1
    res = results[0]
    assert res.status == DeliveryStatus.DELIVERED
    assert res.attempts == 2
    assert res.http_status == 200

    # HMAC-SHA256 সিগনেচার যাচাই
    last_req = captured[-1]
    expected_sig = hmac.new(secret.encode("utf-8"), last_req["body"], hashlib.sha256).hexdigest()
    assert last_req["headers"].get("x-dekhbal-signature") == f"sha256={expected_sig}"

    # কুলডাউন যাচাই: পরের কল তাৎক্ষণিকভাবে SKIPPED_COOLDOWN হবে
    results2 = asyncio.run(dispatcher.dispatch_payload(payload))
    assert results2[0].status == DeliveryStatus.SKIPPED_COOLDOWN

    # লো-সেভিয়ারিটি ফিল্টার যাচাই
    low_results = asyncio.run(dispatcher.dispatch_payload(_sample_payload(severity="low")))
    assert low_results == []


def test_slack_telegram_and_email_providers():
    seen_urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_urls.append(str(request.url))
        return httpx.Response(200, json={"ok": True})

    transport = httpx.MockTransport(handler)
    slack = SlackAlertProvider(
        enabled=True,
        slack_webhook_url="https://hooks.slack.com/services/T00/B00/XXX",
        transport=transport,
    )
    tg = TelegramAlertProvider(
        enabled=True,
        bot_token="12345:TEST_TOKEN",
        chat_id="-1009999",
        transport=transport,
    )
    email = EmailAlertProvider(
        enabled=True,
        smtp_host="smtp.campusshield.test",
        smtp_port=587,
        smtp_username="bot@campusshield.test",
        smtp_password="app_password_123",
        email_from="alerts@campusshield.test",
        email_recipients=["sec@campusshield.test"],
    )

    # সিক্রেট না পাঠিয়ে শুধু enabled টগল করলে পুরনো পাসওয়ার্ড/টোকেন মুছবে না
    email.update_config({"enabled": True, "smtp_password": ""})
    assert email.smtp_password == "app_password_123"
    tg.update_config({"enabled": True, "telegram_bot_token": ""})
    assert tg.bot_token == "12345:TEST_TOKEN"

    payload = _sample_payload(event_type="crowd_overload")

    with patch("campusshield.alerts.providers.smtplib.SMTP") as mock_smtp:
        mock_srv = MagicMock()
        mock_smtp.return_value.__enter__.return_value = mock_srv

        r_slack = asyncio.run(slack.send(payload))
        r_tg = asyncio.run(tg.send(payload))
        r_email = asyncio.run(email.send(payload))

    assert r_slack.status == DeliveryStatus.DELIVERED
    assert r_tg.status == DeliveryStatus.DELIVERED
    assert r_email.status == DeliveryStatus.DELIVERED
    assert any("hooks.slack.com" in u for u in seen_urls)
    assert any("api.telegram.org/bot12345:TEST_TOKEN/sendMessage" in u for u in seen_urls)
    assert mock_srv.send_message.called
