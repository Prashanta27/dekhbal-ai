"""Dekhbal.ai — Central Incident Report Generator (Phase 15)

সার্বিক রিপোর্ট অর্কেস্ট্রেশন, প্রোভাইডার নির্বাচন ও ক্যাশিং।
"""

from __future__ import annotations

from typing import Any, Dict, Optional
from loguru import logger

from campusshield.config.settings import settings
from campusshield.events.incident import Incident
from campusshield.reports.providers import (
    BaseReportProvider,
    MockReportProvider,
    OfflineReportProvider,
    OpenAICompatibleProvider,
)
from campusshield.reports.schema import IncidentReport


class IncidentReportGenerator:
    """সেন্ট্রাল AI ইনসিডেন্ট রিপোর্ট জেনারেটর"""

    def __init__(self):
        self._providers: Dict[str, BaseReportProvider] = {
            "offline": OfflineReportProvider(),
            "mock": MockReportProvider(),
            "ollama": OpenAICompatibleProvider(
                api_base=settings.llm.api_base,
                model=settings.llm.model,
                timeout_seconds=settings.llm.timeout_seconds,
            ),
            "openai": OpenAICompatibleProvider(
                api_base=settings.llm.api_base,
                api_key=settings.llm.api_key,
                model=settings.llm.model,
                timeout_seconds=settings.llm.timeout_seconds,
            ),
        }
        self._reports_cache: Dict[str, IncidentReport] = {}
        logger.info(f"IncidentReportGenerator প্রস্তুত | Default Provider: {settings.llm.provider}")

    def get_provider(self, name: str | None = None) -> BaseReportProvider:
        """নির্দিষ্ট প্রোভাইডার ইনস্ট্যান্স উদ্ধার করো"""
        prov_key = (name or settings.llm.provider).lower()
        if prov_key not in self._providers:
            logger.warning(f"অজানা প্রোভাইডার '{prov_key}', 'offline'-এ ডিফল্ট করা হচ্ছে")
            prov_key = "offline"
        return self._providers[prov_key]

    def register_provider(self, name: str, provider: BaseReportProvider) -> None:
        """কাস্টম প্রোভাইডার রেজিস্টার করো"""
        self._providers[name.lower()] = provider
        logger.info(f"নতুন রিপোর্ট প্রোভাইডার নিবন্ধিত: '{name}'")

    def generate(
        self,
        incident: Incident,
        camera_name: str = "Main Camera",
        provider_name: Optional[str] = None,
        force_regenerate: bool = False,
    ) -> IncidentReport:
        """ইনসিডেন্টের জন্য পূর্ণাঙ্গ AI রিপোর্ট তৈরি বা ক্যাশ থেকে প্রদান করো"""
        inc_id = incident.incident_id
        if not force_regenerate and inc_id in self._reports_cache:
            return self._reports_cache[inc_id]

        provider = self.get_provider(provider_name)
        logger.info(
            f"ইনসিডেন্ট #{inc_id} ({incident.event_type}) এর জন্য রিপোর্ট তৈরি হচ্ছে "
            f"[প্রোভাইডার: {provider.provider_name}]..."
        )

        report = provider.generate_report(incident, camera_name=camera_name)
        self._reports_cache[inc_id] = report

        # ইনসিডেন্ট মেটাডাটাতেও সংরক্ষণ
        incident.metadata["ai_report"] = report.to_dict()

        return report

    def get_report(self, incident_id: str) -> Optional[IncidentReport]:
        """ক্যাশ থেকে নির্দিষ্ট ইনসিডেন্টের রিপোর্ট রিটার্ন করো"""
        return self._reports_cache.get(incident_id)

    def cache_report(self, report: IncidentReport) -> None:
        """বাহ্যিক রিপোর্ট ক্যাশে সংরক্ষণ করো"""
        self._reports_cache[report.incident_id] = report


# গ্লোবাল একক ইনস্ট্যান্স
report_generator = IncidentReportGenerator()
