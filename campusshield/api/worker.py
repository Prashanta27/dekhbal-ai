"""Dekhbal.ai — Multi-Camera Background Video Pipeline Worker

Plan Part 9, 10 & 14 (Phase 8 & Phase 14):
  - কনকারেন্ট মাল্টি-ক্যামেরা আর্কিটেকচার (একসাথে ২-৪টি লাইভ ক্যামেরা স্ট্রিম প্রসেসিং)
  - প্রতিটি ক্যামেরার জন্য ডেডিকেটেড থ্রেড (SingleCameraPipeline)
  - থ্রেড-সেফ ক্যামেরা সিলেকশন, লাইভ MJPEG স্ট্রিমিং ও ইনসিডেন্ট অ্যাট্রিবিউশন
  - সেন্ট্রাল ইভেন্ট হাব ও ডাটাবেজ নোটিফিকেশন
"""

from __future__ import annotations

import collections
import threading
import time
from pathlib import Path
from typing import Any, Callable

import cv2
import numpy as np
from loguru import logger

from campusshield.config.settings import settings
from campusshield.cv.multi_camera import SingleCameraPipeline
from campusshield.cv.privacy import PrivacyShield
from campusshield.events.incident import Incident, IncidentStatus
from campusshield.events.rules.crowd_rule import CrowdZone
from campusshield.events.rules.zone_rule import Zone
from campusshield.events.sla import SLAMonitor
from campusshield.reports.generator import report_generator
from campusshield.reports.schema import IncidentReport
from campusshield.security import CurfewManager, EmergencyCommandManager
from campusshield.storage.custody import EvidenceCustodyManager


class VideoPipelineWorker:
    """মাল্টি-ক্যামেরা ভিডিও প্রসেসিং ওয়ার্কার ও সেন্ট্রাল ম্যানেজার।

    একাধিক ক্যামেরা (cam_001, cam_002, cam_003 ইত্যাদি) সমান্তরালে প্রসেস করে
    এবং প্রতিটি ক্যামেরার জন্য লাইভ MJPEG স্ট্রিম ও ইনসিডেন্ট আপডেট প্রদান করে।
    """

    def __init__(
        self,
        source_uri: str | int | None = None,
        camera_id: str = "cam_001",
        camera_name: str = "Main Campus Gate / Courtyard",
        loop_video: bool = True,
        frame_skip: int | None = None,
    ):
        self.default_camera_id = camera_id
        self.default_camera_name = camera_name
        self.default_source_uri = source_uri or settings.api.default_source
        self.loop_video = loop_video
        self.frame_skip = frame_skip if frame_skip is not None else settings.video.frame_skip

        self._lock = threading.RLock()
        self._incident_callbacks: list[Callable[[Incident], None]] = []

        # মাল্টি-ক্যামেরা পাইপলাইন ডিকশনারি {camera_id: SingleCameraPipeline}
        self._pipelines: dict[str, SingleCameraPipeline] = {}
        # Phase 21: শেয়ার্ড প্রাইভেসি শিল্ড (সব ক্যামেরায় তাৎক্ষণিক কার্যকর)
        self.privacy_shield = PrivacyShield()
        # Phase 22: আফটার-আওয়ার্স কারফিউ শিডিউল ম্যানেজার
        self.curfew_manager = CurfewManager()
        # Phase 23: ক্রিপ্টোগ্রাফিক এভিডেন্স চেইন-অব-কাস্টডি ভল্ট
        self.custody_manager = EvidenceCustodyManager()
        # Phase 24: ইনসিডেন্ট SLA ওয়াচডগ ও ইভাকুয়েশন/লকডাউন কমান্ড
        self.sla_monitor = SLAMonitor()
        self.emergency_manager = EmergencyCommandManager()

        # ক্যামেরা ডিফল্ট ইনিশিয়ালাইজেশন — জোনসমূহ এডমিন নিজ পছন্দে সক্রিয় করবে (কোনো হার্ডকোডেড জোন ডিফল্ট থাকবে না)
        # ১. ক্যামেরা ১: মেইন ক্যাম্পাস গেট (ডিফল্ট)
        self.add_camera(
            camera_id=self.default_camera_id,
            name=self.default_camera_name,
            source_uri=self.default_source_uri,
            source_type="mp4" if isinstance(self.default_source_uri, str) and not self.default_source_uri.isdigit() and not self.default_source_uri.startswith("rtsp") else "webcam",
            zones=[],
            auto_start=False,
        )

        max_cams = int(getattr(settings.api, "max_cameras", 0) or 0)
        bench_dir = Path(settings.models_dir).parent / "output" / "benchmarks"

        # ২. ক্যামেরা ২: কেমিক্যাল ল্যাব ও রেস্ট্রিক্টেড বে (মাল্টি-ক্যামেরা স্ট্রিম)
        if max_cams == 0 or max_cams >= 2:
            cam2_src = bench_dir / "zone_intrusion.mp4"
            if not cam2_src.exists():
                cam2_src = self.default_source_uri

            self.add_camera(
                camera_id="cam_002",
                name="Chemical Lab / Danger Bay",
                source_uri=str(cam2_src),
                source_type="mp4",
                zones=[],
                auto_start=False,
            )

        # ৩. ক্যামেরা ৩: করিডোর ও সিঁড়ি (মাল্টি-ক্যামেরা স্ট্রিম)
        if max_cams == 0 or max_cams >= 3:
            cam3_src = bench_dir / "fall_forward.mp4"
            if not cam3_src.exists():
                cam3_src = self.default_source_uri

            self.add_camera(
                camera_id="cam_003",
                name="North Corridor / Stairs",
                source_uri=str(cam3_src),
                source_type="mp4",
                zones=[],
                auto_start=False,
            )

    # ──────────────────────────────────────────────────────────
    # ব্যাকওয়ার্ড কম্প্যাটিবিলিটি প্রোপার্টিজ (Phase 8-13 API সাপোর্টের জন্য)
    # ──────────────────────────────────────────────────────────

    @property
    def default_pipeline(self) -> SingleCameraPipeline:
        return self._pipelines[self.default_camera_id]

    @property
    def tracker(self):
        return self.default_pipeline.tracker

    @property
    def pose_estimator(self):
        return self.default_pipeline.pose_estimator

    @property
    def fall_rule(self):
        return self.default_pipeline.fall_rule

    @property
    def zone_rule(self):
        return self.default_pipeline.zone_rule

    @property
    def crowd_rule(self):
        return self.default_pipeline.crowd_rule

    @property
    def event_engine(self):
        return self.default_pipeline.event_engine

    @property
    def state_manager(self):
        return self.default_pipeline.state_manager

    @property
    def clip_recorder(self):
        return self.default_pipeline.clip_recorder

    @property
    def camera_id(self) -> str:
        return self.default_camera_id

    @property
    def camera_name(self) -> str:
        return self.default_camera_name

    @property
    def zones(self) -> list[Zone]:
        return self.default_pipeline.zones

    # ──────────────────────────────────────────────────────────
    # মাল্টি-ক্যামেরা লাইফসাইকেল মেথডস
    # ──────────────────────────────────────────────────────────

    def add_camera(
        self,
        camera_id: str,
        name: str,
        source_uri: str | int,
        source_type: str = "mp4",
        zones: list[Zone] | None = None,
        auto_start: bool = True,
    ) -> SingleCameraPipeline:
        """নতুন ক্যামেরা যোগ করো এবং প্রয়োজনে সাথে সাথে চালু করো"""
        with self._lock:
            if camera_id in self._pipelines:
                logger.info(f"ক্যামেরা '{camera_id}' ইতিমধ্যে উপস্থিত। আপডেট হচ্ছে...")
                pipe = self._pipelines[camera_id]
                pipe.name = name
                pipe.source_uri = source_uri
                pipe.source_type = source_type
                if zones:
                    pipe.zones = zones
                return pipe

            pipeline = SingleCameraPipeline(
                camera_id=camera_id,
                name=name,
                source_uri=source_uri,
                source_type=source_type,
                zones=zones,
                frame_skip=self.frame_skip,
                loop_video=self.loop_video,
                on_incident_hub_callback=self._on_hub_incident,
                privacy_shield=self.privacy_shield,
                custody_manager=self.custody_manager,
            )
            self._pipelines[camera_id] = pipeline
            logger.info(f"ক্যামেরা রেজিস্টার সম্পন্ন: {camera_id} ('{name}')")

        if auto_start:
            pipeline.start()

        return pipeline

    def update_camera_source(
        self,
        camera_id: str,
        source_uri: str | int,
        source_type: str | None = None,
        name: str | None = None,
    ) -> dict[str, Any]:
        """চলমান ক্যামেরার সোর্স পরিবর্তন করো (ভিডিও ফাইল, মোবাইল ক্যামেরা, বা সিসিটিভি)"""
        with self._lock:
            pipe = self._pipelines.get(camera_id)
            if not pipe:
                raise ValueError(f"Camera '{camera_id}' পাওয়া যায়নি")

        pipe.change_source(source_uri=source_uri, source_type=source_type, name=name)
        return pipe.get_status()

    def remove_camera(self, camera_id: str) -> bool:
        """ক্যামেরা থামাও এবং রিমুভ করো"""
        with self._lock:
            pipe = self._pipelines.pop(camera_id, None)
        if pipe:
            pipe.destroy()
            logger.info(f"ক্যামেরা '{camera_id}' সফলভাবে রিমুভ করা হয়েছে")
            return True
        return False

    def start(self, camera_id: str | None = None) -> None:
        """সবগুলো ক্যামেরা বা নির্দিষ্ট ক্যামেরা চালু করো"""
        with self._lock:
            pipes = list(self._pipelines.values()) if camera_id is None else [self._pipelines[camera_id]]

        logger.info(f"মাল্টি-ক্যামেরা স্টার্ট আহ্বান করা হয়েছে ({len(pipes)}টি ক্যামেরা)...")
        for p in pipes:
            p.start()

    def stop(self, camera_id: str | None = None) -> None:
        """সবগুলো ক্যামেরা বা নির্দিষ্ট ক্যামেরা বন্ধ করো"""
        with self._lock:
            pipes = list(self._pipelines.values()) if camera_id is None else [self._pipelines.get(camera_id)]

        for p in pipes:
            if p:
                p.stop()

    @property
    def is_running(self) -> bool:
        """যেকোনো ক্যামেরা পাইপলাইন সক্রিয় থাকলে True"""
        with self._lock:
            return any(p.is_running for p in self._pipelines.values())

    def register_incident_callback(self, cb: Callable[[Incident], None]) -> None:
        """নতুন ইনসিডেন্ট এলে কল করার জন্য গ্লোবাল কলব্যাক যোগ করো"""
        with self._lock:
            self._incident_callbacks.append(cb)

    def _on_hub_incident(self, incident: Incident, camera_id: str) -> None:
        """যেকোনো ক্যামেরা থেকে ইনসিডেন্ট এলে সেন্ট্রাল লিসেনারদের ব্রডকাস্ট করো"""
        self.curfew_manager.apply_to_incident(incident)
        with self._lock:
            callbacks = list(self._incident_callbacks)
        for cb in callbacks:
            try:
                cb(incident)
            except Exception as err:
                logger.error(f"Error in hub incident callback: {err}")

    # ──────────────────────────────────────────────────────────
    # ডেটা গেটার ও স্ট্রিমিং মেথডস
    # ──────────────────────────────────────────────────────────

    def get_latest_frame_jpeg(self, camera_id: str | None = None) -> bytes | None:
        """নির্দিষ্ট ক্যামেরা বা ডিফল্ট ক্যামেরার লাইভ ফ্রেমের JPEG বাইটস"""
        cid = camera_id or self.default_camera_id
        with self._lock:
            pipe = self._pipelines.get(cid)

        if pipe is not None:
            return pipe.get_latest_frame_jpeg()

        # ফলব্যাক: প্রথম যেকোনো সক্রিয় পাইপলাইনের ফ্রেম
        with self._lock:
            for p in self._pipelines.values():
                frame = p.get_latest_frame_jpeg()
                if frame is not None:
                    return frame
        return None

    def get_latest_raw_snapshot(self, camera_id: str) -> tuple[bytes | None, tuple[int, int]]:
        """ভিজ্যুয়াল জোন এডিটরের জন্য পরিষ্কার র-ফ্রেম JPEG এবং রেজোলিউশন"""
        with self._lock:
            pipe = self._pipelines.get(camera_id)
        if pipe is None:
            raise ValueError(f"Camera '{camera_id}' পাওয়া যায়নি")
        return pipe.get_latest_raw_snapshot()

    def restart_camera(self, camera_id: str) -> dict[str, Any]:
        """আটকে যাওয়া বা অফলাইন ক্যামেরা স্ট্রিম রিস্টার্ট করো (Phase 19)"""
        with self._lock:
            pipe = self._pipelines.get(camera_id)
            if pipe is None:
                raise ValueError(f"Camera '{camera_id}' পাওয়া যায়নি")
        pipe.stop(timeout=2.0)
        pipe.start()
        return pipe.get_health_detail()

    def get_camera_fleet_health(self, stall_threshold_sec: float = 10.0) -> dict[str, Any]:
        """সকল ক্যামেরার বিস্তারিত হেলথ ওয়াচডগ ও ফ্লিট স্ট্যাটাস (Phase 19)"""
        with self._lock:
            details = [p.get_health_detail(stall_threshold_sec=stall_threshold_sec) for p in self._pipelines.values()]

        counts = collections.Counter(d["health_status"] for d in details)
        return {
            "summary": {
                "total": len(details),
                "online": counts.get("ONLINE", 0),
                "initializing": counts.get("INITIALIZING", 0),
                "degraded": counts.get("DEGRADED", 0),
                "offline": counts.get("OFFLINE", 0),
                "stopped": counts.get("STOPPED", 0),
            },
            "cameras": details,
            "timestamp": time.time(),
        }

    def get_cameras(self) -> list[dict[str, Any]]:
        """সব সক্রিয় ক্যামেরার লাইভ স্ট্যাটাস ও মেটাডাটা"""
        with self._lock:
            return [p.get_status() for p in self._pipelines.values()]

    def get_camera(self, camera_id: str) -> dict[str, Any] | None:
        """নির্দিষ্ট ক্যামেরার তথ্য"""
        with self._lock:
            p = self._pipelines.get(camera_id)
            return p.get_status() if p else None

    def get_health(self) -> dict[str, Any]:
        """সিস্টেম সামগ্রিক স্বাস্থ্য ও পার-ক্যামেরা মেট্রিক্স"""
        with self._lock:
            cams_status = [p.get_status() for p in self._pipelines.values()]
            total_cams = len(cams_status)
            active_cams = sum(1 for c in cams_status if c["is_active"])
            total_fps = sum(c["fps"] for c in cams_status)
            total_frames = sum(c["frames_processed"] for c in cams_status)
            total_tracks = sum(c["active_tracks"] for c in cams_status)
            total_active_incs = sum(c["active_incidents"] for c in cams_status)

            all_incs_count = sum(len(p.event_engine.all_incidents) for p in self._pipelines.values())
            all_clips_saved = sum(p.clip_recorder.clips_saved_count for p in self._pipelines.values())
            all_snaps_saved = sum(p.clip_recorder.snapshots_saved_count for p in self._pipelines.values())
            total_occupancy = sum(c.get("occupancy", {}).get("current_count", 0) for c in cams_status)
            peak_occupancy = max((c.get("occupancy", {}).get("peak_count", 0) for c in cams_status), default=0)
            crowd_alerts = sum(1 for c in cams_status if c.get("occupancy", {}).get("is_overloaded"))

        return {
            "status": "ok",
            "project": settings.project_name,
            "version": settings.version,
            "worker_running": active_cams > 0,
            "total_cameras": total_cams,
            "active_cameras": active_cams,
            "fps": round(total_fps, 1),
            "frames_processed": total_frames,
            "active_tracks": total_tracks,
            "total_occupancy": total_occupancy,
            "peak_occupancy": peak_occupancy,
            "crowd_alerts_active": crowd_alerts,
            "active_incidents": total_active_incs,
            "total_incidents": all_incs_count,
            "clips_saved": all_clips_saved,
            "snapshots_saved": all_snaps_saved,
            "cameras": cams_status,
            "timestamp": time.time(),
        }

    def get_incidents(
        self,
        camera_id: str | None = None,
        status: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        """সব বা নির্দিষ্ট ক্যামেরার ইনসিডেন্ট তালিকা (সর্বশেষ প্রথমে)"""
        with self._lock:
            if camera_id and camera_id in self._pipelines:
                pipelines_to_query = [self._pipelines[camera_id]]
            else:
                pipelines_to_query = list(self._pipelines.values())

            all_incs: list[Incident] = []
            for p in pipelines_to_query:
                all_incs.extend(p.event_engine.all_incidents)

            result: list[dict[str, Any]] = []
            for inc in all_incs:
                d = inc.to_dict()
                d["ai_summary"] = self._generate_ai_summary(inc)
                if status is None or d["status"].upper() == status.upper():
                    result.append(d)

            # টাইমস্ট্যাম্প অনুযায়ী সর্ট (নতুন থেকে পুরানো)
            result.sort(key=lambda x: x["start_time"], reverse=True)
            return result[:limit]

    def get_incident(self, incident_id: str) -> dict[str, Any] | None:
        """নির্দিষ্ট ইনসিডেন্ট ডিটেইল"""
        with self._lock:
            for p in self._pipelines.values():
                for inc in p.event_engine.all_incidents:
                    if inc.incident_id == incident_id:
                        d = inc.to_dict()
                        d["ai_summary"] = self._generate_ai_summary(inc)
                        return d
        return None

    def update_incident_status(self, incident_id: str, new_status: str) -> dict[str, Any] | None:
        """ইনসিডেন্ট স্ট্যাটাস আপডেট করো (সব ক্যামেরার ইঞ্জিনে খোঁজ)"""
        norm_status = new_status.upper()
        with self._lock:
            for p in self._pipelines.values():
                for inc in p.event_engine.all_incidents:
                    if inc.incident_id == incident_id:
                        try:
                            inc.status = IncidentStatus(norm_status)
                        except ValueError:
                            inc.status = IncidentStatus.RESOLVED
                            inc.metadata["resolution_type"] = norm_status

                        logger.info(f"Incident #{incident_id} স্ট্যাটাস আপডেট -> {norm_status}")
                        d = inc.to_dict()
                        d["ai_summary"] = self._generate_ai_summary(inc)
                        return d
        return None

    def get_events(self, limit: int = 50, event_type: str | None = None, camera_id: str | None = None) -> list[dict[str, Any]]:
        """সাম্প্রতিক কাঁচা ইভেন্ট হিস্টোরি"""
        with self._lock:
            pipes = [self._pipelines[camera_id]] if camera_id and camera_id in self._pipelines else list(self._pipelines.values())
            evs = []
            for p in pipes:
                evs.extend(p._recent_events)

            if event_type:
                evs = [e for e in evs if e["event_type"].lower() == event_type.lower()]

            evs.sort(key=lambda x: x.get("timestamp", 0), reverse=True)
            return evs[:limit]

    def get_zones(self, camera_id: str | None = None) -> list[dict[str, Any]]:
        """সক্রিয় জোনসমূহ রিটার্ন করো"""
        with self._lock:
            pipes = [self._pipelines[camera_id]] if camera_id and camera_id in self._pipelines else list(self._pipelines.values())
            result = []
            for p in pipes:
                for z in p.zones:
                    zd = z.to_dict()
                    zd["camera_id"] = p.camera_id
                    result.append(zd)
            return result

    def add_zone(self, zone_data: dict[str, Any], camera_id: str = "cam_001") -> dict[str, Any]:
        """নির্দিষ্ট ক্যামেরায় জোন যোগ করো"""
        with self._lock:
            pipe = self._pipelines.get(camera_id, self.default_pipeline)

        zone = Zone(
            zone_id=zone_data.get("zone_id", f"zone_{len(pipe.zones) + 1}"),
            name=zone_data["name"],
            polygon=[tuple(p) for p in zone_data["polygon"]],
            zone_type=zone_data.get("zone_type", "restricted"),
            severity=zone_data.get("severity", "high"),
        )
        pipe.add_zone(zone)
        res = zone.to_dict()
        res["camera_id"] = pipe.camera_id
        return res

    def set_camera_zones(self, camera_id: str, zones_data: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """এডমিন কর্তৃক নির্দিষ্ট ক্যামেরার জোনসমূহ সম্পূর্ণ প্রতিস্থাপন করো"""
        with self._lock:
            pipe = self._pipelines.get(camera_id)
            if not pipe:
                raise ValueError(f"Camera '{camera_id}' পাওয়া যায়নি")

        zone_objs = []
        for zd in zones_data:
            zone = Zone(
                zone_id=zd.get("zone_id", f"zone_{len(zone_objs) + 1}"),
                name=zd.get("name", "Restricted Area"),
                polygon=[tuple(p) for p in zd["polygon"]],
                zone_type=zd.get("zone_type", "restricted"),
                severity=zd.get("severity", "high"),
                is_active=zd.get("is_active", True),
            )
            zone_objs.append(zone)

        pipe.set_zones(zone_objs)
        return [z.to_dict() for z in pipe.zones]

    def clear_camera_zones(self, camera_id: str) -> bool:
        """নির্দিষ্ট ক্যামেরার সব জোন সরিয়ে ফেলো"""
        with self._lock:
            pipe = self._pipelines.get(camera_id)
            if not pipe:
                raise ValueError(f"Camera '{camera_id}' পাওয়া যায়নি")

        pipe.clear_zones()
        return True

    def get_crowd_analytics(
        self,
        camera_id: str | None = None,
        limit: int = 60,
    ) -> dict[str, Any]:
        """সকল বা নির্দিষ্ট ক্যামেরার লাইভ ক্রাউড ডেনসিটি ও অকুপেন্সি অ্যানালিটিক্স (Phase 16)"""
        with self._lock:
            if camera_id:
                pipe = self._pipelines.get(camera_id)
                if not pipe:
                    raise ValueError(f"Camera '{camera_id}' পাওয়া যায়নি")
                pipes = [pipe]
            else:
                pipes = list(self._pipelines.values())

            cam_analytics = [p.get_crowd_analytics(limit=limit) for p in pipes]

        total_occ = sum(c["current_count"] for c in cam_analytics)
        total_cap = sum(c["max_capacity"] for c in cam_analytics)
        overall_util = round((total_occ / max(total_cap, 1)) * 100.0, 1)
        peak_occ = max((c["peak_count"] for c in cam_analytics), default=0)
        active_alerts = sum(1 for c in cam_analytics if c.get("is_overloaded"))
        total_clusters = sum(c.get("cluster_count", 0) for c in cam_analytics)

        highest_cam = max(
            cam_analytics,
            key=lambda c: c.get("utilization_pct", 0.0),
            default=None,
        )

        return {
            "total_occupancy": total_occ,
            "total_capacity": total_cap,
            "overall_utilization_pct": overall_util,
            "peak_occupancy": peak_occ,
            "crowd_alerts_active": active_alerts,
            "total_clusters": total_clusters,
            "highest_density_camera": highest_cam["camera_id"] if highest_cam else None,
            "cameras": cam_analytics,
            "timestamp": time.time(),
        }

    def configure_camera_crowd(
        self,
        camera_id: str,
        max_capacity: int | None = None,
        enabled: bool | None = None,
        confirmation_seconds: float | None = None,
        crowd_zones_data: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """নির্দিষ্ট ক্যামেরার ক্রাউড ক্যাপাসিটি ও মনিটরিং জোন আপডেট করো (Phase 16)"""
        with self._lock:
            pipe = self._pipelines.get(camera_id)
            if not pipe:
                raise ValueError(f"Camera '{camera_id}' পাওয়া যায়নি")

        cz_objs: list[CrowdZone] | None = None
        if crowd_zones_data is not None:
            cz_objs = [
                CrowdZone(
                    zone_id=zd.get("zone_id", f"crowd_{camera_id}_{idx + 1}"),
                    name=zd.get("name", "Crowd Monitor Zone"),
                    polygon=[tuple(p) for p in zd["polygon"]],
                    max_capacity=int(zd.get("max_capacity", max_capacity or settings.crowd.default_max_capacity)),
                    is_active=zd.get("is_active", True),
                )
                for idx, zd in enumerate(crowd_zones_data)
            ]

        return pipe.configure_crowd(
            max_capacity=max_capacity,
            enabled=enabled,
            confirmation_seconds=confirmation_seconds,
            crowd_zones=cz_objs,
        )

    def get_analytics_summary(self) -> dict[str, Any]:
        """ইনসিডেন্ট ও সেফটি অ্যানালিটিক্স সামারি (সব ক্যামেরা একত্রিত)"""
        with self._lock:
            all_incs: list[Incident] = []
            for p in self._pipelines.values():
                all_incs.extend(p.event_engine.all_incidents)

            total = len(all_incs)
            active = sum(1 for i in all_incs if i.is_active)
            resolved = total - active

            by_severity = collections.Counter(i.severity for i in all_incs)
            by_type = collections.Counter(i.event_type for i in all_incs)
            by_status = collections.Counter(i.status.value for i in all_incs)
            by_camera = collections.Counter(i.camera_id for i in all_incs)

        return {
            "total_incidents": total,
            "active_incidents": active,
            "resolved_incidents": resolved,
            "by_severity": dict(by_severity),
            "by_type": dict(by_type),
            "by_status": dict(by_status),
            "by_camera": dict(by_camera),
        }

    def get_heatmap_analytics(self, camera_id: str | None = None) -> dict[str, Any]:
        """একটি বা সব ক্যামেরার স্পেশাল হিটম্যাপ ও হটস্পট অ্যানালিটিক্স (Phase 22)"""
        cid = camera_id or self.default_camera_id
        with self._lock:
            pipe = self._pipelines.get(cid)
            if pipe is None:
                raise ValueError(f"Camera '{cid}' পাওয়া যায়নি")
            cam_name = pipe.name
            snap = pipe.heatmap.get_snapshot()
        return {"camera_id": cid, "camera_name": cam_name, **snap}

    def set_heatmap_overlay(self, enabled: bool, camera_id: str | None = None, alpha: float | None = None) -> dict[str, Any]:
        """লাইভ ভিডিও ফিডে হিটম্যাপ ওভারলে চালু বা বন্ধ করো"""
        with self._lock:
            targets = [self._pipelines[camera_id]] if camera_id and camera_id in self._pipelines else list(self._pipelines.values())
            if camera_id and camera_id not in self._pipelines:
                raise ValueError(f"Camera '{camera_id}' পাওয়া যায়নি")
        res_state = {}
        for p in targets:
            res_state = p.heatmap.set_overlay(enabled=enabled, alpha=alpha)
        return {"updated_cameras": [p.camera_id for p in targets], **res_state}

    def reset_heatmap(self, camera_id: str | None = None) -> dict[str, Any]:
        """নির্দিষ্ট বা সব ক্যামেরার হিটম্যাপ গ্রিড রিসেট করো"""
        with self._lock:
            targets = [self._pipelines[camera_id]] if camera_id and camera_id in self._pipelines else list(self._pipelines.values())
            if camera_id and camera_id not in self._pipelines:
                raise ValueError(f"Camera '{camera_id}' পাওয়া যায়নি")
        for p in targets:
            p.heatmap.reset()
        return {"status": "reset", "cameras": [p.camera_id for p in targets]}

    def get_tripwires(self, camera_id: str | None = None) -> dict[str, Any]:
        """ভার্চুয়াল ট্রিপওয়্যার ও ফুটফল কাউন্টার সামারি (Phase 23)"""
        with self._lock:
            if camera_id:
                pipe = self._pipelines.get(camera_id)
                if pipe is None:
                    raise ValueError(f"Camera '{camera_id}' পাওয়া যায়নি")
                pipes = [pipe]
            else:
                pipes = list(self._pipelines.values())

        all_tws = []
        tot_in = tot_out = tot_ww = 0
        for p in pipes:
            st = p.tripwire_rule.get_stats()
            all_tws.extend(st["tripwires"])
            tot_in += st["total_in"]
            tot_out += st["total_out"]
            tot_ww += st["total_wrong_way"]
        return {
            "tripwires": all_tws,
            "total_in": tot_in,
            "total_out": tot_out,
            "net_occupancy_flow": tot_in - tot_out,
            "total_wrong_way": tot_ww,
        }

    def add_tripwire(
        self,
        camera_id: str,
        name: str,
        start_point: tuple[int, int],
        end_point: tuple[int, int],
        allowed_direction: str = "both",
        tripwire_id: str | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            pipe = self._pipelines.get(camera_id)
            if pipe is None:
                raise ValueError(f"Camera '{camera_id}' পাওয়া যায়নি")
        tw = pipe.tripwire_rule.add_tripwire(
            name=name,
            start_point=start_point,
            end_point=end_point,
            allowed_direction=allowed_direction,
            camera_id=camera_id,
            tripwire_id=tripwire_id,
        )
        return tw.to_dict()

    def remove_tripwire(self, camera_id: str, tripwire_id: str) -> bool:
        with self._lock:
            pipe = self._pipelines.get(camera_id)
            if pipe is None:
                raise ValueError(f"Camera '{camera_id}' পাওয়া যায়নি")
        return pipe.tripwire_rule.remove_tripwire(tripwire_id)

    def reset_tripwires(self, camera_id: str | None = None) -> dict[str, Any]:
        with self._lock:
            if camera_id:
                pipe = self._pipelines.get(camera_id)
                if pipe is None:
                    raise ValueError(f"Camera '{camera_id}' পাওয়া যায়নি")
                targets = [pipe]
            else:
                targets = list(self._pipelines.values())
        for p in targets:
            p.tripwire_rule.reset_counts()
        return {"status": "reset", "cameras": [p.camera_id for p in targets]}

    def _generate_ai_summary(self, inc: Incident) -> str:
        """বাংলায় ইন্সিডেন্টের পর্যবেক্ষণমূলক AI সামারি তৈরি (Phase 15: LLM Report Generator ইন্টিগ্রেশন)"""
        cid = getattr(inc, "camera_id", self.default_camera_id)
        cam_info = self.get_camera(cid)
        cname = cam_info["name"] if cam_info else f"Camera {cid}"

        try:
            rep = report_generator.generate(inc, camera_name=cname)
            return rep.summary
        except Exception as e:
            logger.warning(f"AI রিপোর্ট তৈরিতে ত্রুটি ({e}), ফলব্যাক সামারি তৈরি হচ্ছে...")
            t_str = time.strftime("%H:%M:%S", time.localtime(inc.start_time))
            dur = inc.duration_seconds
            return f"[{cid}] {t_str} টায় {inc.event_type} শনাক্ত হয়েছে। স্থায়িত্বকাল: {dur}s।"

    def get_incident_by_id(self, incident_id: str) -> Incident | None:
        """যেকোনো সক্রিয় বা সাম্প্রতিক ইনসিডেন্ট অবজেক্ট রিটার্ন করো"""
        with self._lock:
            for p in self._pipelines.values():
                for inc in p.event_engine.all_incidents:
                    if inc.incident_id == incident_id:
                        return inc
        return None

    def get_incident_report(self, incident_id: str) -> IncidentReport | None:
        """ক্যাশ বা পাইপলাইন থেকে ইনসিডেন্টের পূর্ণাঙ্গ AI রিপোর্ট সংগ্রহ করো"""
        rep = report_generator.get_report(incident_id)
        if rep:
            return rep

        inc = self.get_incident_by_id(incident_id)
        if inc:
            cid = getattr(inc, "camera_id", self.default_camera_id)
            cinfo = self.get_camera(cid)
            cname = cinfo["name"] if cinfo else f"Camera {cid}"
            return report_generator.generate(inc, camera_name=cname)
        return None

    def regenerate_incident_report(
        self,
        incident_id: str,
        provider_name: str | None = None,
    ) -> IncidentReport | None:
        """অন-ডিমান্ড AI ইনসিডেন্ট রিপোর্ট পুনরায় তৈরি করো (Phase 15)"""
        inc = self.get_incident_by_id(incident_id)
        if not inc:
            return None
        cid = getattr(inc, "camera_id", self.default_camera_id)
        cinfo = self.get_camera(cid)
        cname = cinfo["name"] if cinfo else f"Camera {cid}"
        return report_generator.generate(
            incident=inc,
            camera_name=cname,
            provider_name=provider_name,
            force_regenerate=True,
        )

    def acknowledge_incident(
        self,
        incident_id: str,
        operator: str,
        assigned_to: str | None = None,
        notes: str = "",
    ) -> dict[str, Any]:
        """ইনসিডেন্ট অ্যাকনলেজ, রেসপন্ডার অ্যাসাইন ও SLA টাইমার স্টপ করো (Phase 24)"""
        inc = self.get_incident_by_id(incident_id)
        start_ts = inc.start_time if inc else None
        if inc and inc.status == IncidentStatus.OPEN:
            inc.status = IncidentStatus.IN_PROGRESS
        return self.sla_monitor.acknowledge(
            incident_id=incident_id,
            operator=operator,
            assigned_to=assigned_to,
            notes=notes,
            incident_start_time=start_ts,
        )

    def get_sla_status(self, incidents: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        """সকল বা প্রদত্ত ইনসিডেন্টের SLA ব্রীচ ও কমপ্লায়েন্স সারাংশ"""
        if incidents is None:
            incidents = self.get_incidents()
        return self.sla_monitor.evaluate(incidents)

    def get_emergency_status(self) -> dict[str, Any]:
        """বর্তমান জরুরি অবস্থা + লাইভ ক্যামেরা ও ট্রিপওয়্যার অকুপেন্সি সিঙ্ক (Phase 24)"""
        crowd = self.get_crowd_analytics()
        tw = self.get_tripwires()
        return self.emergency_manager.get_status(
            live_occupancy=crowd.get("total_occupancy", 0),
            tripwire_net=tw.get("net_occupancy_flow", 0),
        )

    def declare_emergency(
        self,
        mode: str,
        reason: str,
        declared_by: str = "admin",
    ) -> dict[str, Any]:
        """লকডাউন / ইভাকুয়েশন / মেডিকেল কোড ঘোষণা ও ক্যামেরা সেক্টর মাস্টার চালু করো"""
        crowd = self.get_crowd_analytics()
        cams = self.get_cameras()
        sectors = [{"sector_id": c["id"], "name": c["name"]} for c in cams]
        return self.emergency_manager.declare(
            mode=mode,
            reason=reason,
            declared_by=declared_by,
            sectors=sectors,
            baseline_occupancy=crowd.get("total_occupancy", 0),
        )

    def update_emergency_muster(
        self,
        sector_id: str,
        status: str,
        updated_by: str = "operator",
        note: str = "",
    ) -> dict[str, Any]:
        res = self.emergency_manager.update_sector_muster(
            sector_id=sector_id,
            status=status,
            updated_by=updated_by,
            note=note,
        )
        crowd = self.get_crowd_analytics()
        tw = self.get_tripwires()
        res["live_occupancy"] = crowd.get("total_occupancy", 0)
        res["tripwire_net_flow"] = tw.get("net_occupancy_flow", 0)
        return res

    def clear_emergency(self, cleared_by: str = "admin", summary_note: str = "") -> dict[str, Any]:
        return self.emergency_manager.clear(cleared_by=cleared_by, summary_note=summary_note)
