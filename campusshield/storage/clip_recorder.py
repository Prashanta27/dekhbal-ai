"""Dekhbal.ai — Incident Video Clip & Snapshot Recorder

Plan Part 14: Phase 11 — "Incident clip সংরক্ষণ | event trigger হলে ৫-১০ সেকেন্ডের ক্লিপ সেভ হচ্ছে কি না"
- Circular Rolling Buffer: ঘটনা ঘটার ৩-৫ সেকেন্ড আগের প্রি-ইভেন্ট ফ্রেম ধারণ করে
- Post-Event Recording: ঘটনা ঘটার পরবর্তী ৩-৫ সেকেন্ড ফ্রেম সংগ্রহ করে
- Background MP4 Writer: থ্রেড-সেফ এক্সিকিউটরে MP4 ভিডিও ক্লিপ এনকোড করে
- Keyframe Snapshot: ঘটনার কেন্দ্রবিন্দুর হাই-রেজোলিউশন JPEG স্ন্যাপশট সংরক্ষণ করে
"""

from __future__ import annotations

import collections
import concurrent.futures
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, List, Optional, Tuple

import cv2
import numpy as np
from loguru import logger

from campusshield.config.settings import settings
from campusshield.events.incident import Incident


@dataclass
class BufferedFrame:
    """একটি বাফার করা ফ্রেম ও তার মেটাডাটা"""
    frame: np.ndarray
    timestamp: float
    frame_index: int


@dataclass
class ClipSession:
    """একটি চলমান ইনসিডেন্ট রেকর্ডিং সেশন"""
    incident: Incident
    camera_id: str
    pre_frames: list[BufferedFrame]
    post_frames: list[BufferedFrame] = field(default_factory=list)
    target_post_frames: int = 60
    created_at: float = field(default_factory=time.time)
    best_snapshot_frame: np.ndarray | None = None
    is_finalized: bool = False

    @property
    def total_collected(self) -> int:
        return len(self.pre_frames) + len(self.post_frames)

    @property
    def is_ready_to_export(self) -> bool:
        has_min_frames = len(self.post_frames) >= 4
        reached_target = len(self.post_frames) >= self.target_post_frames
        elapsed = (time.time() - self.created_at) >= 3.0
        return reached_target or (has_min_frames and elapsed)


class ClipRecorder:
    """ইনসিডেন্ট ভিডিও ক্লিপ ও স্ন্যাপশট ম্যানেজার।

    সার্কুলার বাফারের মাধ্যমে প্রি-ইভেন্ট এবং পোস্ট-ইভেন্ট ফ্রেমসমূহ একত্রিত করে
    একটি ৫-১০ সেকেন্ডের সাবলীল এভিডেন্স MP4 ফাইল তৈরি করে।
    """

    def __init__(
        self,
        clips_dir: Path | str | None = None,
        snapshots_dir: Path | str | None = None,
        pre_buffer_seconds: float | None = None,
        post_buffer_seconds: float | None = None,
        fps: float | None = None,
        video_codec: str | None = None,
    ):
        self.clips_dir = Path(clips_dir or settings.clip.clips_dir)
        self.snapshots_dir = Path(snapshots_dir or settings.clip.snapshots_dir)
        self.pre_buffer_seconds = pre_buffer_seconds or settings.clip.pre_buffer_seconds
        self.post_buffer_seconds = post_buffer_seconds or settings.clip.post_buffer_seconds
        self.fps = fps or settings.clip.fps
        self.video_codec = video_codec or settings.clip.video_codec

        # আউটপুট ডিরেক্টরি নিশ্চিত করা
        self.clips_dir.mkdir(parents=True, exist_ok=True)
        self.snapshots_dir.mkdir(parents=True, exist_ok=True)

        # সার্কুলার ফ্রেম বাফার (প্রি-ইভেন্টের জন্য)
        self._max_pre_buffer_len = max(int(self.fps * self.pre_buffer_seconds), 15)
        self._rolling_buffer: collections.deque[BufferedFrame] = collections.deque(maxlen=self._max_pre_buffer_len)

        # চলমান রেকর্ডিং সেশনসমূহ (incident_id -> ClipSession)
        self._active_sessions: dict[str, ClipSession] = {}
        self._lock = threading.Lock()

        # ক্লিপ এক্সপোর্ট করার জন্য ব্যাকগ্রাউন্ড থ্রেড পুল (যাতে CV পাইপলাইন ড্রপ না হয়)
        self._executor = concurrent.futures.ThreadPoolExecutor(
            max_workers=2,
            thread_name_prefix="ClipWriter",
        )

        # ক্লিপ সেভ সম্পন্ন হলে কলব্যাক
        self._on_clip_ready_callbacks: list[Callable[[Incident, Path, Path], None]] = []

        # স্ট্যাটস
        self._clips_saved_count = 0
        self._snapshots_saved_count = 0

        logger.info(
            f"ClipRecorder প্রস্তুত: pre_buffer={self.pre_buffer_seconds}s "
            f"({self._max_pre_buffer_len} frames), post_buffer={self.post_buffer_seconds}s, "
            f"FPS={self.fps:.1f}, Dir={self.clips_dir}"
        )

    def register_on_clip_ready(self, cb: Callable[[Incident, Path, Path], None]) -> None:
        """ক্লিপ সেভ সম্পন্ন হলে এক্সিকিউট করার জন্য কলব্যাক রেজিস্টার করো"""
        with self._lock:
            self._on_clip_ready_callbacks.append(cb)

    def add_frame(self, frame: np.ndarray, timestamp: float, frame_index: int) -> None:
        """প্রতিটি নতুন ফ্রেম বাফারে জমা করো এবং চলমান সেশনগুলোতে ফ্রেম পুশ করো"""
        # ফ্রেম কপি করে বাফারে রাখা যাতে পরবর্তী ড্রয়িং বা মডিফিকেশনে কোনো বিকৃতি না ঘটে
        frame_copy = frame.copy()
        buf_frame = BufferedFrame(frame=frame_copy, timestamp=timestamp, frame_index=frame_index)

        sessions_to_export: list[ClipSession] = []

        with self._lock:
            # ১. রুলিং বাফারে ফ্রেম সংরক্ষণ
            self._rolling_buffer.append(buf_frame)

            # ২. চলমান রেকর্ডিং সেশনে ফ্রেম ফিড করা
            for inc_id, session in list(self._active_sessions.items()):
                if not session.is_finalized:
                    session.post_frames.append(buf_frame)

                    # যদি স্ন্যাপশট ফ্রেম সেট না থাকে, বর্তমান ফ্রেমকে ধরে রাখা
                    if session.best_snapshot_frame is None:
                        session.best_snapshot_frame = frame_copy

                    if session.is_ready_to_export:
                        session.is_finalized = True
                        sessions_to_export.append(session)
                        del self._active_sessions[inc_id]

        # ৩. ব্যাকগ্রাউন্ড থ্রেডে ভিডিও এনকোডিং পাঠানো
        for s in sessions_to_export:
            self._executor.submit(self._export_clip_and_snapshot, s)

    def trigger_recording(self, incident: Incident, camera_id: str = "cam_001") -> bool:
        """একটি ইনসিডেন্টের জন্য নতুন ক্লিপ রেকর্ডিং সেশন শুরু করো"""
        with self._lock:
            inc_id = incident.incident_id

            # ইতিমধ্যে রেকর্ড হচ্ছে কি না চেক
            if inc_id in self._active_sessions:
                logger.debug(f"Incident #{inc_id}-এর জন্য ইতিমধ্যে ক্লিপ রেকর্ডিং চলমান")
                return False

            # রুলিং বাফার থেকে তৎক্ষণাৎ সব প্রি-ফ্রেম সংগ্রহ
            pre_frames_snapshot = list(self._rolling_buffer)
            target_post = max(int(self.fps * self.post_buffer_seconds), 8)

            # স্ন্যাপশটের জন্য ফ্রেম নির্বাচন (রুলিং বাফারের সর্বশেষ ফ্রেম)
            snap_frame = pre_frames_snapshot[-1].frame if pre_frames_snapshot else None

            session = ClipSession(
                incident=incident,
                camera_id=camera_id,
                pre_frames=pre_frames_snapshot,
                post_frames=[],
                target_post_frames=target_post,
                best_snapshot_frame=snap_frame,
            )

            self._active_sessions[inc_id] = session
            logger.info(
                f"🎬 Incident #{inc_id} ({incident.event_type}) ক্লিপ রেকর্ডিং শুরু: "
                f"Pre-frames={len(pre_frames_snapshot)}, Target post-frames={target_post}"
            )
            return True

    def _export_clip_and_snapshot(self, session: ClipSession) -> None:
        """ব্যাকগ্রাউন্ডে MP4 ক্লিপ এবং JPEG স্ন্যাপশট ফাইল লেখা"""
        try:
            inc = session.incident
            inc_id = inc.incident_id
            all_frames = session.pre_frames + session.post_frames

            if not all_frames:
                logger.warning(f"Incident #{inc_id}-এর জন্য কোনো ফ্রেম পাওয়া যায়নি, ক্লিপ সেভ বাতিল")
                return

            first_frame = all_frames[0].frame
            height, width = first_frame.shape[:2]

            # ১. স্ন্যাপশট JPEG সেভ
            snapshot_filename = f"{inc_id}.jpg"
            snapshot_path = self.snapshots_dir / snapshot_filename
            snap_frame = session.best_snapshot_frame if session.best_snapshot_frame is not None else first_frame
            cv2.imwrite(str(snapshot_path), snap_frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
            self._snapshots_saved_count += 1
            logger.info(f"📸 Snapshot সংরক্ষিত: {snapshot_path.name} ({width}x{height})")

            # ২. ভিডিও MP4 ক্লিপ সেভ
            clip_filename = f"{inc_id}.mp4"
            clip_path = self.clips_dir / clip_filename

            fourcc = cv2.VideoWriter_fourcc(*self.video_codec)
            writer = cv2.VideoWriter(str(clip_path), fourcc, self.fps, (width, height))

            if not writer.isOpened():
                # ফলব্যাক কোডেক চেষ্টা (XVID / mp4v)
                logger.warning(f"ভিডিও কোডেক '{self.video_codec}' ব্যর্থ, ফলব্যাক 'mp4v' চেষ্টা...")
                fourcc = cv2.VideoWriter_fourcc(*"mp4v")
                writer = cv2.VideoWriter(str(clip_path), fourcc, self.fps, (width, height))

            if not writer.isOpened():
                logger.error(f"❌ VideoWriter খুলতে ব্যর্থ: {clip_path}")
                return

            for bf in all_frames:
                # ফ্রেমের সাইজ মিল না থাকলে রিসাইজ করা
                if bf.frame.shape[:2] != (height, width):
                    resized = cv2.resize(bf.frame, (width, height))
                    writer.write(resized)
                else:
                    writer.write(bf.frame)

            writer.release()
            self._clips_saved_count += 1

            clip_size = clip_path.stat().st_size if clip_path.exists() else 0
            duration_sec = len(all_frames) / self.fps

            logger.success(
                f"🎥 Incident #{inc_id} ক্লিপ সফলভাবে সংরক্ষিত: {clip_path.name} "
                f"({duration_sec:.1f}s, {len(all_frames)} frames, {clip_size / 1024:.1f} KB)"
            )

            # ৩. ইনসিডেন্ট অবজেক্টে ক্লিপ রেফারেন্স পাথ সেট করা
            inc.clip_reference = f"/clips/{clip_filename}"
            inc.snapshot_path = f"/snapshots/{snapshot_filename}"

            # ৪. রেজিস্টার্ড কলব্যাক এক্সিকিউট
            for cb in list(self._on_clip_ready_callbacks):
                try:
                    cb(inc, clip_path, snapshot_path)
                except Exception as cb_err:
                    logger.error(f"On-clip-ready callback error: {cb_err}")

        except Exception as e:
            logger.error(f"ক্লিপ এক্সপোর্ট করার সময় ত্রুটি: {e}", exc_info=True)

    def flush_active_sessions(self) -> None:
        """অ্যাপ বন্ধের সময় বাকি থাকা সব সেশন তৎক্ষণাৎ এক্সপোর্ট করো"""
        with self._lock:
            remaining = list(self._active_sessions.values())
            self._active_sessions.clear()

        for s in remaining:
            self._export_clip_and_snapshot(s)

    def close(self) -> None:
        """রিসোর্স রিলিজ এবং এক্সিকিউটর শাটডাউন"""
        self.flush_active_sessions()
        self._executor.shutdown(wait=True)
        logger.info("ClipRecorder বন্ধ করা হয়েছে")

    @property
    def active_recordings_count(self) -> int:
        with self._lock:
            return len(self._active_sessions)

    @property
    def clips_saved_count(self) -> int:
        return self._clips_saved_count

    @property
    def snapshots_saved_count(self) -> int:
        return self._snapshots_saved_count
