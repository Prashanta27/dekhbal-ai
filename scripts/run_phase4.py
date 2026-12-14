#!/usr/bin/env python3
"""Dekhbal.ai — Phase 4 Test Script

Phase 4 (Plan Part 14):
  Track State buffer (position/pose history in deque)
  Test: প্রতি track_id এর শেষ 30 ফ্রেমের position ও pose history deque-তে থাকছে কি না

ব্যবহার:
  # MP4 + window
  python scripts/run_phase4.py --source output/sample_test.mp4 --display

  # Webcam
  python scripts/run_phase4.py --source webcam --display

  # Output সেভ
  python scripts/run_phase4.py --source output/sample_test.mp4 --save-output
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
from campusshield.tracking.state import TrackStateManager
from campusshield.tracking.tracker import PersonTracker


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Dekhbal.ai — Phase 4: Track State Buffer & Telemetry Test",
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
        "--buffer-size",
        type=int,
        default=30,
        help="History deque maxlen (Plan Part 3: 30 frames)",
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


def run_phase4(args: argparse.Namespace) -> None:
    """Phase 4 pipeline: Video → Tracking → Pose → Track State Buffer (deque 30)"""

    logger.info("=" * 60)
    logger.info("  Dekhbal.ai — Phase 4: Track State Buffer & Telemetry")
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

    # ─── Track State Manager (deque maxlen=30) ───────────────
    state_manager = TrackStateManager(
        buffer_size=args.buffer_size,
        stale_timeout=5.0,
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
                output_name = f"phase4_webcam_{int(time.time())}.mp4"
            else:
                output_name = f"phase4_{Path(args.source).stem}.mp4"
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
        start_time = time.time()
        fps_counter_start = time.time()
        fps_frame_count = 0
        current_fps = 0.0

        logger.info(f"Source: {source_name} | Buffer Size: {args.buffer_size} | Frame skip: {frame_skip}")
        logger.info("Pipeline start... ('q' = stop)")
        logger.info("-" * 60)

        for frame in source:
            total_frames += 1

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

            # ─── 3. Track State Buffer Update ────────────────
            state_manager.update(frame_posed)

            # ─── FPS ─────────────────────────────────────────
            fps_frame_count += 1
            elapsed = time.time() - fps_counter_start
            if elapsed >= 1.0:
                current_fps = fps_frame_count / elapsed
                fps_frame_count = 0
                fps_counter_start = time.time()

            # ─── 4. Telemetry Visualization ─────────────────
            annotated = annotate_pose_frame(
                frame,
                frame_posed,
                track_states=state_manager.active_tracks,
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
                    "Dekhbal.ai - Phase 4: State Buffer & Telemetry",
                    annotated_resized,
                )
                if (cv2.waitKey(1) & 0xFF) == ord("q"):
                    logger.info("User stopped ('q')")
                    break

            if output_writer is not None:
                output_writer.write(annotated_resized)

            # ─── Periodic Telemetry Log ──────────────────────
            if processed_frames % 25 == 0:
                active_summary = []
                for tid, st in state_manager.active_tracks.items():
                    ang = f"{st.current_torso_angle:.0f}°" if st.current_torso_angle is not None else "--°"
                    active_summary.append(
                        f"[ID:{tid} Buf:{len(st.history)}/{st.buffer_size} Ang:{ang} AR:{st.current_aspect_ratio:.2f} V:{st.vertical_velocity:+.1f}]"
                    )
                logger.info(
                    f"Frame {processed_frames} | "
                    f"Tracks: {len(active_summary)} -> {' '.join(active_summary)} | "
                    f"FPS: {current_fps:.1f}"
                )

    # ─── Cleanup ─────────────────────────────────────────────
    pose_estimator.close()

    if output_writer is not None:
        output_writer.release()
        logger.info(f"Output saved: {output_path}")

    if args.display:
        cv2.destroyAllWindows()

    # ─── Final Validation of Phase 4 Criteria ────────────────
    total_time = time.time() - start_time
    avg_fps = processed_frames / total_time if total_time > 0 else 0

    logger.info("=" * 60)
    logger.info("  Phase 4 — State Buffer Audit & Validation")
    logger.info("=" * 60)
    logger.info(f"  Total frames:         {total_frames}")
    logger.info(f"  Processed frames:     {processed_frames}")
    logger.info(f"  Total detections:     {total_detections}")
    logger.info(f"  Total unique tracks:  {state_manager.total_tracks_seen}")
    logger.info(f"  Avg FPS:              {avg_fps:.1f}")

    valid_buffer_tracks = 0
    logger.info("\n--- Track Deque Buffer Details ---")
    for tid, state in state_manager._tracks.items():
        buf_len = len(state.history)
        poses_in_buf = sum(1 for snap in state.history if snap.pose is not None)
        angles_in_buf = sum(1 for snap in state.history if snap.torso_angle is not None)

        logger.info(
            f"  Track ID #{tid}:"
            f"\n    • Deque Length: {buf_len}/{state.buffer_size} snapshots"
            f"\n    • Poses in Buffer: {poses_in_buf}/{buf_len}"
            f"\n    • Torso Angles in Buffer: {angles_in_buf}/{buf_len}"
            f"\n    • Latest Torso Angle: {state.current_torso_angle}°"
            f"\n    • Latest Aspect Ratio: {state.current_aspect_ratio}"
            f"\n    • Vertical Velocity: {state.vertical_velocity} px/frame"
            f"\n    • Height Drop Pct: {state.height_drop_pct:.0%}"
            f"\n    • Inactivity Duration: {state.inactivity_duration:.1f}s"
            f"\n    • Is Horizontal: {state.is_horizontal()}"
        )
        if buf_len > 0:
            valid_buffer_tracks += 1

    logger.info("=" * 60)

    # ─── Phase 4 Success Assertion ───────────────────────────
    if valid_buffer_tracks > 0:
        logger.success(
            f"✅ Phase 4 সফল! {valid_buffer_tracks} জন ট্র্যাকের deque বাফারে "
            f"পজিশন, বাউন্ডিং বক্স এবং পোজ হিস্টোরি সফলভাবে সংরক্ষিত ও আপডেট হচ্ছে।"
        )
    else:
        logger.warning(
            "⚠️ কোনো ট্র্যাক বাফার পাওয়া যায়নি! কনফিগারেশন চেক করুন।"
        )


if __name__ == "__main__":
    args = parse_args()
    run_phase4(args)
