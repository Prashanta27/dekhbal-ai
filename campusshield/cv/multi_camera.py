"""Dekhbal.ai — Multi-Camera Concurrency Pipeline

Plan Part 9, 10 & 14 (Phase 14):
- SingleCameraPipeline: একটি স্বতন্ত্র ক্যামেরার প্রসেসিং থ্রেড (Tracker + Pose + State + Rules + Clips)
- MultiCameraPipelineManager: একসাথে ২-৪টি কনকারেন্ট ক্যামেরা স্ট্রিম পরিচালনা ও কেন্দ্রীয় ইভেন্ট সমন্বয়
"""

from __future__ import annotations

import collections
import gc
import threading
import time
from pathlib import Path
from typing import Any, Callable

import cv2
import numpy as np
from loguru import logger

from campusshield.config.settings import settings
from campusshield.cv.heatmap import MotionHeatmapTracker
from campusshield.cv.pose import PoseEstimator
from campusshield.cv.privacy import PrivacyShield
from campusshield.cv.video_source import create_video_source
from campusshield.cv.visualizer import annotate_pose_frame
from campusshield.events.engine import EventEngine
from campusshield.events.incident import Incident, IncidentStatus
from campusshield.events.rules.crowd_rule import CrowdRule, CrowdZone
from campusshield.events.rules.fall_rule import FallRule
from campusshield.events.rules.inactivity_rule import InactivityRule
from campusshield.events.rules.loitering_rule import LoiteringRule
from campusshield.events.rules.tripwire_rule import TripwireRule
from campusshield.events.rules.zone_rule import Zone, ZoneRule
from campusshield.storage.clip_recorder import ClipRecorder
from campusshield.storage.custody import EvidenceCustodyManager
from campusshield.tracking.state import TrackStateManager
from campusshield.tracking.tracker import PersonTracker


class SingleCameraPipeline:
    """একটি স্বতন্ত্র ক্যামেরার ভিডিও প্রসেসিং পাইপলাইন (Dedicated Thread)।"""

    def __init__(
        self,
        camera_id: str,
        name: str,
        source_uri: str | int,
        source_type: str = "mp4",
        zones: list[Zone] | None = None,
        frame_skip: int | None = None,
        loop_video: bool = True,
        on_incident_hub_callback: Callable[[Incident, str], None] | None = None,
        privacy_shield: PrivacyShield | None = None,
        custody_manager: EvidenceCustodyManager | None = None,
    ):
        self.camera_id = camera_id
        self.name = name
        self.source_uri = source_uri
        self.source_type = source_type
        self.frame_skip = frame_skip if frame_skip is not None else settings.video.frame_skip
        self.loop_video = loop_video
        self.on_incident_hub_callback = on_incident_hub_callback
        self.privacy_shield = privacy_shield or PrivacyShield()
        self.custody_manager = custody_manager or EvidenceCustodyManager()

        # থ্রেড সিনক্রোনাইজেশন
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._lock = threading.RLock()
        self._is_running = False

        # ফ্রেম ও মেট্রিক্স
        self._latest_jpeg: bytes | None = None
        self._latest_annotated: np.ndarray | None = None
        self._latest_raw_frame: np.ndarray | None = None
        self._frame_resolution: tuple[int, int] = (640, 480)  # (width, height)
        self._frame_count = 0
        self._fps = 0.0
        self._start_time = time.time()

        # Phase 19: Camera Health Watchdog Telemetry
        self._last_frame_at: float | None = None
        self._stream_started_at: float | None = None
        self._reconnect_count: int = 0
        self._consecutive_errors: int = 0
        self._last_error: str | None = None

        # কাঁচা ইভেন্ট রেকর্ড (শেষ ১০০টি)
        self._recent_events: collections.deque[dict[str, Any]] = collections.deque(maxlen=100)

        # জোন কনফিগারেশন
        self.zones: list[Zone] = zones if zones is not None else []

        # CV ও AI মডিউল
        self.tracker = PersonTracker()
        self.pose_estimator = PoseEstimator()
        self.state_manager = TrackStateManager(buffer_size=30, stale_timeout=5.0)
        self.heatmap = MotionHeatmapTracker()

        self.fall_rule = FallRule()
        self.zone_rule = ZoneRule(zones=self.zones, debounce_frames=settings.zone.debounce_frames)
        self.crowd_rule = CrowdRule()
        self.inactivity_rule = InactivityRule()
        self.loitering_rule = LoiteringRule()
        self.tripwire_rule = TripwireRule()
        self.event_engine = EventEngine(
            rules=[
                self.fall_rule,
                self.zone_rule,
                self.crowd_rule,
                self.inactivity_rule,
                self.loitering_rule,
                self.tripwire_rule,
            ],
            cooldown_seconds=4.0,
        )

        # ক্লিপ রেকর্ডার
        self.clip_recorder = ClipRecorder()
        self.clip_recorder.register_on_clip_ready(self._on_clip_ready)

    def _on_clip_ready(self, incident: Incident, clip_path: Path, snapshot_path: Path) -> None:
        logger.info(f"[{self.camera_id}] ক্লিপ সংরক্ষণ সম্পন্ন #{incident.incident_id}: {clip_path.name}")
        if self.custody_manager and self.custody_manager.enabled:
            self.custody_manager.seal_evidence(
                incident_id=incident.incident_id,
                camera_id=self.camera_id,
                clip_path=clip_path,
                snapshot_path=snapshot_path,
                event_type=incident.event_type,
                severity=incident.severity,
            )

    def start(self) -> None:
        """ক্যামেরা পাইপলাইন থ্রেড চালু করো"""
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                logger.warning(f"[{self.camera_id}] ক্যামেরা ইতিমধ্যে সচল রয়েছে!")
                return
            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._run_loop,
                name=f"CamWorker-{self.camera_id}",
                daemon=True,
            )
            self._thread.start()
            logger.info(f"✓ [{self.camera_id}] ক্যামেরা পাইপলাইন চালু হয়েছে ({self.name})")

    def stop(self, timeout: float = 3.0) -> None:
        """ক্যামেরা পাইপলাইন বন্ধ করো"""
        logger.info(f"[{self.camera_id}] বন্ধ করার সংকেত পাঠানো হয়েছে...")
        self._stop_event.set()
        if self._thread is not None:
            if self._thread.is_alive():
                self._thread.join(timeout=timeout)
            self._thread = None
        self.clip_recorder.flush_active_sessions()
        with self._lock:
            self._is_running = False
        logger.info(f"✓ [{self.camera_id}] ক্যামেরা পাইপলাইন সফলভাবে বন্ধ হয়েছে")

    def destroy(self) -> None:
        """ক্যামেরা পাইপলাইন সম্পূর্ণ বন্ধ ও রিসোর্স মুক্ত করো (যেমন ক্যামেরা অপসারণ)"""
        self.stop()
        self.clip_recorder.close()

    def change_source(self, source_uri: str | int, source_type: str | None = None, name: str | None = None) -> None:
        """ক্যামেরার লাইভ ভিডিও সোর্স পরিবর্তন করো (ফাইল আপলোড, মোবাইল ক্যামেরা, বা সিসিটিভি)"""
        logger.info(f"[{self.camera_id}] সোর্স পরিবর্তিত হচ্ছে: {source_uri} (টাইপ: {source_type})")
        was_running = self._is_running
        if was_running:
            self.stop(timeout=2.0)

        self.source_uri = source_uri
        if source_type:
            self.source_type = source_type
        if name:
            self.name = name

        with self._lock:
            self._latest_jpeg = None
            self._latest_annotated = None
            self._latest_raw_frame = None
            self._frame_count = 0
            self._last_frame_at = None
            self._consecutive_errors = 0
            self._last_error = None
            self._reconnect_count += 1

        if was_running:
            self.start()

    def _run_loop(self) -> None:
        """স্বতন্ত্র ক্যামেরার মূল প্রসেসিং লুপ"""
        with self._lock:
            self._is_running = True

        # মডেল লোড
        logger.info(f"[{self.camera_id}] AI মডেল লোড হচ্ছে...")
        if settings.api.low_memory_mode:
            try:
                import torch
                torch.set_num_threads(1)
            except Exception:
                pass
        self.tracker.load()
        if settings.pose.enabled:
            self.pose_estimator.load()
        else:
            logger.info(f"[{self.camera_id}] Low-Memory Mode: PoseEstimator নিষ্ক্রিয় (POSE_ENABLED=false)")

        with self._lock:
            self._stream_started_at = time.time()

        fps_timer = time.time()
        fps_counter = 0

        while not self._stop_event.is_set():
            try:
                source = create_video_source(self.source_uri)
                with source:
                    if not source.is_opened:
                        with self._lock:
                            self._consecutive_errors += 1
                            self._last_error = f"Unable to open source: {self.source_uri}"
                        logger.error(f"[{self.camera_id}] সোর্স খুলতে ব্যর্থ: {self.source_uri}. পুনশ্চ চেষ্টা...")
                        for _ in range(30):
                            if self._stop_event.is_set():
                                break
                            time.sleep(0.1)
                        with self._lock:
                            self._reconnect_count += 1
                        continue

                    source_label = f"{self.name} ({self.camera_id})"
                    raw_idx = 0

                    for frame in source:
                        if self._stop_event.is_set():
                            break

                        with self._lock:
                            self._consecutive_errors = 0
                            self._last_error = None
                            self._last_frame_at = time.time()
                            self._latest_raw_frame = frame
                            fh, fw = frame.shape[:2]
                            self._frame_resolution = (int(fw), int(fh))

                        raw_idx += 1
                        # প্রথম ফ্রেম অবিলম্বে প্রসেস করো যাতে লাইভ স্ট্রিম আটকে না থাকে
                        if self._latest_jpeg is not None and self.frame_skip > 0 and (raw_idx % (self.frame_skip + 1) != 0):
                            if getattr(source, "source_type", "") == "mp4":
                                time.sleep(1.0 / max(getattr(source, "fps", 20.0) or 20.0, 10.0))
                            continue

                        self._frame_count += 1
                        fps_counter += 1
                        now = time.time()

                        elapsed = now - fps_timer
                        if elapsed >= 1.0:
                            with self._lock:
                                self._fps = fps_counter / elapsed
                            fps_timer = now
                            fps_counter = 0

                        # ১. ট্র্যাকিং (YOLOv8 + ByteTrack)
                        frame_tracking = self.tracker.track(frame)

                        # ২. পোজ এস্টিমেশন (Low-memory mode-এ ঐচ্ছিক)
                        if settings.pose.enabled:
                            frame_posed = self.pose_estimator.estimate(frame, frame_tracking)
                        else:
                            frame_posed = frame_tracking

                        # ৩. ট্র্যাক স্টেট বাফার ও স্পেশাল হিটম্যাপ
                        self.state_manager.update(frame_posed)
                        self.heatmap.update(frame_posed, frame.shape[1], frame.shape[0])
                        active_states = self.state_manager.active_tracks

                        # ৪. ইভেন্ট ইঞ্জিন
                        raw_results, new_incidents = self.event_engine.process_frame(
                            track_states=active_states,
                            frame_index=self._frame_count,
                            timestamp=now,
                        )

                        # কাঁচা ইভেন্ট রেকর্ড
                        for r in raw_results:
                            ev_dict = r.to_dict()
                            ev_dict["camera_id"] = self.camera_id
                            with self._lock:
                                self._recent_events.append(ev_dict)

                        # নতুন ইন্সিডেন্ট হ্যান্ডলিং
                        for inc in new_incidents:
                            inc.camera_id = self.camera_id
                            logger.critical(
                                f"🚨 [{self.camera_id}] নতুন ইনসিডেন্ট #{inc.incident_id}: "
                                f"{inc.event_type} | Severity={inc.severity} | Track #{inc.track_id}"
                            )
                            # ক্লিপ রেকর্ডিং ট্রিগার
                            self.clip_recorder.trigger_recording(inc, self.camera_id)

                            # মাল্টি-ক্যামেরা হাবে নোটিফাই
                            if self.on_incident_hub_callback:
                                try:
                                    self.on_incident_hub_callback(inc, self.camera_id)
                                except Exception as cb_err:
                                    logger.error(f"[{self.camera_id}] Hub callback error: {cb_err}")

                        # ৫. অ্যানোটেশন ও রেন্ডারিং
                        intruded_zones = set()
                        active_alert_text = None
                        active_incident_track_ids: set[int] = set()
                        for inc in self.event_engine.active_incidents:
                            if inc.track_id is not None:
                                active_incident_track_ids.add(inc.track_id)
                            if inc.event_type == "fall_detected":
                                active_alert_text = f"CRITICAL: FALL (Track #{inc.track_id})"
                            elif inc.event_type == "restricted_entry":
                                zid = inc.metadata.get("zone_id")
                                if zid:
                                    intruded_zones.add(zid)
                                if not active_alert_text:
                                    active_alert_text = f"RESTRICTED INTRUSION (Track #{inc.track_id})"
                            elif inc.event_type == "crowd_overload":
                                zid = inc.metadata.get("zone_id")
                                if zid and zid != "scene":
                                    intruded_zones.add(zid)
                                if not active_alert_text:
                                    cnt = inc.metadata.get("current_count", 0)
                                    cap = inc.metadata.get("max_capacity", 0)
                                    active_alert_text = f"CROWD OVERLOAD: {cnt}/{cap} PERSONS"
                            elif inc.event_type == "prolonged_inactivity":
                                if not active_alert_text:
                                    active_alert_text = f"PROLONGED INACTIVITY (Track #{inc.track_id})"
                            elif inc.event_type == "loitering_detected":
                                if not active_alert_text:
                                    active_alert_text = f"LOITERING DETECTED (Track #{inc.track_id})"
                            elif inc.event_type == "wrong_way_entry":
                                if not active_alert_text:
                                    active_alert_text = f"WRONG-WAY BREACH (Track #{inc.track_id})"

                        crowd_snapshot = self.crowd_rule.get_occupancy_snapshot()
                        crowd_zone_polys = [cz.zone for cz in self.crowd_rule.get_crowd_zones() if cz.is_active]

                        display_frame = self.privacy_shield.apply(
                            frame=frame,
                            frame_detections=frame_posed,
                            active_incident_track_ids=active_incident_track_ids,
                        )
                        display_frame = self.heatmap.render_overlay(display_frame)

                        annotated = annotate_pose_frame(
                            frame=display_frame,
                            frame_detections=frame_posed,
                            track_states=active_states,
                            fall_states=self.fall_rule.get_all_fall_states(),
                            zones=self.zones,
                            intruded_zone_ids=intruded_zones,
                            active_alert_text=active_alert_text,
                            fps=self._fps,
                            source_name=source_label,
                            total_unique=self.state_manager.total_tracks_seen,
                            crowd_snapshot=crowd_snapshot,
                            crowd_zones=crowd_zone_polys,
                            tripwires=self.tripwire_rule.get_tripwires(),
                        )

                        # ৬. ক্লিপ বাফারে ফ্রেম যোগ
                        self.clip_recorder.add_frame(annotated, now, self._frame_count)

                        # ৭. JPEG এনকোডিং (Low-memory mode-এ একটু কম সাইজের JPEG যাতে মোবাইল ও ক্লাউডে দ্রুত স্ট্রিম হয়)
                        jpeg_quality = 72 if settings.api.low_memory_mode else 80
                        ret, buffer = cv2.imencode(".jpg", annotated, [cv2.IMWRITE_JPEG_QUALITY, jpeg_quality])
                        if ret:
                            with self._lock:
                                self._latest_jpeg = buffer.tobytes()
                                self._latest_annotated = annotated

                        if settings.api.low_memory_mode and self._frame_count % 150 == 0:
                            gc.collect()

                        # ফ্রেম রেট নিয়ন্ত্রণ (ভিডিও ফাইল প্রসেসিংয়ে অতিরিক্ত CPU ও event-loop স্টারভেশন রোধ)
                        src_fps = getattr(source, "fps", 20.0) or 20.0
                        target_delay = (self.frame_skip + 1) / src_fps
                        proc_time = time.time() - now
                        delay_remaining = target_delay - proc_time
                        min_yield = 0.12 if settings.api.low_memory_mode else 0.04
                        if delay_remaining > min_yield:
                            time.sleep(min(delay_remaining, 0.18))
                        else:
                            time.sleep(min_yield)  # নিশ্চিতভাবে GIL মুক্তি ও asyncio ইভেন্ট লুপকে অগ্রাধিকার দিন

                if not self.loop_video or self._stop_event.is_set():
                    break
                else:
                    time.sleep(1.0)

            except Exception as ex:
                with self._lock:
                    self._consecutive_errors += 1
                    self._last_error = str(ex)
                    self._reconnect_count += 1
                logger.error(f"[{self.camera_id}] ওয়ার্কার লুপে ত্রুটি: {ex}", exc_info=True)
                time.sleep(1.0)

        with self._lock:
            self._is_running = False
        logger.info(f"[{self.camera_id}] ওয়ার্কার লুপ সমাপ্ত")

    def get_latest_frame_jpeg(self) -> bytes | None:
        """ভিডিও স্ট্রিমিংয়ের জন্য সর্বশেষ JPEG বাইট"""
        with self._lock:
            return self._latest_jpeg

    def get_latest_raw_snapshot(self) -> tuple[bytes | None, tuple[int, int]]:
        """ভিজ্যুয়াল জোন এডিটরের জন্য পরিষ্কার র-ফ্রেম JPEG এবং রেজোলিউশন (width, height)"""
        with self._lock:
            raw_frame = self._latest_raw_frame
            res = self._frame_resolution
            fallback_jpeg = self._latest_jpeg

        if raw_frame is not None:
            ok, buf = cv2.imencode(".jpg", raw_frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
            if ok:
                return buf.tobytes(), res
        return fallback_jpeg, res

    def get_health_detail(self, stall_threshold_sec: float = 10.0) -> dict[str, Any]:
        """ক্যামেরা হেলথ ওয়াচডগ মেট্রিক্স ও লাইভ স্ট্যাটাস (Phase 19)"""
        now = time.time()
        with self._lock:
            frame_age = round(now - self._last_frame_at, 2) if self._last_frame_at is not None else None
            uptime = round(now - self._stream_started_at, 1) if (self._is_running and self._stream_started_at) else 0.0

            if not self._is_running:
                health_status = "STOPPED"
            elif self._consecutive_errors >= 3 or (frame_age is not None and frame_age >= stall_threshold_sec):
                health_status = "OFFLINE"
            elif self._last_frame_at is None:
                health_status = "INITIALIZING"
            elif frame_age >= stall_threshold_sec * 0.5 or (self._fps > 0 and self._fps < 1.0):
                health_status = "DEGRADED"
            else:
                health_status = "ONLINE"

            return {
                "camera_id": self.camera_id,
                "name": self.name,
                "source_type": self.source_type,
                "source_uri": str(self.source_uri),
                "is_active": self._is_running,
                "health_status": health_status,
                "fps": round(self._fps, 1),
                "frames_processed": self._frame_count,
                "frame_age_sec": frame_age,
                "resolution": {"width": self._frame_resolution[0], "height": self._frame_resolution[1]},
                "reconnect_count": self._reconnect_count,
                "consecutive_errors": self._consecutive_errors,
                "last_error": self._last_error,
                "uptime_seconds": uptime,
                "zones_count": len(self.zones),
            }

    def get_status(self) -> dict[str, Any]:
        """ক্যামেরার লাইভ স্ট্যাটাস ও মেট্রিক্স"""
        with self._lock:
            occupancy = self.crowd_rule.get_occupancy_snapshot()
            return {
                "id": self.camera_id,
                "name": self.name,
                "source_type": self.source_type,
                "source_uri": str(self.source_uri),
                "is_active": self._is_running,
                "fps": round(self._fps, 1),
                "frames_processed": self._frame_count,
                "active_tracks": len(self.state_manager.active_tracks),
                "active_incidents": len(self.event_engine.active_incidents),
                "occupancy": occupancy,
                "zones_count": len(self.zones),
                "zones": [
                    z.to_dict() if hasattr(z, "to_dict") else {
                        "zone_id": z.zone_id,
                        "name": z.name,
                        "polygon": z.polygon,
                        "zone_type": z.zone_type,
                        "severity": z.severity,
                        "is_active": getattr(z, "is_active", True)
                    } for z in self.zones
                ],
            }

    @property
    def is_running(self) -> bool:
        """ক্যামেরা পাইপলাইন বর্তমানে সক্রিয় কি না"""
        with self._lock:
            return self._is_running

    def add_zone(self, zone: Zone) -> None:
        """ক্যামেরায় নতুন রেস্ট্রিক্টেড জোন যোগ করো"""
        with self._lock:
            self.zones.append(zone)
            self.zone_rule.add_zone(zone)

    def remove_zone(self, zone_id: str) -> bool:
        """ক্যামেরা থেকে জোন সরিয়ে ফেলো"""
        with self._lock:
            self.zones = [z for z in self.zones if z.zone_id != zone_id]
            return self.zone_rule.remove_zone(zone_id)

    def set_zones(self, zones: list[Zone]) -> None:
        """ক্যামেরার জোনসমূহ সম্পূর্ণ প্রতিস্থাপন বা নিষ্ক্রিয় করো"""
        with self._lock:
            self.zones = list(zones)
            self.zone_rule.clear_zones()
            for z in self.zones:
                self.zone_rule.add_zone(z)
        logger.info(f"[{self.camera_id}] জোন কনফিগারেশন আপডেট: {len(self.zones)}টি জোন সক্রিয়")

    def clear_zones(self) -> None:
        """ক্যামেরার সব জোন মুছে ফেলো / নিষ্ক্রিয় করো"""
        with self._lock:
            self.zones = []
            self.zone_rule.clear_zones()
        logger.info(f"[{self.camera_id}] সব জোন নিষ্ক্রিয় করা হয়েছে")

    def configure_crowd(
        self,
        max_capacity: int | None = None,
        enabled: bool | None = None,
        confirmation_seconds: float | None = None,
        crowd_zones: list[CrowdZone] | None = None,
    ) -> dict[str, Any]:
        """ক্যামেরার ক্রাউড ডেনসিটি ও ক্যাপাসিটি সেটিংস হালনাগাদ করো (Phase 16)"""
        with self._lock:
            if crowd_zones is not None:
                self.crowd_rule.set_crowd_zones(crowd_zones)
            return self.crowd_rule.configure(
                max_capacity=max_capacity,
                enabled=enabled,
                confirmation_seconds=confirmation_seconds,
            )

    def get_crowd_analytics(self, limit: int = 60) -> dict[str, Any]:
        """ক্যামেরার লাইভ অকুপেন্সি এবং টাইম-সিরিজ ইতিহাস (Phase 16)"""
        with self._lock:
            snap = self.crowd_rule.get_occupancy_snapshot()
            snap["camera_id"] = self.camera_id
            snap["camera_name"] = self.name
            snap["is_active"] = self._is_running
            snap["timeline"] = self.crowd_rule.get_timeline(limit=limit)
            return snap
