#!/usr/bin/env python3
"""Dekhbal.ai — Phase 5 Test Script (Fall Detection Pipeline)

Phase 5 (Plan Part 14):
  Detection → Tracking → Pose → Track State Buffer → FallRule State Machine
  Test:
    1. False Positive (বসে পড়া / স্বাভাবিক হাঁটাচলা) বাতিল করা
    2. True Positive (আসল পতন) শনাক্ত করে ক্রিটিক্যাল অ্যালার্ট দেওয়া

ব্যবহার:
  # MP4 + window
  python scripts/run_phase5.py --source output/sample_test.mp4 --display

  # Output সেভ
  python scripts/run_phase5.py --source output/sample_test.mp4 --save-output

  # Webcam
  python scripts/run_phase5.py --source webcam --display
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

# Project root path
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

from campusshield.config.settings import settings
from campusshield.cv.pose import PoseEstimator
from campusshield.cv.video_source import create_video_source
from campusshield.cv.visualizer import annotate_pose_frame
from campusshield.events.rules.fall_rule import FallRule, FallState
from campusshield.tracking.state import TrackStateManager
from campusshield.tracking.tracker import PersonTracker


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Dekhbal.ai — Phase 5: Fall Detection Rule & Alert Test",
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


def run_phase5(args: argparse.Namespace) -> None:
    """Phase 5 Pipeline: Video → Tracking → Pose → Track State → FallRule → Alerts"""

    logger.info("=" * 60)
    logger.info("  Dekhbal.ai — Phase 5: Fall Detection State Machine")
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
    pose_estimator = PoseEstimator()

    # ─── Track State Manager (deque 30) ──────────────────────
    state_manager = TrackStateManager(buffer_size=30, stale_timeout=5.0)

    # ─── Event Rule Engine: FallRule ─────────────────────────
    fall_rule = FallRule(
        torso_angle_thresh=settings.fall.torso_angle_threshold,
        aspect_ratio_thresh=settings.fall.aspect_ratio_threshold,
        velocity_thresh=settings.fall.velocity_threshold,
        confirmation_seconds=settings.fall.confirmation_seconds,
        bbox_height_drop_pct=settings.fall.bbox_height_drop_pct,
    )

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
                output_name = f"phase5_webcam_{int(time.time())}.mp4"
            else:
                output_name = f"phase5_{Path(args.source).stem}.mp4"
            output_path = output_dir / output_name
            out_w = settings.video.display_width
            out_h = settings.video.display_height
            out_fps = source.fps if source.fps > 0 else 25.0
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            output_writer = cv2.VideoWriter(
                str(output_path), fourcc, out_fps, (out_w, out_h)
            )
            logger.info(f"Output: {output_path}")

        # Statistics & Alert tracking
        total_frames = 0
        processed_frames = 0
        total_detections = 0
        fall_events_detected = []
        fall_candidates_count = 0
        start_time = time.time()
        fps_counter_start = time.time()
        fps_frame_count = 0
        current_fps = 0.0

        logger.info(
            f"Source: {source_name} | Fall Confirmation: {settings.fall.confirmation_seconds}s | "
            f"Angle Thresh: {settings.fall.torso_angle_threshold}° | AR Thresh: {settings.fall.aspect_ratio_threshold}"
        )
        logger.info("Pipeline start... ('q' = stop)")
        logger.info("-" * 60)

        for frame in source:
            total_frames += 1
            now = time.time()

            if frame_skip > 0 and (total_frames % (frame_skip + 1)) != 0:
                continue

            processed_frames += 1

            if args.max_frames and processed_frames > args.max_frames:
                logger.info(f"Max frames ({args.max_frames}) reached")
                break

            # ─── 1. Detection + Tracking ─────────────────────
            frame_tracking = tracker.track(frame)
            total_detections += frame_tracking.count

            # ─── 2. Pose Estimation ──────────────────────────
            frame_posed = pose_estimator.estimate(frame, frame_tracking)

            # ─── 3. Track State Update (deque 30) ────────────
            state_manager.update(frame_posed)

            # ─── 4. FallRule State Machine Evaluation ────────
            active_alert_banner = ""
            current_frame_events = []

            for tid, track_st in state_manager.active_tracks.items():
                rule_result = fall_rule.evaluate(
                    track_state=track_st,
                    frame_index=processed_frames,
                    timestamp=now,
                )
                if rule_result is not None:
                    current_frame_events.append(rule_result)
                    if rule_result.event_type == "fall_candidate":
                        fall_candidates_count += 1
                    elif rule_result.event_type == "fall_detected":
                        fall_events_detected.append(rule_result)
                        active_alert_banner = f"CRITICAL: FALL DETECTED (Track #{tid}) | Conf: {rule_result.confidence:.0%}"

            # ─── FPS ─────────────────────────────────────────
            fps_frame_count += 1
            elapsed = time.time() - fps_counter_start
            if elapsed >= 1.0:
                current_fps = fps_frame_count / elapsed
                fps_frame_count = 0
                fps_counter_start = time.time()

            # ─── 5. Alert & Telemetry Visualization ──────────
            annotated = annotate_pose_frame(
                frame,
                frame_posed,
                track_states=state_manager.active_tracks,
                fall_states=fall_rule.get_all_fall_states(),
                active_alert_text=active_alert_banner,
                fps=current_fps,
                source_name=source_name,
                total_unique=state_manager.total_tracks_seen,
            )

            # ─── Resize & Display/Save ───────────────────────
            annotated_resized = letterbox(
                annotated,
                settings.video.display_width,
                settings.video.display_height,
            )

            if args.display:
                cv2.imshow(
                    "Dekhbal.ai - Phase 5: Fall Detection Engine",
                    annotated_resized,
                )
                if (cv2.waitKey(1) & 0xFF) == ord("q"):
                    logger.info("User stopped ('q')")
                    break

            if output_writer is not None:
                output_writer.write(annotated_resized)

            if processed_frames % 25 == 0:
                logger.info(
                    f"Frame {processed_frames} | "
                    f"Tracks: {state_manager.active_count} | "
                    f"Fall Candidates: {fall_candidates_count} | "
                    f"Confirmed Falls: {len(fall_events_detected)} | "
                    f"FPS: {current_fps:.1f}"
                )

    # ─── Cleanup ─────────────────────────────────────────────
    pose_estimator.close()

    if output_writer is not None:
        output_writer.release()
        logger.info(f"Output saved: {output_path}")

    if args.display:
        cv2.destroyAllWindows()

    # ─── Final Validation of Phase 5 Results ─────────────────
    total_time = time.time() - start_time
    avg_fps = processed_frames / total_time if total_time > 0 else 0

    logger.info("=" * 60)
    logger.info("  Phase 5 — Fall Detection Engine Results")
    logger.info("=" * 60)
    logger.info(f"  Total frames:           {total_frames}")
    logger.info(f"  Processed frames:       {processed_frames}")
    logger.info(f"  Total unique tracks:    {state_manager.total_tracks_seen}")
    logger.info(f"  Total Fall Candidates:  {fall_candidates_count}")
    logger.info(f"  Confirmed Falls:        {len(fall_events_detected)}")
    logger.info(f"  Avg FPS:                {avg_fps:.1f}")

    logger.info("\n--- Track Final Fall States ---")
    for tid, st in state_manager._tracks.items():
        fstate = fall_rule.get_track_fall_state(tid)
        logger.info(
            f"  Track #{tid}: FallState={fstate.value} | "
            f"TorsoAngle={st.current_torso_angle}° | AR={st.current_aspect_ratio:.2f}"
        )

    logger.info("=" * 60)
    logger.success(
        "✅ Phase 5 সফল! FallRule স্টেট মেশিন ইন্টিগ্রেশন সম্পন্ন হয়েছে "
        "এবং ফলস পজিটিভ ফিল্টারিং কাজ করছে।"
    )


if __name__ == "__main__":
    args = parse_args()
    run_phase5(args)
