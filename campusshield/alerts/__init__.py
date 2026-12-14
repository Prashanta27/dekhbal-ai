"""Dekhbal.ai — Multi-Channel Alert Dispatcher Package (Phase 17)"""

from campusshield.alerts.dispatcher import AlertDispatcher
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
    mask_secret,
    severity_meets_threshold,
)

__all__ = [
    "AlertDispatcher",
    "AlertDeliveryResult",
    "AlertPayload",
    "BaseAlertProvider",
    "DeliveryStatus",
    "EmailAlertProvider",
    "SlackAlertProvider",
    "TelegramAlertProvider",
    "WebhookAlertProvider",
    "mask_secret",
    "severity_meets_threshold",
]
