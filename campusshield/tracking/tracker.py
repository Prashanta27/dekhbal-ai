"""Dekhbal.ai — Person Tracker (ByteTrack)

Plan Part 3: Ultralytics built-in ByteTrack ব্যবহার করে
multi-object tracking। model.track() একই call-এ
detection + tracking দুটোই করে — আলাদা detector লাগে না।

প্রতি tracked person-এর একটা স্থির track_id থাকবে
ফ্রেম জুড়ে — Phase 5 (FallRule) এই track_id দিয়ে
state machine চালাবে।
"""

from __future__ import annotations

import numpy as np
from loguru import logger
from ultralytics import YOLO

from campusshield.config.settings import settings
from campusshield.cv.detector import Detection, FrameDetections


class PersonTracker:
    """YOLOv8 + ByteTrack Person Tracker

    Ultralytics-এর model.track() ব্যবহার করে — আলাদা
    tracker library install করতে হয় না।

    Plan Part 3 parameters:
    - tracker: bytetrack.yaml
    - track_thresh: 0.5
    - track_buffer: 30 frames
    - match_thresh: 0.8
    """

    def __init__(
        self,
        model_path: str | None = None,
        confidence: float | None = None,
        iou: float | None = None,
        device: str | None = None,
    ):
        self.model_path = model_path or settings.detection.model
        self.confidence = confidence or settings.detection.confidence
        self.iou = iou or settings.detection.iou
        self.person_class_id = settings.detection.person_class_id
        self.device = device

        self._model: YOLO | None = None
        self._frame_count = 0

    def load(self) -> None:
        """Model load করো।"""
        logger.info(f"YOLO model load হচ্ছে (tracking mode): {self.model_path}")
        self._model = YOLO(self.model_path)
        device_info = self.device or "auto"
        logger.info(
            f"Tracker ready | tracker=bytetrack | "
            f"confidence={self.confidence} | device={device_info}"
        )

    def track(self, frame: np.ndarray) -> FrameDetections:
        """এক ফ্রেমে detection + tracking চালাও।

        Args:
            frame: BGR image (OpenCV format)

        Returns:
            FrameDetections — প্রতি Detection-এ track_id সহ
        """
        if self._model is None:
            raise RuntimeError("Model load হয়নি! প্রথমে .load() call করো।")

        self._frame_count += 1

        # model.track() — detection + ByteTrack একসাথে
        # persist=True: ফ্রেম জুড়ে track state মনে রাখবে
        track_kwargs: dict = {
            "source": frame,
            "conf": self.confidence,
            "iou": self.iou,
            "classes": [self.person_class_id],
            "imgsz": settings.detection.imgsz,
            "tracker": settings.tracking.tracker,
            "persist": True,  # গুরুত্বপূর্ণ: এটা ছাড়া track_id ধরে রাখবে না
            "verbose": False,
        }
        if self.device is not None:
            track_kwargs["device"] = self.device

        results = self._model.track(**track_kwargs)

        # Parse results
        detections: list[Detection] = []
        inference_time = 0.0

        if results and len(results) > 0:
            result = results[0]
            inference_time = result.speed.get("inference", 0.0)

            if result.boxes is not None and len(result.boxes) > 0:
                for box in result.boxes:
                    x1, y1, x2, y2 = box.xyxy[0].cpu().numpy().astype(int)
                    conf = float(box.conf[0].cpu().numpy())

                    # track_id পাওয়া — box.id None হতে পারে
                    # (প্রথম কয়েক ফ্রেমে tracker এখনো assign না করলে)
                    tid = None
                    if box.id is not None:
                        tid = int(box.id[0].cpu().numpy())

                    detections.append(Detection(
                        bbox=(int(x1), int(y1), int(x2), int(y2)),
                        confidence=conf,
                        class_id=0,
                        class_name="person",
                        track_id=tid,
                    ))

        return FrameDetections(
            detections=detections,
            frame_index=self._frame_count,
            inference_time_ms=inference_time,
        )

    def reset(self) -> None:
        """Tracker state reset করো (নতুন video শুরু করলে)।

        model.track() persist=True দিলে আগের video-র
        track state মনে রাখে — নতুন video-তে সেটা ভুল হবে।
        তাই video বদলালে reset() call করো।
        """
        if self._model is not None:
            # Ultralytics internally tracker reset করে
            # নতুন model instance-ই সবচেয়ে নির্ভরযোগ্য reset
            self._model = YOLO(self.model_path)
        self._frame_count = 0
        logger.info("Tracker state reset হয়েছে")

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    @property
    def frames_processed(self) -> int:
        return self._frame_count
