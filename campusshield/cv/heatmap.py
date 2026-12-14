"""Dekhbal.ai — Spatial Motion & Dwell Heatmap Tracker (Phase 22)

ইতিমধ্যে ডিটেক্ট হওয়া পারসন সেন্টারগুলো (YOLOv8) ব্যবহার করে কোনো অতিরিক্ত ML মডেল ছাড়াই
রিয়েল-টাইম স্পেশাল হিটম্যাপ গ্রিড (24x18) এবং ঐচ্ছিক OpenCV JET কালারম্যাপ ওভারলে তৈরি করে।
"""

from __future__ import annotations

import threading
import time
from typing import Any

import cv2
import numpy as np

from campusshield.config.settings import settings
from campusshield.cv.detector import FrameDetections


class MotionHeatmapTracker:
    """থ্রেড-সেফ স্পেশাল হিটম্যাপ ও হটস্পট অ্যানালিটিক্স ট্র্যাকার"""

    def __init__(
        self,
        cols: int | None = None,
        rows: int | None = None,
        decay_factor: float | None = None,
        overlay_alpha: float | None = None,
        overlay_enabled: bool | None = None,
    ):
        self._lock = threading.RLock()
        self.cols = int(cols if cols is not None else settings.heatmap.grid_cols)
        self.rows = int(rows if rows is not None else settings.heatmap.grid_rows)
        self.decay_factor = float(
            decay_factor if decay_factor is not None else settings.heatmap.decay_factor
        )
        self.overlay_alpha = float(
            overlay_alpha if overlay_alpha is not None else settings.heatmap.overlay_alpha
        )
        self.overlay_enabled = bool(
            settings.heatmap.overlay_enabled if overlay_enabled is None else overlay_enabled
        )
        self._grid = np.zeros((self.rows, self.cols), dtype=np.float32)
        self._total_samples = 0
        self._last_updated = 0.0

    def update(self, frame_detections: FrameDetections | None, frame_width: int, frame_height: int) -> None:
        """বর্তমান ফ্রেমের ডিটেকশনগুলো স্পেশাল গ্রিডে যোগ করো"""
        if frame_width <= 0 or frame_height <= 0:
            return

        with self._lock:
            self._grid *= self.decay_factor
            if frame_detections is not None and frame_detections.detections:
                for det in frame_detections.detections:
                    cx, cy = det.center
                    col = max(0, min(self.cols - 1, int((cx / frame_width) * self.cols)))
                    row = max(0, min(self.rows - 1, int((cy / frame_height) * self.rows)))
                    self._grid[row, col] += 1.0
                    self._total_samples += 1
                    # আশেপাশের সেলে মৃদু স্প্রেড (smooth gaussian feel)
                    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        nr, nc = row + dr, col + dc
                        if 0 <= nr < self.rows and 0 <= nc < self.cols:
                            self._grid[nr, nc] += 0.35
                self._last_updated = time.time()

    def set_overlay(self, enabled: bool | None = None, alpha: float | None = None) -> dict[str, Any]:
        with self._lock:
            if enabled is not None:
                self.overlay_enabled = bool(enabled)
            if alpha is not None:
                self.overlay_alpha = max(0.1, min(0.85, float(alpha)))
            return {"overlay_enabled": self.overlay_enabled, "overlay_alpha": self.overlay_alpha}

    def reset(self) -> None:
        with self._lock:
            self._grid.fill(0.0)
            self._total_samples = 0
            self._last_updated = time.time()

    def render_overlay(self, frame: np.ndarray, force: bool = False) -> np.ndarray:
        """সক্রিয় থাকলে ফ্রেমের ওপর অর্ধ-স্বচ্ছ JET কালারম্যাপ হিটম্যাপ ওভারলে আঁকো"""
        with self._lock:
            if not (force or self.overlay_enabled):
                return frame
            max_val = float(self._grid.max())
            if max_val <= 0.05:
                return frame
            norm = np.clip((self._grid / max_val) * 255.0, 0, 255).astype(np.uint8)
            alpha = self.overlay_alpha

        fh, fw = frame.shape[:2]
        resized = cv2.resize(norm, (fw, fh), interpolation=cv2.INTER_CUBIC)
        colored = cv2.applyColorMap(resized, cv2.COLORMAP_JET)

        # কম তীব্রতার জায়গায় ব্যাকগ্রাউন্ড পরিষ্কার রাখতে মাস্ক তৈরি
        mask = resized > 18
        if not np.any(mask):
            return frame

        out = frame.copy()
        blended = cv2.addWeighted(frame, 1.0 - alpha, colored, alpha, 0.0)
        out[mask] = blended[mask]
        return out

    def get_snapshot(self, top_k: int = 5) -> dict[str, Any]:
        """ড্যাশবোর্ড রেন্ডারিংয়ের জন্য নরমালাইজড গ্রিড [0..1] ও শীর্ষ হটস্পটসমূহ"""
        with self._lock:
            max_val = float(self._grid.max())
            if max_val > 1e-6:
                norm_grid = np.round(np.clip(self._grid / max_val, 0.0, 1.0), 3)
            else:
                norm_grid = np.zeros_like(self._grid)

            active_cells = int(np.sum(norm_grid >= 0.10))
            coverage_pct = round((active_cells / float(self.rows * self.cols)) * 100.0, 1)

            # শীর্ষ ক-টি হটস্পট সেল বের করো
            flat_indices = np.argsort(self._grid, axis=None)[::-1]
            hotspots: list[dict[str, Any]] = []
            for idx in flat_indices[:top_k]:
                r, c = divmod(int(idx), self.cols)
                val = float(self._grid[r, c])
                if val <= 0.05:
                    break
                hotspots.append({
                    "row": r,
                    "col": c,
                    "norm_x": round((c + 0.5) / self.cols, 3),
                    "norm_y": round((r + 0.5) / self.rows, 3),
                    "intensity": round(float(norm_grid[r, c]), 3),
                    "raw_score": round(val, 2),
                })

            return {
                "cols": self.cols,
                "rows": self.rows,
                "overlay_enabled": self.overlay_enabled,
                "overlay_alpha": self.overlay_alpha,
                "total_samples": self._total_samples,
                "area_coverage_pct": coverage_pct,
                "hotspots": hotspots,
                "grid": norm_grid.tolist(),
                "last_updated": self._last_updated,
            }
