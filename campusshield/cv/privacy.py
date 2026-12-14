"""Dekhbal.ai — Real-Time Privacy Shield & Video Redaction (Phase 21)

GDPR / Privacy-by-Default ভিজ্যুয়াল অ্যানোনিমাইজেশন:
  - off: কোনো ব্লারিং নয় (ডিফল্ট)
  - face_blur: MediaPipe হেড ল্যান্ডমার্ক (বা BBox টপ-৩০% ফলব্যাক) ব্যবহার করে মুখ ব্লার
  - pixelate_body: সম্পূর্ণ ব্যক্তির BBox-এ পিক্সেলেশন মোজাইক
  - exempt_active_incidents: সক্রিয় জরুরি অ্যালার্টে যুক্ত ব্যক্তিকে রেড্যাকশন থেকে অব্যাহতি দেওয়া যায়
"""

from __future__ import annotations

import threading
from typing import Any

import cv2
import numpy as np
from loguru import logger

from campusshield.config.settings import settings
from campusshield.cv.detector import Detection, FrameDetections

VALID_PRIVACY_MODES = ("off", "face_blur", "pixelate_body")
_HEAD_KP_NAMES = ("nose", "left_eye", "right_eye", "left_ear", "right_ear", "mouth_left", "mouth_right")


def _clamp_roi(x1: int, y1: int, x2: int, y2: int, w: int, h: int) -> tuple[int, int, int, int] | None:
    cx1 = max(0, min(w - 1, int(x1)))
    cy1 = max(0, min(h - 1, int(y1)))
    cx2 = max(0, min(w, int(x2)))
    cy2 = max(0, min(h, int(y2)))
    if cx2 - cx1 < 4 or cy2 - cy1 < 4:
        return None
    return cx1, cy1, cx2, cy2


def _extract_head_roi(det: Detection, frame_w: int, frame_h: int) -> tuple[int, int, int, int] | None:
    bx1, by1, bx2, by2 = det.bbox
    bw = max(1, bx2 - bx1)
    bh = max(1, by2 - by1)

    if det.pose is not None:
        head_pts = []
        for name in _HEAD_KP_NAMES:
            kp = det.pose.get(name)
            if kp is not None and kp.confidence > 0.25:
                head_pts.append((kp.x, kp.y))
        if len(head_pts) >= 2:
            xs = [p[0] for p in head_pts]
            ys = [p[1] for p in head_pts]
            hx1, hx2 = min(xs), max(xs)
            hy1, hy2 = min(ys), max(ys)
            span = max(hx2 - hx1, hy2 - hy1, int(bw * 0.28), 20)
            cx = (hx1 + hx2) // 2
            cy = (hy1 + hy2) // 2
            half = int(span * 0.85)
            return _clamp_roi(cx - half, cy - half, cx + half, cy + half, frame_w, frame_h)

    # ফলব্যাক: পারসন BBox-এর উপরের ৩০% অংশ (মাথা ও মুখ অঞ্চল)
    head_h = max(16, int(bh * 0.30))
    pad_x = int(bw * 0.12)
    return _clamp_roi(bx1 + pad_x, by1, bx2 - pad_x, by1 + head_h, frame_w, frame_h)


def _blur_region(img: np.ndarray, roi: tuple[int, int, int, int], ksize: int) -> None:
    x1, y1, x2, y2 = roi
    sub = img[y1:y2, x1:x2]
    if sub.size == 0:
        return
    k = max(5, int(ksize) | 1)
    img[y1:y2, x1:x2] = cv2.GaussianBlur(sub, (k, k), 0)


def _pixelate_region(img: np.ndarray, roi: tuple[int, int, int, int], block_size: int) -> None:
    x1, y1, x2, y2 = roi
    sub = img[y1:y2, x1:x2]
    rh, rw = sub.shape[:2]
    if rh < 4 or rw < 4:
        return
    b = max(4, int(block_size))
    small_w = max(2, rw // b)
    small_h = max(2, rh // b)
    temp = cv2.resize(sub, (small_w, small_h), interpolation=cv2.INTER_LINEAR)
    img[y1:y2, x1:x2] = cv2.resize(temp, (rw, rh), interpolation=cv2.INTER_NEAREST)


class PrivacyShield:
    """থ্রেড-সেফ লাইভ প্রাইভেসি রেড্যাকশন ইঞ্জিন"""

    def __init__(
        self,
        mode: str | None = None,
        blur_strength: int | None = None,
        pixel_block_size: int | None = None,
        exempt_active_incidents: bool | None = None,
    ):
        self._lock = threading.RLock()
        raw_mode = (mode if mode is not None else settings.privacy.mode).strip().lower()
        self.mode: str = raw_mode if raw_mode in VALID_PRIVACY_MODES else "off"
        raw_k = blur_strength if blur_strength is not None else settings.privacy.blur_strength
        self.blur_strength: int = max(5, min(99, int(raw_k) | 1))
        raw_b = pixel_block_size if pixel_block_size is not None else settings.privacy.pixel_block_size
        self.pixel_block_size: int = max(4, min(48, int(raw_b)))
        self.exempt_active_incidents: bool = (
            settings.privacy.exempt_active_incidents
            if exempt_active_incidents is None
            else bool(exempt_active_incidents)
        )

    def get_config(self) -> dict[str, Any]:
        with self._lock:
            return {
                "mode": self.mode,
                "blur_strength": self.blur_strength,
                "pixel_block_size": self.pixel_block_size,
                "exempt_active_incidents": self.exempt_active_incidents,
                "available_modes": list(VALID_PRIVACY_MODES),
            }

    def update_config(
        self,
        mode: str | None = None,
        blur_strength: int | None = None,
        pixel_block_size: int | None = None,
        exempt_active_incidents: bool | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            if mode is not None:
                norm = mode.strip().lower()
                if norm not in VALID_PRIVACY_MODES:
                    raise ValueError(f"অবৈধ privacy mode '{mode}'. বৈধ: {VALID_PRIVACY_MODES}")
                self.mode = norm
            if blur_strength is not None:
                self.blur_strength = max(5, min(99, int(blur_strength) | 1))
            if pixel_block_size is not None:
                self.pixel_block_size = max(4, min(48, int(pixel_block_size)))
            if exempt_active_incidents is not None:
                self.exempt_active_incidents = bool(exempt_active_incidents)
            cfg = self.get_config()
        logger.info(
            f"🛡️ PrivacyShield আপডেট: mode={cfg['mode']}, "
            f"blur={cfg['blur_strength']}, exempt_active={cfg['exempt_active_incidents']}"
        )
        return cfg

    def apply(
        self,
        frame: np.ndarray,
        frame_detections: FrameDetections | None,
        active_incident_track_ids: set[int] | None = None,
    ) -> np.ndarray:
        """সক্রিয় প্রাইভেসি মোড অনুযায়ী ফ্রেমে ব্লার বা পিক্সেলেশন প্রয়োগ করো"""
        with self._lock:
            mode = self.mode
            ksize = self.blur_strength
            bsize = self.pixel_block_size
            exempt = self.exempt_active_incidents

        if mode == "off" or frame_detections is None or not frame_detections.detections:
            return frame

        fh, fw = frame.shape[:2]
        out = frame.copy()
        exempt_ids = active_incident_track_ids or set()

        for det in frame_detections.detections:
            if exempt and det.track_id is not None and det.track_id in exempt_ids:
                continue

            if mode == "face_blur":
                roi = _extract_head_roi(det, fw, fh)
                if roi is not None:
                    _blur_region(out, roi, ksize)
            elif mode == "pixelate_body":
                x1, y1, x2, y2 = det.bbox
                roi = _clamp_roi(x1, y1, x2, y2, fw, fh)
                if roi is not None:
                    _pixelate_region(out, roi, bsize)

        return out
