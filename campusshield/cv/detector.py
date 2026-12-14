"""Dekhbal.ai — Person Detector

Plan Part 3: YOLOv8 দিয়ে person detection।
শুধু person class (COCO class_id=0) detect করবে।
Bounding box + confidence return করবে।
"""

from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np
from loguru import logger
from ultralytics import YOLO

from campusshield.config.settings import settings


@dataclass
class Keypoint:
    """একটা pose keypoint (MediaPipe landmark)"""
    x: int                # pixel x (full frame coordinate)
    y: int                # pixel y (full frame coordinate)
    confidence: float     # visibility score 0.0 - 1.0
    name: str = ""        # landmark name (e.g. "nose", "left_shoulder")
    index: int = -1       # MediaPipe landmark index (0-32)


# MediaPipe Pose landmark index → name mapping
# Phase 5 FallRule-এ key landmarks: nose, shoulders, hips, knees, ankles
LANDMARK_NAMES: dict[int, str] = {
    0: "nose",
    1: "left_eye_inner", 2: "left_eye", 3: "left_eye_outer",
    4: "right_eye_inner", 5: "right_eye", 6: "right_eye_outer",
    7: "left_ear", 8: "right_ear",
    9: "mouth_left", 10: "mouth_right",
    11: "left_shoulder", 12: "right_shoulder",
    13: "left_elbow", 14: "right_elbow",
    15: "left_wrist", 16: "right_wrist",
    17: "left_pinky", 18: "right_pinky",
    19: "left_index", 20: "right_index",
    21: "left_thumb", 22: "right_thumb",
    23: "left_hip", 24: "right_hip",
    25: "left_knee", 26: "right_knee",
    27: "left_ankle", 28: "right_ankle",
    29: "left_heel", 30: "right_heel",
    31: "left_foot_index", 32: "right_foot_index",
}


@dataclass
class PersonPose:
    """একজন person-এর পুরো pose (33 keypoints)"""
    keypoints: list[Keypoint] = field(default_factory=list)

    def get(self, name: str) -> Keypoint | None:
        """নাম দিয়ে keypoint খোঁজো"""
        for kp in self.keypoints:
            if kp.name == name:
                return kp
        return None

    def get_by_index(self, idx: int) -> Keypoint | None:
        """Index দিয়ে keypoint খোঁজো"""
        for kp in self.keypoints:
            if kp.index == idx:
                return kp
        return None

    @property
    def nose(self) -> Keypoint | None:
        return self.get("nose")

    @property
    def left_shoulder(self) -> Keypoint | None:
        return self.get("left_shoulder")

    @property
    def right_shoulder(self) -> Keypoint | None:
        return self.get("right_shoulder")

    @property
    def left_hip(self) -> Keypoint | None:
        return self.get("left_hip")

    @property
    def right_hip(self) -> Keypoint | None:
        return self.get("right_hip")

    @property
    def left_knee(self) -> Keypoint | None:
        return self.get("left_knee")

    @property
    def right_knee(self) -> Keypoint | None:
        return self.get("right_knee")

    @property
    def left_ankle(self) -> Keypoint | None:
        return self.get("left_ankle")

    @property
    def right_ankle(self) -> Keypoint | None:
        return self.get("right_ankle")

    @property
    def midpoint_shoulders(self) -> tuple[int, int] | None:
        """দুই কাঁধের মধ্যবিন্দু (torso top)"""
        ls, rs = self.left_shoulder, self.right_shoulder
        if ls and rs:
            return ((ls.x + rs.x) // 2, (ls.y + rs.y) // 2)
        return None

    @property
    def midpoint_hips(self) -> tuple[int, int] | None:
        """দুই hip-এর মধ্যবিন্দু (torso bottom)"""
        lh, rh = self.left_hip, self.right_hip
        if lh and rh:
            return ((lh.x + rh.x) // 2, (lh.y + rh.y) // 2)
        return None

    @property
    def visible_count(self) -> int:
        """কতগুলো keypoint visible (confidence > 0.5)"""
        return sum(1 for kp in self.keypoints if kp.confidence > 0.5)

    @property
    def count(self) -> int:
        return len(self.keypoints)


@dataclass
class Detection:
    """একটা detected person-এর তথ্য"""
    bbox: tuple[int, int, int, int]  # (x1, y1, x2, y2) pixel coordinates
    confidence: float                 # 0.0 - 1.0
    class_id: int = 0                # COCO person = 0
    class_name: str = "person"
    track_id: int | None = None      # None = Phase 1 (untracked), int = Phase 2+ (tracked)
    pose: PersonPose | None = None   # None = Phase 1-2, PersonPose = Phase 3+

    @property
    def center(self) -> tuple[int, int]:
        """Bounding box-এর center point"""
        x1, y1, x2, y2 = self.bbox
        return ((x1 + x2) // 2, (y1 + y2) // 2)

    @property
    def width(self) -> int:
        return self.bbox[2] - self.bbox[0]

    @property
    def height(self) -> int:
        return self.bbox[3] - self.bbox[1]

    @property
    def area(self) -> int:
        return self.width * self.height

    @property
    def aspect_ratio(self) -> float:
        """width / height — দাঁড়ানো অবস্থায় <1, শুয়ে পড়লে >1"""
        if self.height == 0:
            return 0.0
        return self.width / self.height


@dataclass
class FrameDetections:
    """একটা ফ্রেমে সব detections + metadata"""
    detections: list[Detection] = field(default_factory=list)
    frame_index: int = 0
    inference_time_ms: float = 0.0

    @property
    def count(self) -> int:
        return len(self.detections)


class PersonDetector:
    """YOLOv8 Person Detector Wrapper

    Plan Part 3 এর exact parameters:
    - Model: YOLOv8n (nano) — CPU-তেও চলবে
    - confidence threshold: 0.45
    - IoU threshold (NMS): 0.45
    - class filter: শুধু 'person' class (class_id=0)
    """

    def __init__(
        self,
        model_path: str | None = None,
        confidence: float | None = None,
        iou: float | None = None,
        device: str | None = None,
    ):
        """
        Args:
            model_path: YOLO model path/name। None হলে settings থেকে নেবে।
            confidence: Detection threshold। None হলে settings থেকে নেবে।
            iou: NMS IoU threshold। None হলে settings থেকে নেবে।
            device: 'cpu', 'cuda', 'cuda:0', etc। None হলে auto-detect।
        """
        self.model_path = model_path or settings.detection.model
        self.confidence = confidence or settings.detection.confidence
        self.iou = iou or settings.detection.iou
        self.person_class_id = settings.detection.person_class_id
        self.device = device

        self._model: YOLO | None = None
        self._frame_count = 0

    def load(self) -> None:
        """Model লোড করো। প্রথম ব্যবহারের আগে call করতে হবে।"""
        logger.info(f"YOLO model লোড হচ্ছে: {self.model_path}")
        self._model = YOLO(self.model_path)

        # Device info
        device_info = self.device or "auto"
        logger.info(
            f"Model ready | confidence={self.confidence} | "
            f"iou={self.iou} | device={device_info}"
        )

    def detect(self, frame: np.ndarray) -> FrameDetections:
        """একটা ফ্রেমে person detection চালাও।

        Args:
            frame: BGR image (OpenCV format)

        Returns:
            FrameDetections — detected persons-এর তালিকা
        """
        if self._model is None:
            raise RuntimeError("Model লোড হয়নি! প্রথমে .load() call করো।")

        self._frame_count += 1

        # YOLO inference — শুধু person class (0)
        predict_kwargs = {
            "source": frame,
            "conf": self.confidence,
            "iou": self.iou,
            "classes": [self.person_class_id],  # শুধু person
            "imgsz": settings.detection.imgsz,  # Plan Part 3: 640x640
            "verbose": False,
        }
        if self.device is not None:
            predict_kwargs["device"] = self.device

        results = self._model.predict(**predict_kwargs)

        # Results parse করো
        detections = []
        inference_time = 0.0

        if results and len(results) > 0:
            result = results[0]
            inference_time = result.speed.get("inference", 0.0)

            if result.boxes is not None:
                for box in result.boxes:
                    x1, y1, x2, y2 = box.xyxy[0].cpu().numpy().astype(int)
                    conf = float(box.conf[0].cpu().numpy())
                    cls_id = int(box.cls[0].cpu().numpy())

                    detections.append(Detection(
                        bbox=(int(x1), int(y1), int(x2), int(y2)),
                        confidence=conf,
                        class_id=cls_id,
                        class_name="person",
                    ))

        return FrameDetections(
            detections=detections,
            frame_index=self._frame_count,
            inference_time_ms=inference_time,
        )

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    @property
    def frames_processed(self) -> int:
        return self._frame_count
