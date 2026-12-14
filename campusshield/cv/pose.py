"""Dekhbal.ai — Pose Estimator (MediaPipe BlazePose)

Plan Part 3: Tracking → Pose
- MediaPipe Pose (33 keypoints)
- Single-person model — প্রতি tracked person-এর bbox crop করে চালানো হয়
- Full-frame pixel coordinates-এ keypoints রূপান্তর করে
- Phase 5 (FallRule)-এর জন্য torso angle, velocity, aspect ratio প্রস্তুতি
"""

from __future__ import annotations

import urllib.request
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
from loguru import logger

from campusshield.config.settings import settings
from campusshield.cv.detector import Detection, FrameDetections, Keypoint, PersonPose, LANDMARK_NAMES

# MediaPipe model URLs (Google Storage CDN)
MODEL_URLS = {
    0: ("pose_landmarker_lite.task", "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/latest/pose_landmarker_lite.task"),
    1: ("pose_landmarker_full.task", "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/latest/pose_landmarker_full.task"),
    2: ("pose_landmarker_heavy.task", "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_heavy/float16/latest/pose_landmarker_heavy.task"),
}


class PoseEstimator:
    """MediaPipe Pose Estimator Wrapper

    Plan Part 3:
    - Bbox crop করে প্রতি person-এর 33 keypoints বের করে
    - Bbox padding দিয়ে মাথা ও পা যাতে কেটে না যায় তা নিশ্চিত করে
    - Keypoint-গুলোকে full frame pixel coordinate-এ রূপান্তর করে
    """

    def __init__(
        self,
        model_complexity: int | None = None,
        min_detection_confidence: float | None = None,
        min_tracking_confidence: float | None = None,
        min_visibility: float | None = None,
        bbox_padding: float | None = None,
    ):
        self.complexity = model_complexity if model_complexity is not None else settings.pose.model_complexity
        self.min_detection_confidence = (
            min_detection_confidence if min_detection_confidence is not None else settings.pose.min_detection_confidence
        )
        self.min_tracking_confidence = (
            min_tracking_confidence if min_tracking_confidence is not None else settings.pose.min_tracking_confidence
        )
        self.min_visibility = (
            min_visibility if min_visibility is not None else settings.pose.min_visibility
        )
        self.bbox_padding = (
            bbox_padding if bbox_padding is not None else settings.pose.bbox_padding
        )

        self._landmarker = None
        self._models_dir = settings.models_dir
        self._models_dir.mkdir(parents=True, exist_ok=True)

    def _ensure_model(self) -> Path:
        """মডেল ফাইল না থাকলে ডাউনলোড করো"""
        filename, url = MODEL_URLS.get(self.complexity, MODEL_URLS[1])
        model_path = self._models_dir / filename

        if not model_path.exists():
            logger.info(f"MediaPipe Pose মডেল ডাউনলোড হচ্ছে: {filename}...")
            try:
                urllib.request.urlretrieve(url, str(model_path))
                logger.success(f"মডেল ডাউনলোড সম্পন্ন: {model_path} ({model_path.stat().st_size / 1024 / 1024:.1f} MB)")
            except Exception as e:
                logger.error(f"মডেল ডাউনলোডে ত্রুটি: {e}")
                # Fallback to lite if exists
                lite_path = self._models_dir / "pose_landmarker_lite.task"
                if lite_path.exists():
                    logger.warning(f"Fallback lite model ব্যবহার করা হচ্ছে: {lite_path}")
                    return lite_path
                raise

        return model_path

    def load(self) -> None:
        """MediaPipe PoseLandmarker লোড করো"""
        model_path = self._ensure_model()
        logger.info(f"MediaPipe PoseLandmarker লোড হচ্ছে: {model_path.name}")

        BaseOptions = mp.tasks.BaseOptions
        PoseLandmarker = mp.tasks.vision.PoseLandmarker
        PoseLandmarkerOptions = mp.tasks.vision.PoseLandmarkerOptions
        VisionRunningMode = mp.tasks.vision.RunningMode

        options = PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(model_path)),
            running_mode=VisionRunningMode.IMAGE,
            min_pose_detection_confidence=self.min_detection_confidence,
            min_tracking_confidence=self.min_tracking_confidence,
            num_poses=1,
        )

        self._landmarker = PoseLandmarker.create_from_options(options)
        logger.info("PoseEstimator প্রস্তুত ✅")

    def estimate(
        self, frame: np.ndarray, frame_detections: FrameDetections
    ) -> FrameDetections:
        """সব detected person-এর pose বের করো।

        Args:
            frame: পুরো BGR ফ্রেম (OpenCV format)
            frame_detections: Detection/Tracking থেকে পাওয়া FrameDetections

        Returns:
            আপডেট করা FrameDetections (প্রতি Detection.pose সেট থাকবে)
        """
        if self._landmarker is None:
            raise RuntimeError("PoseEstimator লোড হয়নি! প্রথমে .load() কল করুন।")

        h, w = frame.shape[:2]

        for det in frame_detections.detections:
            # Bbox padding (10% padding চারপাশে যাতে মাথা/পা বাদ না পড়ে)
            x1, y1, x2, y2 = det.bbox
            pad_w = int(det.width * self.bbox_padding)
            pad_h = int(det.height * self.bbox_padding)

            crop_x1 = max(0, x1 - pad_w)
            crop_y1 = max(0, y1 - pad_h)
            crop_x2 = min(w, x2 + pad_w)
            crop_y2 = min(h, y2 + pad_h)

            crop_w = crop_x2 - crop_x1
            crop_h = crop_y2 - crop_y1

            if crop_w < 20 or crop_h < 20:
                continue

            crop = frame[crop_y1:crop_y2, crop_x1:crop_x2]
            crop_rgb = cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)
            mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=crop_rgb)

            try:
                result = self._landmarker.detect(mp_img)
            except Exception as e:
                logger.debug(f"Pose inference exception: {e}")
                continue

            if result.pose_landmarks and len(result.pose_landmarks) > 0:
                raw_landmarks = result.pose_landmarks[0]
                keypoints: list[Keypoint] = []

                for idx, lm in enumerate(raw_landmarks):
                    # Normalized crop coord -> Full frame pixel coord
                    full_x = int(crop_x1 + lm.x * crop_w)
                    full_y = int(crop_y1 + lm.y * crop_h)

                    # Clamp to frame boundary
                    full_x = max(0, min(w - 1, full_x))
                    full_y = max(0, min(h - 1, full_y))

                    vis = float(getattr(lm, "visibility", 1.0) or 1.0)

                    keypoints.append(
                        Keypoint(
                            x=full_x,
                            y=full_y,
                            confidence=vis,
                            name=LANDMARK_NAMES.get(idx, f"kp_{idx}"),
                            index=idx,
                        )
                    )

                det.pose = PersonPose(keypoints=keypoints)

        return frame_detections

    def close(self) -> None:
        """রিসোর্স মুক্ত করো"""
        if self._landmarker is not None:
            self._landmarker.close()
            self._landmarker = None
            logger.info("PoseEstimator বন্ধ হয়েছে")
