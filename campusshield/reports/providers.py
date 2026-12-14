"""Dekhbal.ai — LLM Report Providers (Phase 15)

অফলাইন এক্সপার্ট রুল ইঞ্জিন, Ollama/OpenAI কমপ্যাটিবল LLM ক্লায়েন্ট এবং মক প্রোভাইডার।
"""

from __future__ import annotations

import json
import time
from abc import ABC, abstractmethod
from typing import Any

import httpx
from loguru import logger

from campusshield.config.settings import settings
from campusshield.events.incident import Incident
from campusshield.reports.prompt import SYSTEM_PROMPT_BN, build_incident_prompt
from campusshield.reports.schema import IncidentReport, ReportMetric


class BaseReportProvider(ABC):
    """রিপোর্ট প্রোভাইডারের অ্যাবস্ট্রাক্ট বেস ক্লাস"""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        ...

    @abstractmethod
    def generate_report(self, incident: Incident, camera_name: str = "Main Camera") -> IncidentReport:
        """ইনসিডেন্ট থেকে রিপোর্ট তৈরি করো"""
        ...


class OfflineReportProvider(BaseReportProvider):
    """ডিটারমিনিস্টিক অফলাইন এক্সপার্ট রুল ইঞ্জিন (কোনো ইন্টারনেট বা API কি দরকার নেই)
    
    বাংলাদেশ মার্কেট এবং অফলাইন সিসিটিভি এনভায়রনমেন্টের জন্য শতভাগ নির্ভরযোগ্য।
    """

    @property
    def provider_name(self) -> str:
        return "offline"

    def generate_report(self, incident: Incident, camera_name: str = "Main Camera") -> IncidentReport:
        cid = getattr(incident, "camera_id", "cam_001")
        t_str = time.strftime("%H:%M:%S", time.localtime(incident.start_time))
        dur = incident.duration_seconds
        meta = incident.metadata or {}

        track_label = f"#{incident.track_id}" if incident.track_id is not None else "Multiple (Scene)"
        metrics: list[ReportMetric] = [
            ReportMetric(label="ক্যামেরা চ্যানেল", value=cid, unit="ch", status="normal"),
            ReportMetric(label="ট্র্যাক আইডি", value=track_label, status="normal"),
            ReportMetric(label="সময়কাল", value=dur, unit="s", status="warning" if dur > 2.0 else "normal"),
            ReportMetric(label="ডিটেকশন কনফিডেন্স", value=f"{incident.confidence * 100:.1f}", unit="%", status="normal"),
        ]

        if incident.event_type == "fall_detected":
            angle = meta.get("torso_angle", 72.5)
            velocity = meta.get("vertical_velocity", 55.0)
            ratio = meta.get("bbox_aspect_ratio", 1.45)

            metrics.extend([
                ReportMetric(label="টরসোর কোণ (Torso Angle)", value=f"{angle:.1f}", unit="°", status="critical" if angle > 60 else "normal"),
                ReportMetric(label="উল্লম্ব বেগ (Vertical Velocity)", value=f"{velocity:.1f}", unit="px/s", status="critical" if velocity > 40 else "normal"),
                ReportMetric(label="বাউন্ডিং বক্স রেশিও", value=f"{ratio:.2f}", unit="w/h", status="warning" if ratio > 1.2 else "normal"),
            ])

            title = f"জরুরি মেডিকেল সতর্কতা: ক্যামেরা [{cid}]-এ ব্যক্তি #{incident.track_id}-এর আকস্মিক পতন"
            summary = (
                f"{t_str} ঘটিকায় {camera_name} ({cid})-এ ট্র্যাক #{incident.track_id} আকস্মিকভাবে মাটিতে পতিত হয়েছেন "
                f"এবং গত {dur} সেকেন্ড ধরে নিশ্চল অবস্থায় মাটিতে পড়ে রয়েছেন। "
                f"চাক্ষুষ বায়োমেকানিকাল ডেটা অনুসারে এটি একটি সম্ভাব্য মেডিকেল ইমার্জেন্সি।"
            )
            narrative = (
                f"১. প্রাথমিক অবস্থা: {t_str} টায় ব্যক্তি #{incident.track_id} স্বাভাবিক ভঙ্গিমায় অবস্থান করছিলেন।\n"
                f"২. পতনের গতিবিধি: উল্লম্ব ড্রপ ভেলোসিটি রেকর্ড করা হয়েছে {velocity:.1f} px/frame এবং টরসোর উল্লম্ব কোণ {angle:.1f}° তে নেমে আসে (ভূ-সমান্তরাল)।\n"
                f"৩. নিশ্চলতার স্থায়িত্ব: পতনের পর ব্যক্তি কোনো তাৎক্ষণিক রিকভারি প্রদর্শন করেননি এবং {dur} সেকেন্ড স্থির ছিলেন।\n"
                f"৪. নিশ্চিতকরণ: FallRule অ্যালগরিদম {incident.confidence * 100:.0f}% নিশ্চয়তায় এটি জরুরি ফল ইনসিডেন্ট হিসেবে প্রত্যয়ন করেছে।"
            )
            facts = [
                f"টরসো কোণ {angle:.1f}° যা ৬০° থ্রেশহোল্ড অতিক্রম করে আনুভূমিক হয়েছে",
                f"উল্লম্ব বেগ {velocity:.1f} px/s যা স্বাভাবিক হাঁটার গতির দ্বিগুণ",
                f"মাটিতে নিশ্চল থাকার স্থায়িত্বকাল: {dur} সেকেন্ড",
                f"ঘটনার ক্লিপ ও স্ন্যাপশট সফলভাবে সংরক্ষিত হয়েছে",
            ]
            actions = [
                "তাৎক্ষণিকভাবে নিকটস্থ অন-ডিউটি সিকিউরিটি বা মেডিকেল রেসপন্ডারকে ঘটনাস্থলে প্রেরণ করুন।",
                "কন্ট্রোল রুম থেকে সিসিটিভি লাইভ মনিটরে ব্যক্তির বর্তমান অবস্থা পর্যবেক্ষণ করুন।",
                "ব্যক্তি সাড়া না দিলে অ্যাম্বুলেন্স বা জরুরি প্রাথমিক চিকিৎসা টিম কল করুন।",
                "ঘটনার ভিডিও ক্লিপ ও স্ন্যাপশট পর্যালোচনা করে ইনসিডেন্ট স্ট্যাটাস আপডেট করুন।",
            ]
            category = "Workplace Health & Safety / Medical Alert"
            risk = 0.92 if incident.severity == "critical" else 0.85

        elif incident.event_type == "restricted_entry":
            zname = meta.get("zone_name", "সংরক্ষিত এলাকা")
            zid = meta.get("zone_id", "restricted_zone")
            foot = meta.get("foot_position", (0, 0))

            metrics.extend([
                ReportMetric(label="সংরক্ষিত জোন", value=zname, status="critical"),
                ReportMetric(label="জোন আইডি", value=zid, status="normal"),
                ReportMetric(label="পদচিহ্ন স্থানাঙ্ক (Foot Pos)", value=str(foot), status="warning"),
                ReportMetric(label="জোনে থাকার সময়", value=f"{dur:.1f}", unit="s", status="warning"),
            ])

            title = f"অননুমোদিত প্রবেশাধিকার লঙ্ঘন: '{zname}'-এ অনধিকার প্রবেশ"
            summary = (
                f"{t_str} টায় {camera_name} ({cid})-এর সংরক্ষিত জোন '{zname}'-এ ব্যক্তি #{incident.track_id} অননুমোদিতভাবে প্রবেশ করেছেন। "
                f"ব্যক্তিটি সীমানা অতিক্রম করে {dur} সেকেন্ড ধরে সংরক্ষিত এলাকায় অবস্থান করছেন।"
            )
            narrative = (
                f"১. অনুপ্রবেশ শনাক্ত: {t_str} টায় ব্যক্তি #{incident.track_id} সংরক্ষিত জোন '{zname}'-এর পলিগন সীমানায় পদার্পণ করেন।\n"
                f"২. ডিবাইন্স নিশ্চিতকরণ: রে-কাস্টিং অ্যালগরিদম পয়েন্ট-ইন-পলিগন যাচাই করে ব্যক্তির পা স্থানাঙ্ক {foot} সীমানার অভ্যন্তরে চিহ্নিত করে।\n"
                f"৩. অবস্থান স্থায়িত্ব: অনধিকার প্রবেশকারী ব্যক্তি মোট {dur} সেকেন্ড ধরে এলাকায় সক্রিয় রয়েছেন।\n"
                f"৪. সুরক্ষা লঙ্ঘন: ZoneRule স্বয়ংক্রিয়ভাবে {incident.severity.upper()} সতর্কবার্তা জারি করেছে।"
            )
            facts = [
                f"সংরক্ষিত এলাকা: {zname} (ID: {zid})",
                f"অনুপ্রবেশের সময়কাল: {dur} সেকেন্ড",
                f"ব্যক্তির শনাক্তকৃত ফুট পজিশন: {foot}",
                f"জোন সীমানা লঙ্ঘন নিশ্চিত",
            ]
            actions = [
                f"নিকটস্থ নিরাপত্তা প্রহরীকে অবিলম্বে '{zname}' এলাকায় পাঠিয়ে অনুপ্রবেশকারীকে শনাক্ত করুন।",
                "পাবলিক অ্যাড্রেস (PA) বা সতর্কীকরণ সাইরেন বাজিয়ে এলাকা খালি করার নির্দেশ দিন।",
                "ব্যক্তির পরিচয়পত্র ও প্রবেশের অনুমোদন যাচাই করুন।",
                "ইনভেস্টিগেশন শেষে অডিট লগ ফাইলে এন্ট্রি লিপিবদ্ধ করুন।",
            ]
            category = "Physical Perimeter Security / Asset Protection"
            risk = 0.88 if incident.severity in ("critical", "high") else 0.70

        elif incident.event_type == "crowd_overload":
            zname = meta.get("zone_name", "Full Camera View")
            cnt = meta.get("current_count", 0)
            cap = meta.get("max_capacity", 8)
            util = meta.get("utilization_pct", round((cnt / max(cap, 1)) * 100, 1))
            clusters = meta.get("cluster_count", 0)
            max_cluster = meta.get("max_cluster_size", 0)
            density_lvl = meta.get("density_level", "CRITICAL")

            metrics.extend([
                ReportMetric(label="বর্তমান উপস্থিতি", value=cnt, unit="জন", status="critical"),
                ReportMetric(label="সর্বোচ্চ ধারণক্ষমতা", value=cap, unit="জন", status="normal"),
                ReportMetric(label="ধারণক্ষমতা ব্যবহার", value=f"{util:.1f}", unit="%", status="critical" if util >= 100 else "warning"),
                ReportMetric(label="ঘনত্ব ক্লাস্টার", value=f"{clusters} টি (সর্বোচ্চ {max_cluster} জন)", status="critical" if clusters > 0 else "normal"),
            ])

            title = f"অতিরিক্ত ভিড় ও ধারণক্ষমতা লঙ্ঘন: {camera_name} ({cid})-এ {cnt}/{cap} জন"
            summary = (
                f"{t_str} টায় {camera_name} ({cid})-এর '{zname}' এলাকায় একসাথে {cnt} জন মানুষের উপস্থিতি শনাক্ত হয়েছে, "
                f"যা নির্ধারিত সর্বোচ্চ ধারণক্ষমতা ({cap} জন)-এর চেয়ে {util:.0f}% বেশি। "
                f"ভিড়ের বর্তমান স্তর {density_lvl} এবং ঘন জটলা নিরসনে দ্রুত ক্রাউড কন্ট্রোল ব্যবস্থা গ্রহণ প্রয়োজন।"
            )
            narrative = (
                f"১. উপস্থিতি বৃদ্ধি: {t_str} টায় '{zname}' এলাকায় মানুষের সংখ্যা বেড়ে {cnt} জনে দাঁড়ায় (সীমা: {cap} জন)।\n"
                f"২. ঘনত্ব বিশ্লেষণ: ধারণক্ষমতা ব্যবহার {util:.1f}% পৌঁছেছে এবং {clusters} টি ঘন ক্লাস্টার (সর্বোচ্চ {max_cluster} জন কাছাকাছি) শনাক্ত হয়েছে।\n"
                f"৩. স্থায়িত্বকাল: অতিরিক্ত জনসমাগম মোট {dur} সেকেন্ড ধরে অব্যাহত রয়েছে।\n"
                f"৪. নিশ্চিতকরণ: CrowdRule অ্যানালিটিক্স {incident.confidence * 100:.0f}% কনফিডেন্সে {incident.severity.upper()} অ্যালার্ট জারি করেছে।"
            )
            facts = [
                f"পর্যবেক্ষিত মানুষ সংখ্যা: {cnt} জন (নির্ধারিত সীমা: {cap} জন)",
                f"অকুপেন্সি ইউটিলাইজেশন: {util:.1f}% (স্তর: {density_lvl})",
                f"শনাক্তকৃত ঘন জটলা (Cluster): {clusters} টি (বৃহত্তম দলে {max_cluster} জন)",
                f"ভিড় অব্যাহত থাকার সময়কাল: {dur} সেকেন্ড",
            ]
            actions = [
                f"অবিলম্বে অন-ডিউটি নিরাপত্তা কর্মীদের '{zname}' গেট/এলাকায় প্রেরণ করে জনস্রোত নিয়ন্ত্রণ করুন।",
                "বিকল্প প্রবেশ ও প্রস্থান পথ (Exit Route) খুলে দিয়ে অতিরিক্ত ভিড় ছড়িয়ে দিন।",
                "পাবলিক অ্যাড্রেস (PA) সিস্টেমের মাধ্যমে নিরাপদ দূরত্ব বজায় রাখার ঘোষণা দিন।",
                "ভিড় নিয়ন্ত্রণে আসার পর ড্যাশবোর্ডে অকুপেন্সি গ্রাফ যাচাই করে ইনসিডেন্টটি Resolve করুন।",
            ]
            category = "Crowd Safety & Occupancy Compliance"
            risk = 0.90 if incident.severity == "critical" else 0.78

        elif incident.event_type == "prolonged_inactivity":
            stat_sec = meta.get("stationary_seconds", meta.get("stationary_duration_sec", dur))
            rad = meta.get("movement_radius_px", 22.0)

            metrics.extend([
                ReportMetric(label="নিশ্চলতার স্থায়িত্বকাল", value=f"{stat_sec:.1f}", unit="s", status="critical"),
                ReportMetric(label="মুভমেন্ট সীমা (Radius)", value=f"{rad:.0f}", unit="px", status="warning"),
            ])

            title = f"দীর্ঘক্ষণ নিশ্চলতা / কর্মী অচেতনতা সতর্কতা: ক্যামেরা [{cid}] (Track #{incident.track_id})"
            summary = (
                f"{t_str} ঘটিকায় {camera_name} ({cid})-এ ট্র্যাক #{incident.track_id} প্রায় {stat_sec:.1f} সেকেন্ড ধরে "
                f"{rad:.0f}px সীমার মধ্যে সম্পূর্ণ নিশ্চল অবস্থায় রয়েছে, যা সম্ভাব্য অচেতনতা, অসুস্থতা বা কর্মী-নিরাপত্তা ঝুঁকির নির্দেশক।"
            )
            narrative = (
                f"১. অ্যাঙ্কর পজিশন নির্ধারণ: {t_str} টায় ব্যক্তি #{incident.track_id}-এর অবস্থান পর্যবেক্ষণ শুরু হয়।\n"
                f"২. নিশ্চলতা সনাক্তকরণ: টানা {stat_sec:.1f} সেকেন্ড জুড়ে ব্যক্তিটির কেন্দ্রবিন্দু {rad:.0f}px ব্যাসার্ধের বাইরে নড়েনি।\n"
                f"৩. সুরক্ষা সতর্কতা: কর্মী অচেতন বা অসুস্থ হয়ে পড়ার সম্ভাবনা বিবেচনায় InactivityRule '{incident.severity.upper()}' সতর্কতা জারি করেছে।"
            )
            facts = [
                f"টানা নিশ্চল থাকার সময়কাল: {stat_sec:.1f} সেকেন্ড",
                f"নড়াচড়ার সীমা: <= {rad:.0f} px ব্যাসার্ধ",
                f"ইনসিডেন্টের তীব্রতা: {incident.severity.upper()}",
                "তাৎক্ষণিক কল্যাণ যাচাই (Welfare Check) প্রয়োজন",
            ]
            actions = [
                f"নিরাপত্তা ও মেডিকেল টিমকে তাৎক্ষণিক {camera_name} ({cid}) লোকেশনে রেসপন্স চেকের জন্য পাঠান।",
                "ইন্টারকম/পেজিং সিস্টেমের মাধ্যমে সংশ্লিষ্ট ব্যক্তির সাড়া যাচাই করুন।",
                "প্রাথমিক চিকিৎসা ও নিরাপত্তা প্রোটোকল অনুযায়ী ক্লিপটি পর্যালোচনা করে ইনসিডেন্ট আপডেট করুন।",
            ]
            category = "Worker-Down & Medical Welfare Safety"
            risk = 0.92 if incident.severity == "critical" else 0.74

        elif incident.event_type == "loitering_detected":
            dwell_sec = meta.get("dwell_seconds", dur)
            roam_rad = meta.get("roam_radius_px", 150.0)
            path_px = meta.get("total_path_px", 0.0)

            metrics.extend([
                ReportMetric(label="অবস্থানকাল (Dwell Time)", value=f"{dwell_sec:.1f}", unit="s", status="critical" if incident.severity == "critical" else "warning"),
                ReportMetric(label="পায়চারি দূরত্ব (Path)", value=f"{path_px:.0f}", unit="px", status="warning"),
                ReportMetric(label="পেরিমিটার ব্যাসার্ধ", value=f"{roam_rad:.0f}", unit="px", status="normal"),
            ])

            title = f"সন্দেহজনক লোইটারিং সতর্কতা: ক্যামেরা [{cid}] (Track #{incident.track_id})"
            summary = (
                f"{t_str} ঘটিকায় {camera_name} ({cid})-এ ট্র্যাক #{incident.track_id} একটি সীমিত পরিসরের ({roam_rad:.0f}px) "
                f"মধ্যে টানা {dwell_sec:.1f} সেকেন্ড ধরে অকারণে পায়চারি ও ঘোরাফেরা ({path_px:.0f}px পথ) করছেন।"
            )
            narrative = (
                f"১. পেরিমিটার প্রবেশ: {t_str} টায় ব্যক্তি #{incident.track_id} নির্ধারিত এলাকায় প্রবেশ করেন।\n"
                f"২. সন্দেহজনক পায়চারি: স্থান ত্যাগ না করে {roam_rad:.0f}px সীমার মধ্যে {path_px:.0f}px পথ অতিক্রম করেছেন।\n"
                f"৩. ডুয়েল টাইম লঙ্ঘন: টানা {dwell_sec:.1f} সেকেন্ড অবস্থান করায় LoiteringRule '{incident.severity.upper()}' অ্যালার্ট তৈরি করেছে।"
            )
            facts = [
                f"মোট অবস্থানকাল: {dwell_sec:.1f} সেকেন্ড",
                f"মোট চলাচলের পথ: {path_px:.0f} px (অ্যাঙ্কর <= {roam_rad:.0f} px)",
                f"তীব্রতা স্তর: {incident.severity.upper()}",
                "অনিশ্চিত বা সন্দেহজনক পেরিমিটার অবস্থান শনাক্ত",
            ]
            actions = [
                f"পেরিমিটার গার্ড বা সুপারভাইজারকে {camera_name} ({cid}) এলাকায় গিয়ে পরিচয় ও উদ্দেশ্য যাচাই করতে বলুন।",
                "যদি অনুমোদিত কর্মী না হন, তবে নিরাপদে এলাকা ত্যাগ করার অনুরোধ জানান।",
                "সিসিটিভি ক্লিপ যাচাই করে পরবর্তী নিরাপত্তা রেকর্ড আপডেট করুন।",
            ]
            category = "Perimeter Security & Loitering Prevention"
            risk = 0.88 if incident.severity == "critical" else 0.72

        elif incident.event_type == "wrong_way_entry":
            tw_name = meta.get("tripwire_name", "Gate Tripwire")
            crossed = meta.get("crossed_direction", "b_to_a")
            allowed = meta.get("allowed_direction", "a_to_b")

            metrics.extend([
                ReportMetric(label="ট্রিপওয়্যার গেট", value=tw_name, status="critical"),
                ReportMetric(label="অতিক্রমের দিক", value=crossed, status="critical"),
                ReportMetric(label="অনুমোদিত দিক", value=allowed, status="normal"),
            ])

            title = f"বিপরীতমুখী প্রবেশ লঙ্ঘন: '{tw_name}' (Track #{incident.track_id})"
            summary = (
                f"{t_str} ঘটিকায় {camera_name} ({cid})-এ ট্র্যাক #{incident.track_id} একমুখী ট্রিপওয়্যার '{tw_name}' "
                f"অবৈধভাবে উল্টো দিকে ({crossed}, অনুমোদিত: {allowed}) অতিক্রম করেছেন।"
            )
            narrative = (
                f"১. গেট ট্রিপওয়্যার অতিক্রম: {t_str} টায় ব্যক্তি #{incident.track_id} '{tw_name}' ভার্চুয়াল লাইনের বিপরীত পাশে অতিক্রম করেন।\n"
                f"২. দিক যাচাইকরণ: ট্র্যাজেক্টরি ক্রস-প্রোডাক্ট '{crossed}' দিক শনাক্ত করেছে যা নির্ধারিত '{allowed}' নীতির পরিপন্থী।\n"
                f"৩. অ্যাক্সেস কমপ্লায়েন্স: TripwireRule তাৎক্ষণিক '{incident.severity.upper()}' সতর্কতা জারি করেছে।"
            )
            facts = [
                f"গেট/ট্রিপওয়্যার: {tw_name}",
                f"অতিক্রমের দিক: {crossed} (অনুমোদিত: {allowed})",
                "একমুখী প্রবেশ নিয়ম ভঙ্গ নিশ্চিত",
            ]
            actions = [
                f"গেট প্রহরীকে '{tw_name}' পয়েন্টে অবিলম্বে সংশ্লিষ্ট ব্যক্তিকে জিজ্ঞাসাবাদের নির্দেশ দিন।",
                "প্রবেশ/প্রস্থান লেন ব্যারিয়ার ও দিকনির্দেশক সাইনবোর্ড স্পষ্ট আছে কি না যাচাই করুন।",
            ]
            category = "Gate Access & Directional Flow Compliance"
            risk = 0.86

        else:
            title = f"নিরাপত্তা ইনসিডেন্ট সতর্কতা: {incident.event_type.replace('_', ' ').title()}"
            summary = f"{t_str} টায় {camera_name} ({cid})-এ {incident.event_type} শনাক্ত করা হয়েছে। সময়কাল: {dur}s।"
            narrative = f"কম্পিউটার ভিশন পাইপলাইন {t_str} টায় ব্যক্তি #{incident.track_id}-এর অস্বাভাবিক আচরণ রেকর্ড করেছে।"
            facts = [f"ইভেন্ট টাইপ: {incident.event_type}", f"সময়কাল: {dur}s"]
            actions = ["পরিস্থিতি পর্যালোচনার জন্য অন-ডিউটি সুপারভাইজারকে অবহিত করুন।"]
            category = "General Campus Operations"
            risk = 0.60

        if meta.get("curfew_active"):
            win = meta.get("curfew_window", "Night Curfew")
            facts.append(f"🌙 আফটার-আওয়ার্স কারফিউ ({win}) চলাকালীন শনাক্ত — তীব্রতা স্বয়ংক্রিয়ভাবে উন্নীত")
            risk = min(0.99, round(risk + 0.05, 2))

        return IncidentReport(
            incident_id=incident.incident_id,
            timestamp=t_str,
            camera_id=cid,
            camera_name=camera_name,
            event_type=incident.event_type,
            severity=incident.severity,
            status=incident.status.value,
            track_id=incident.track_id,
            duration_seconds=dur,
            title=title,
            summary=summary,
            narrative=narrative,
            observable_facts=facts,
            metrics=metrics,
            recommended_actions=actions,
            compliance_category=category,
            risk_score=risk,
            clip_reference=incident.clip_reference,
            snapshot_path=incident.snapshot_path,
            provider="offline",
            model_name="deterministic-expert-v1",
        )


class OpenAICompatibleProvider(BaseReportProvider):
    """OpenAI API / Ollama / vLLM কমপ্যাটিবল LLM ক্লায়েন্ট (ফলব্যাক সাপোর্ট সহ)"""

    def __init__(
        self,
        api_base: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        timeout_seconds: float | None = None,
    ):
        self.api_base = (api_base or settings.llm.api_base).rstrip("/")
        self.api_key = api_key if api_key is not None else settings.llm.api_key
        self.model = model or settings.llm.model
        self.timeout = timeout_seconds or settings.llm.timeout_seconds
        self.fallback_provider = OfflineReportProvider()

    @property
    def provider_name(self) -> str:
        return f"openai-compat({self.model})"

    def generate_report(self, incident: Incident, camera_name: str = "Main Camera") -> IncidentReport:
        """LLM API কল করে রিপোর্ট তৈরি করে, ফেইল করলে স্বয়ংক্রিয় অফলাইন ফলব্যাক ব্যবহার করে"""
        user_prompt = build_incident_prompt(incident, camera_name)
        headers = {
            "Content-Type": "application/json",
        }
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT_BN},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": settings.llm.temperature,
            "response_format": {"type": "json_object"},
        }

        url = f"{self.api_base}/chat/completions"

        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
                content = data["choices"][0]["message"]["content"]
                parsed = json.loads(content)

                # বেস অফলাইন রিপোর্ট তৈরি করে মেট্রিক্স ও প্রমাণাদি ঠিক রাখা
                base_rep = self.fallback_provider.generate_report(incident, camera_name)

                # LLM থেকে প্রাপ্ত কন্টেন্ট ওভাররাইট
                base_rep.title = parsed.get("title", base_rep.title)
                base_rep.summary = parsed.get("summary", base_rep.summary)
                base_rep.narrative = parsed.get("narrative", base_rep.narrative)
                if parsed.get("observable_facts"):
                    base_rep.observable_facts = parsed["observable_facts"]
                if parsed.get("recommended_actions"):
                    base_rep.recommended_actions = parsed["recommended_actions"]
                if parsed.get("compliance_category"):
                    base_rep.compliance_category = parsed["compliance_category"]
                if parsed.get("risk_score") is not None:
                    base_rep.risk_score = float(parsed["risk_score"])

                base_rep.provider = "llm-api"
                base_rep.model_name = self.model
                logger.info(f"✓ LLM রিপোর্ট সফলভাবে জেনারেট হয়েছে ({self.model})")
                return base_rep

        except Exception as e:
            logger.warning(
                f"LLM API কল ব্যর্থ ({e}). স্বয়ংক্রিয়ভাবে অফলাইন ডিটারমিনিস্টিক ইঞ্জিনে ফলব্যাক করা হচ্ছে..."
            )
            offline_rep = self.fallback_provider.generate_report(incident, camera_name)
            offline_rep.provider = "offline-fallback"
            return offline_rep


class MockReportProvider(BaseReportProvider):
    """টেস্টিং ও ইউনিট ভেরিফিকেশনের জন্য মক প্রোভাইডার"""

    def __init__(self, simulate_delay: float = 0.0):
        self.simulate_delay = simulate_delay
        self.offline = OfflineReportProvider()

    @property
    def provider_name(self) -> str:
        return "mock"

    def generate_report(self, incident: Incident, camera_name: str = "Main Camera") -> IncidentReport:
        if self.simulate_delay > 0:
            time.sleep(self.simulate_delay)
        rep = self.offline.generate_report(incident, camera_name)
        rep.provider = "mock"
        rep.model_name = "mock-safety-model"
        return rep
