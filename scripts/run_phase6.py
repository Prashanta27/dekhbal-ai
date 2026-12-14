#!/usr/bin/env python3
"""Dekhbal.ai — Phase 6 Test Script (Restricted Area Intrusion)

Phase 6 (Plan Part 14):
  Detection → Tracking → Pose → Track State Buffer → ZoneRule (Polygon ROI)
  Test:
    "restricted polygon zone এ মানুষ ঢুকলে alert হয় কি না"

ব্যবহার:
  # MP4 + window
  python scripts/run_phase6.py --source output/sample_test.mp4 --display

  # Output সেভ
  python scripts/run_phase6.py --source output/sample_test.mp4 --save-output

  # Custom Zone Coordinates
  python scripts/run_phase6.py --source output/sample_test.mp4 --save-output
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
from campusshield.events.rules.fall_rule import FallRule
from campusshield.events.rules.zone_rule import Zone, ZoneRule
from campusshield.tracking.state import TrackStateManager
from campusshield.tracking.tracker import PersonTracker


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Dekhbal.ai — Phase 6: Polygon Zone Intrusion Test",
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


def run_phase6(args: argparse.Namespace) -> None:
    """Phase 6 Pipeline: Video → Tracking → Pose → Track State → ZoneRule → Alerts"""

    logger.info("=" * 60)
    logger.info("  Dekhbal.ai — Phase 6: Polygon Zone Intrusion Detection")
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

    # ─── Tracker & Pose ──────────────────────────────────────
    tracker = PersonTracker(
        model_path=args.model,
        confidence=args.confidence,
        device=args.device,
    )
    pose_estimator = PoseEstimator()
    state_manager = TrackStateManager(buffer_size=30, stale_timeout=5.0)

    # ─── FallRule (পূর্বের রুল সচল রাখা) ─────────────────────
    fall_rule = FallRule()

    # ─── ZoneRule: টেস্টের জন্য একটি রেস্ট্রিক্টেড জোন তৈরি ────
    # sample_test.mp4 ফ্রেম সাইজ 810x1080:
    # ডানদিকের ফুটপাত / বাস লেন এলাকায় একটি রেস্ট্রিক্টেড জোন (Restricted Zone A)
    restricted_zone = Zone(
        zone_id="restricted_zone_a",
        name="Bus Lane / Security Zone",
        polygon=[(480, 500), (810, 500), (810, 1080), (480, 1080)],
        zone_type="restricted",
        severity="high",
        color=(0, 0, 240),  # উজ্জ্বল লাল
    )
    zone_rule = ZoneRule(zones=[restricted_zone], debounce_frames=2)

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
                output_name = f"phase6_webcam_{int(time.time())}.mp4"
            else:
                output_name = f"phase6_{Path(args.source).stem}.mp4"
            output_path = output_dir / output_name
            out_w = settings.video.display_width
            out_h = settings.video.display_height
            out_fps = source.fps if source.fps > 0 else 25.0
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            output_writer = cv2.VideoWriter(
                str(output_path), fourcc, out_fps, (out_w, out_h)
            )
            logger.info(f"Output: {output_path}")

        # Statistics
        total_frames = 0
        processed_frames = 0
        total_detections = 0
        zone_intrusion_events = []
        intruded_tracks = set()
        start_time = time.time()
        fps_counter_start = time.time()
        fps_frame_count = 0
        current_fps = 0.0

        logger.info(f"Source: {source_name} | Restricted Zones: {len(zone_rule.get_zones())}")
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

            # ─── 3. Track State Buffer Update ────────────────
            state_manager.update(frame_posed)

            # ─── 4. Rule Evaluation (ZoneRule + FallRule) ────
            active_alert_banner = ""
            current_intruded_zones = set()

            for tid, track_st in state_manager.active_tracks.items():
                # Zone Intrusion Check
                zone_res = zone_rule.evaluate(
                    track_state=track_st,
                    frame_index=processed_frames,
                    timestamp=now,
                )
                if zone_res is not None:
                    zone_intrusion_events.append(zone_res)
                    intruded_tracks.add(tid)
                    current_intruded_zones.add(zone_res.metadata["zone_id"])
                    active_alert_banner = (
                        f"RESTRICTED INTRUSION: Zone '{zone_res.metadata['zone_name']}' "
                        f"(Track #{tid}) | Foot: {zone_res.metadata['foot_point']}"
                    )

                # Fall Check (চলমান)
                fall_rule.evaluate(
                    track_state=track_st,
                    frame_index=processed_frames,
                    timestamp=now,
                )

            # ─── FPS ─────────────────────────────────────────
            fps_frame_count += 1
            elapsed = time.time() - fps_counter_start
            if elapsed >= 1.0:
                current_fps = fps_frame_count / elapsed
                fps_frame_count = 0
                fps_counter_start = time.time()

            # ─── 5. Visualization with Zones ─────────────────
            annotated = annotate_pose_frame(
                frame,
                frame_posed,
                track_states=state_manager.active_tracks,
                fall_states=fall_rule.get_all_fall_states(),
                zones=zone_rule.get_zones(),
                intruded_zone_ids=current_intruded_zones,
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
                    "Dekhbal.ai - Phase 6: Zone Intrusion Detection",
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
                    f"Active Tracks: {state_manager.active_count} | "
                    f"Intrusion Events: {len(zone_intrusion_events)} | "
                    f"Intruded Persons: {len(intruded_tracks)} | "
                    f"FPS: {current_fps:.1f}"
                )

    # ─── Cleanup ─────────────────────────────────────────────
    pose_estimator.close()

    if output_writer is not None:
        output_writer.release()
        logger.info(f"Output saved: {output_path}")

    if args.display:
        cv2.destroyAllWindows()

    # ─── Final Validation of Phase 6 Results ─────────────────
    total_time = time.time() - start_time
    avg_fps = processed_frames / total_time if total_time > 0 else 0

    logger.info("=" * 60)
    logger.info("  Phase 6 — Zone Intrusion Results & Validation")
    logger.info("=" * 60)
    logger.info(f"  Total frames:             {total_frames}")
    logger.info(f"  Processed frames:         {processed_frames}")
    logger.info(f"  Total detections:         {total_detections}")
    logger.info(f"  Total unique tracks:      {state_manager.total_tracks_seen}")
    logger.info(f"  Total Intrusion Alerts:   {len(zone_intrusion_events)}")
    logger.info(f"  Unique Intruded Persons:  {len(intruded_tracks)} (Track IDs: {intruded_tracks})")
    logger.info(f"  Avg FPS:                  {avg_fps:.1f}")
    logger.info("=" * 60)

    if len(zone_intrusion_events) > 0:
        logger.success(
            f"✅ Phase 6 সফল! রেস্ট্রিক্টেড জোনে অনুপ্রবেশ শনাক্ত হয়েছে "
            f"({len(intruded_tracks)} জন ব্যক্তি, {len(zone_intrusion_events)} বার অ্যালার্ট)।"
        )
    else:
        logger.info("কোনো অনুপ্রবেশকারী জোনে প্রবেশ করেনি।")


if __name__ == "__main__":
    args = parse_args()
    run_phase6(args)
