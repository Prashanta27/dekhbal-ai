#!/usr/bin/env python3
"""Dekhbal.ai — Phase 3 Test Script

Phase 3 (Plan Part 14):
  Tracking → Pose (MediaPipe BlazePose 33 keypoints)
  Test: প্রতি tracked person-এর keypoints পাওয়া যাচ্ছে কি না

ব্যবহার:
  # MP4 + window
  python scripts/run_phase3.py --source output/sample_test.mp4 --display

  # Webcam
  python scripts/run_phase3.py --source webcam --display

  # Output সেভ
  python scripts/run_phase3.py --source output/sample_test.mp4 --save-output
"""

import argparse
import sys
import time
from pathlib import Path

import cv2
from loguru import logger

# Windows console encoding fix
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

# Project root path-এ যোগ
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

from campusshield.config.settings import settings
from campusshield.cv.pose import PoseEstimator
from campusshield.cv.video_source import create_video_source
from campusshield.cv.visualizer import annotate_pose_frame
from campusshield.tracking.state import TrackStateManager
from campusshield.tracking.tracker import PersonTracker


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Dekhbal.ai — Phase 3: Tracking + Pose Estimation Test",
    )
    parser.add_argument(
        "--source",
        type=str,
        required=True,
        help="Video source: MP4 path, 'webcam', or RTSP URL",
    )
    parser.add_argument("--webcam-index", type=int, default=0)
    parser.add_argument("--model", type=str, default=None)
    parser.add_argument("--confidence", type=float, default=None)
    parser.add_argument("--device", type=str, default=None)
    parser.add_argument("--frame-skip", type=int, default=None)
    parser.add_argument(
        "--pose-complexity",
        type=int,
        default=None,
        help="0=lite, 1=full, 2=heavy",
    )
    parser.add_argument("--display", action="store_true")
    parser.add_argument("--save-output", action="store_true")
    parser.add_argument("--max-frames", type=int, default=None)
    return parser.parse_args()


def letterbox(frame, target_w: int, target_h: int):
    """Aspect ratio preserve resize + black padding."""
    h, w = frame.shape[:2]
    scale = min(target_w / w, target_h / h)
    new_w, new_h = int(w * scale), int(h * scale)
    resized = cv2.resize(frame, (new_w, new_h))
    return cv2.copyMakeBorder(
        resized,
        (target_h - new_h) // 2,
        target_h - new_h - (target_h - new_h) // 2,
        (target_w - new_w) // 2,
        target_w - new_w - (target_w - new_w) // 2,
        cv2.BORDER_CONSTANT,
        value=(0, 0, 0),
    )


def run_phase3(args: argparse.Namespace) -> None:
    """Phase 3 pipeline: Video → Tracking → MediaPipe Pose → Annotated Output"""

    logger.info("=" * 60)
    logger.info("  Dekhbal.ai — Phase 3: Tracking + Pose Estimation")
    logger.info("=" * 60)

    frame_skip = (
        args.frame_skip if args.frame_skip is not None else settings.video.frame_skip
    )

    # ─── Video Source ────────────────────────────────────────
    if args.source.lower() == "webcam":
        source = create_video_source(args.webcam_index)
        source_name = f"Webcam {args.webcam_index}"
    else:
        source = create_video_source(args.source)
        source_name = Path(args.source).name

    # ─── Tracker (ByteTrack) ─────────────────────────────────
    tracker = PersonTracker(
        model_path=args.model,
        confidence=args.confidence,
        device=args.device,
    )

    # ─── Pose Estimator (MediaPipe) ──────────────────────────
    pose_estimator = PoseEstimator(
        model_complexity=args.pose_complexity,
    )

    # ─── Track State Manager ─────────────────────────────────
    state_manager = TrackStateManager(stale_timeout=5.0)

    # ─── Output writer ───────────────────────────────────────
    output_writer: cv2.VideoWriter | None = None
    output_path: Path | None = None

    with source:
        tracker.load()
        pose_estimator.load()

        if args.save_output:
            output_dir = project_root / "output"
            output_dir.mkdir(exist_ok=True)
            if args.source.lower() == "webcam":
                output_name = f"phase3_webcam_{int(time.time())}.mp4"
            else:
                output_name = f"phase3_{Path(args.source).stem}.mp4"
            output_path = output_dir / output_name
            out_w = settings.video.display_width
            out_h = settings.video.display_height
            out_fps = source.fps if source.fps > 0 else 25.0
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            output_writer = cv2.VideoWriter(
                str(output_path), fourcc, out_fps, (out_w, out_h)
            )
            logger.info(f"Output: {output_path}")

        # Stats
        total_frames = 0
        processed_frames = 0
        total_detections = 0
        total_poses_estimated = 0
        start_time = time.time()
        fps_counter_start = time.time()
        fps_frame_count = 0
        current_fps = 0.0

        logger.info(f"Source: {source_name} | Frame skip: {frame_skip}")
        logger.info("Pipeline start... ('q' = stop)")
        logger.info("-" * 60)

        for frame in source:
            total_frames += 1

            # Frame skipping
            if frame_skip > 0 and (total_frames % (frame_skip + 1)) != 0:
                continue

            processed_frames += 1

            if args.max_frames and processed_frames > args.max_frames:
                logger.info(f"Max frames ({args.max_frames}) reached")
                break

            # ─── Step 1: Detection + Tracking ────────────────
            frame_tracking = tracker.track(frame)
            total_detections += frame_tracking.count

            # ─── Step 2: Pose Estimation ─────────────────────
            frame_posed = pose_estimator.estimate(frame, frame_tracking)
            frame_poses = sum(
                1
                for d in frame_posed.detections
                if d.pose is not None and d.pose.count > 0
            )
            total_poses_estimated += frame_poses

            # ─── Step 3: Track State Update ──────────────────
            state_manager.update(frame_posed)

            # ─── FPS ─────────────────────────────────────────
            fps_frame_count += 1
            elapsed = time.time() - fps_counter_start
            if elapsed >= 1.0:
                current_fps = fps_frame_count / elapsed
                fps_frame_count = 0
                fps_counter_start = time.time()

            # ─── Step 4: Annotate Frame (Boxes + Trails + Skeletons) ─
            annotated = annotate_pose_frame(
                frame,
                frame_posed,
                track_states=state_manager.active_tracks,
                fps=current_fps,
                source_name=source_name,
                total_unique=state_manager.total_tracks_seen,
            )

            # ─── Resize ─────────────────────────────────────
            annotated_resized = letterbox(
                annotated,
                settings.video.display_width,
                settings.video.display_height,
            )

            # ─── Display ─────────────────────────────────────
            if args.display:
                cv2.imshow(
                    "Dekhbal.ai - Phase 3: Tracking + Pose", annotated_resized
                )
                if (cv2.waitKey(1) & 0xFF) == ord("q"):
                    logger.info("User stopped ('q')")
                    break

            # ─── Save ────────────────────────────────────────
            if output_writer is not None:
                output_writer.write(annotated_resized)

            # ─── Periodic log ────────────────────────────────
            if processed_frames % 25 == 0:
                logger.info(
                    f"Frame {processed_frames} | "
                    f"Persons: {frame_posed.count} | "
                    f"Poses: {frame_poses} | "
                    f"Unique Tracks: {state_manager.total_tracks_seen} | "
                    f"FPS: {current_fps:.1f}"
                )

    # ─── Cleanup ─────────────────────────────────────────────
    pose_estimator.close()

    if output_writer is not None:
        output_writer.release()
        logger.info(f"Output saved: {output_path}")

    if args.display:
        cv2.destroyAllWindows()

    # ─── Final Stats ─────────────────────────────────────────
    total_time = time.time() - start_time
    avg_fps = processed_frames / total_time if total_time > 0 else 0

    logger.info("=" * 60)
    logger.info("  Phase 3 — Results")
    logger.info("=" * 60)
    logger.info(f"  Total frames:         {total_frames}")
    logger.info(f"  Processed frames:     {processed_frames}")
    logger.info(f"  Frame skip:           {frame_skip}")
    logger.info(f"  Total detections:     {total_detections}")
    logger.info(f"  Total poses detected: {total_poses_estimated}")
    logger.info(f"  Unique tracks:        {state_manager.total_tracks_seen}")
    logger.info(f"  Avg FPS:              {avg_fps:.1f}")
    logger.info(f"  Total time:           {total_time:.1f}s")
    if output_path:
        logger.info(f"  Output file:          {output_path}")
    logger.info("=" * 60)

    # ─── Success check ───────────────────────────────────────
    if total_poses_estimated > 0:
        logger.success(
            f"✅ Phase 3 সফল! {total_poses_estimated} poses successfully estimated "
            f"across {processed_frames} frames."
        )
    else:
        logger.warning(
            "⚠️ কোনো pose পাওয়া যায়নি! কনফিগারেশন চেক করুন।"
        )


if __name__ == "__main__":
    args = parse_args()
    run_phase3(args)
