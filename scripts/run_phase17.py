#!/usr/bin/env python3
"""Dekhbal.ai — Phase 17 Verification Script (Multi-Channel Alert Dispatcher & Audit Logs)

Production-grade end-to-end checks:
1. Unit checks: Severity gating, HMAC-SHA256 Webhook signing, retry backoff, cooldown rate limiting
2. Mocked Slack, Telegram & SMTP Email delivery + secret preservation on partial update
3. SQLite/PostgreSQL persistence of AlertAuditLogModel & AlertChannelConfigModel
4. FastAPI REST endpoints (/api/alerts/channels, /api/alerts/settings, /api/alerts/test, /api/alerts/logs)
"""

import asyncio
import sys
import uuid
from pathlib import Path

import httpx
from fastapi.testclient import TestClient
from loguru import logger

# Windows কনসোলে UTF-8 এনকোডিং ফিক্স
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

from campusshield.alerts import (
    AlertDispatcher,
    AlertPayload,
    DeliveryStatus,
    WebhookAlertProvider,
)
from campusshield.api.app import alert_dispatcher, app
from campusshield.database.connection import async_session_maker, init_db
from campusshield.database.repository import AlertAuditRepository, AlertChannelConfigRepository
from campusshield.tests.test_alert_dispatcher import (
    test_severity_and_secret_masking,
    test_slack_telegram_and_email_providers,
    test_webhook_hmac_and_retry,
)


def test_unit_behaviors() -> bool:
    """ধাপ ১: সেভিয়ারিটি গেট, HMAC সাইনিং, রিট্রাই ও কুলডাউন পরীক্ষা"""
    logger.info("\n[ধাপ ১] AlertDispatcher ইউনিট ও প্রোটোকল পরীক্ষা...")
    test_severity_and_secret_masking()
    test_webhook_hmac_and_retry()
    test_slack_telegram_and_email_providers()
    logger.info("  ✓ Webhook HMAC-SHA256, Retry Backoff, Cooldown, Slack, Telegram ও Email যাচাই সফল")
    return True


def test_database_alert_persistence() -> bool:
    """ধাপ ২: অ্যালার্ট অডিট লগ ও চ্যানেল কনফিগ ডাটাবেজ পারসিসটেন্স"""
    logger.info("\n[ধাপ ২] AlertAuditLogModel ও AlertChannelConfigModel ডাটাবেজ পরীক্ষা...")

    async def _run():
        await init_db()
        async with async_session_maker() as session:
            saved_cfg = await AlertChannelConfigRepository.save_config(
                session=session,
                channel="webhook",
                enabled=False,
                config_json={"webhook_url": "https://example.test/hook", "webhook_secret": ""},
            )
            assert saved_cfg.channel == "webhook"

            test_deliv_id = f"verify_deliv_17_{uuid.uuid4().hex[:6]}"
            audit = await AlertAuditRepository.create(
                session=session,
                delivery_id=test_deliv_id,
                incident_id="inc_phase17_db",
                camera_id="cam_001",
                event_type="fall_detected",
                severity="critical",
                channel="webhook",
                status="DELIVERED",
                recipient="https://example.test/hook",
                attempts=1,
                latency_ms=24.5,
                http_status=200,
                summary="Phase 17 DB verification audit log",
                is_test=True,
            )
            assert audit.id == test_deliv_id

            logs = await AlertAuditRepository.get_recent(session, limit=10, channel="webhook")
            assert any(l.id == test_deliv_id for l in logs)
            stats = await AlertAuditRepository.get_stats(session)
            assert stats["total"] >= 1

    asyncio.run(_run())
    logger.info("  ✓ AlertAuditLog ও ChannelConfig ডাটাবেজ পারসিসটেন্স সফল")
    return True


def test_fastapi_alert_endpoints() -> bool:
    """ধাপ ৩: FastAPI Alert Endpoints (/channels, /settings, /test, /logs) লাইভ পরীক্ষা"""
    logger.info("\n[ধাপ ৩] FastAPI Alert Dispatcher এন্ডপয়েন্টস পরীক্ষা...")

    # লাইভ টেস্টের জন্য অ্যাপের webhook প্রোভাইডারে MockTransport যুক্ত করে আসল টেস্ট রান
    orig_provider = alert_dispatcher.get_provider("webhook")
    orig_enabled = orig_provider.enabled if orig_provider else False
    orig_url = getattr(orig_provider, "webhook_url", "")

    def mock_ok(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"received": True})

    mock_webhook = WebhookAlertProvider(
        enabled=True,
        webhook_url="https://mock.campusshield.local/webhook",
        webhook_secret="phase17_secret_key",
        transport=httpx.MockTransport(mock_ok),
    )
    alert_dispatcher.register_provider(mock_webhook)

    try:
        client = TestClient(app)

        # ক) GET /api/alerts/channels
        r1 = client.get("/api/alerts/channels")
        assert r1.status_code == 200, r1.text
        d1 = r1.json()
        assert "channels" in d1 and len(d1["channels"]) == 4
        # সিক্রেট মাস্ক নিশ্চিতকরণ
        wh = next(c for c in d1["channels"] if c["channel"] == "webhook")
        assert wh["has_secret"] is True
        assert wh["webhook_secret_masked"].endswith("_key")
        assert "phase17_secret_key" not in str(d1)
        logger.info("  ✓ GET /api/alerts/channels সফল ও সিক্রেট মাস্কিং নিশ্চিত")

        # খ) PUT /api/alerts/settings
        r2 = client.put(
            "/api/alerts/settings",
            json={"enabled": True, "min_severity": "high", "cooldown_seconds": 15},
        )
        assert r2.status_code == 200, r2.text
        assert r2.json()["dispatcher"]["min_severity"] == "high"
        logger.info("  ✓ PUT /api/alerts/settings সফল")

        # গ) POST /api/alerts/test (webhook)
        r3 = client.post("/api/alerts/test", json={"channel": "webhook"})
        assert r3.status_code == 200, r3.text
        res_list = r3.json()["results"]
        assert len(res_list) == 1 and res_list[0]["status"] == "DELIVERED"
        logger.info("  ✓ POST /api/alerts/test (webhook -> DELIVERED) সফল")

        # ঘ) GET /api/alerts/logs
        r4 = client.get("/api/alerts/logs?limit=20&channel=webhook")
        assert r4.status_code == 200, r4.text
        d4 = r4.json()
        assert len(d4["logs"]) >= 1
        assert "stats" in d4
        logger.info("  ✓ GET /api/alerts/logs অডিট ট্রেইল সফল")
    finally:
        # টেস্ট শেষে আসল প্রোভাইডার পুনরুদ্ধার (ক্লিন স্টেট)
        if orig_provider is not None:
            orig_provider.enabled = orig_enabled
            orig_provider.webhook_url = orig_url
            alert_dispatcher.register_provider(orig_provider)

    return True


def main() -> None:
    logger.info("=" * 72)
    logger.info("  Dekhbal.ai — Phase 17: Multi-Channel Alert Dispatcher & Audit Logs")
    logger.info("=" * 72)

    try:
        assert test_unit_behaviors() is True
        assert test_database_alert_persistence() is True
        assert test_fastapi_alert_endpoints() is True

        logger.success(
            "\n🎉 PHASE 17 সম্পূর্ণভাবে ভেরিফাইড ও প্রোডাকশন-রেডি! "
            "(Webhook HMAC + Slack + Telegram + SMTP Email + Cooldown + Retry + DB Audit Logs)"
        )
        sys.exit(0)
    except AssertionError as e:
        logger.error(f"\n❌ Phase 17 ভেরিফিকেশন ব্যর্থ: {e}")
        sys.exit(1)
    except Exception as ex:
        logger.error(f"\n❌ অপ্রত্যাশিত ত্রুটি: {ex}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
