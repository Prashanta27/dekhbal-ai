#!/usr/bin/env python3
"""Dekhbal.ai — Phase 7 Test Script (Event Engine & Aggregator Pipeline)

Phase 7 (Plan Part 14):
  Detection → Tracking → Pose → Track State Buffer → EventEngine (Rules) → EventAggregator → Incidents
  Test:
    "একই ইভেন্ট পরপর ফ্রেমে আসলে duplicate alert হচ্ছে কি না — debounce ও cooldown কাজ করছে কি না"

ব্যবহার:
  # MP4 + window
  python scripts/run_phase7.py --source output/sample_test.mp4 --display

  # Output সেভ
  python scripts/run_phase7.py --source output/sample_test.mp4 --save-output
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
from campusshield.events.engine import EventEngine
from campusshield.events.incident import Incident
from campusshield.events.rules.fall_rule import FallRule
from campusshield.events.rules.zone_rule import Zone, ZoneRule
from campusshield.tracking.state import TrackStateManager
from campusshield.tracking.tracker import PersonTracker


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Dekhbal.ai — Phase 7: Event Engine & Aggregator Test",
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
        "--cooldown",
        type=float,
        default=3.0,
        help="Aggregator cooldown seconds before resolving incident",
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


def run_phase7(args: argparse.Namespace) -> None:
    """Phase 7 Pipeline: CV Pipeline → Event Engine → Aggregator → Incident Lifecycle"""

    logger.info("=" * 60)
    logger.info("  Dekhbal.ai — Phase 7: Event Engine & Aggregator")
    logger.info("=" * 60)

    frame_skip = (
        args.frame_skip if args.frame_skip is not None else settings.video.frame_skip
    )

    # ─── 1. Video Source ─────────────────────────────────────
    if args.source.lower() == "webcam":
        source = create_video_source(args.webcam_index)
        source_name = f"Webcam {args.webcam_index}"
    else:
        source = create_video_source(args.source)
        source_name = Path(args.source).name

    # ─── 2. CV Pipeline: Tracker, Pose, Track State ──────────
    tracker = PersonTracker(
        model_path=args.model,
        confidence=args.confidence,
        device=args.device,
    )
    pose_estimator = PoseEstimator()
    state_manager = TrackStateManager(buffer_size=30, stale_timeout=5.0)

    # ─── 3. Event Engine: FallRule & ZoneRule রেজিস্টার ───────
    fall_rule = FallRule()

    # Restricted Zone A: Bus Lane / Loading Area
    restricted_zone = Zone(
        zone_id="restricted_zone_a",
        name="Bus Lane / Restricted Bay",
        polygon=[(480, 500), (810, 500), (810, 1080), (480, 1080)],
        zone_type="restricted",
        severity="high",
        color=(0, 0, 240),
    )
    zone_rule = ZoneRule(zones=[restricted_zone], debounce_frames=2)

    event_engine = EventEngine(
        rules=[fall_rule, zone_rule],
        cooldown_seconds=args.cooldown,
    )

    # ─── 4. Output Writer ────────────────────────────────────
    output_writer: cv2.VideoWriter | None = None
    output_path: Path | None = None

    with source:
        tracker.load()
        pose_estimator.load()

        if args.save_output:
            output_dir = project_root / "output"
            output_dir.mkdir(exist_ok=True)
            if args.source.lower() == "webcam":
                output_name = f"phase7_webcam_{int(time.time())}.mp4"
            else:
                output_name = f"phase7_{Path(args.source).stem}.mp4"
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
        total_raw_alerts = 0
        new_incidents_created: list[Incident] = []
        start_time = time.time()
        fps_counter_start = time.time()
        fps_frame_count = 0
        current_fps = 0.0

        logger.info(
            f"Source: {source_name} | Aggregator Cooldown: {args.cooldown}s | "
            f"Active Rules: {list(event_engine._rules.keys())}"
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

            # ─── Step 1: Tracking ────────────────────────────
            frame_tracking = tracker.track(frame)

            # ─── Step 2: Pose ────────────────────────────────
            frame_posed = pose_estimator.estimate(frame, frame_tracking)

            # ─── Step 3: Track State Buffer ──────────────────
            state_manager.update(frame_posed)

            # ─── Step 4: Event Engine & Aggregator ───────────
            raw_results, created_incidents = event_engine.process_frame(
                track_states=state_manager.active_tracks,
                frame_index=processed_frames,
                timestamp=now,
            )
            total_raw_alerts += len(raw_results)
            new_incidents_created.extend(created_incidents)

            # ─── Active Alerts & Banners ─────────────────────
            active_alert_banner = ""
            current_intruded_zones = set()

            for inc in event_engine.active_incidents:
                if inc.event_type == "restricted_entry":
                    zid = inc.metadata.get("zone_id")
                    if zid:
                        current_intruded_zones.add(zid)
                    active_alert_banner = (
                        f"ACTIVE INCIDENT #{inc.incident_id}: {inc.event_type.upper()} "
                        f"(Track #{inc.track_id}) | Duration: {inc.duration_seconds}s | Frames: {inc.alert_count}"
                    )
                elif inc.event_type == "fall_detected":
                    active_alert_banner = (
                        f"CRITICAL INCIDENT #{inc.incident_id}: FALL DETECTED "
                        f"(Track #{inc.track_id}) | Conf: {inc.confidence:.0%}"
                    )

            # ─── FPS ─────────────────────────────────────────
            fps_frame_count += 1
            elapsed = time.time() - fps_counter_start
            if elapsed >= 1.0:
                current_fps = fps_frame_count / elapsed
                fps_frame_count = 0
                fps_counter_start = time.time()

            # ─── Step 5: Frame Annotation ────────────────────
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
                    "Dekhbal.ai - Phase 7: Event Engine & Aggregator",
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
                    f"Raw Alerts: {total_raw_alerts} -> Incidents: {event_engine.aggregator.total_count} "
                    f"(Active: {len(event_engine.active_incidents)}) | "
                    f"FPS: {current_fps:.1f}"
                )

    # ─── Cleanup ─────────────────────────────────────────────
    pose_estimator.close()

    if output_writer is not None:
        output_writer.release()
        logger.info(f"Output saved: {output_path}")

    if args.display:
        cv2.destroyAllWindows()

    # ─── Final Validation of Phase 7 Results ─────────────────
    total_time = time.time() - start_time
    avg_fps = processed_frames / total_time if total_time > 0 else 0

    logger.info("=" * 60)
    logger.info("  Phase 7 — Event Engine & Aggregator Audit")
    logger.info("=" * 60)
    logger.info(f"  Total frames:             {total_frames}")
    logger.info(f"  Processed frames:         {processed_frames}")
    logger.info(f"  Raw Rule Alerts (Frames): {total_raw_alerts}")
    logger.info(f"  Total Unique Incidents:   {event_engine.aggregator.total_count}")
    logger.info(f"  Active Incidents:         {len(event_engine.active_incidents)}")
    logger.info(f"  Avg FPS:                  {avg_fps:.1f}")

    logger.info("\n--- Incidents Created ---")
    for inc in event_engine.all_incidents:
        logger.info(
            f"  • Incident #{inc.incident_id}:"
            f"\n      Type:     {inc.event_type}"
            f"\n      Rule:     {inc.rule_name}"
            f"\n      Severity: {inc.severity}"
            f"\n      Status:   {inc.status.value}"
            f"\n      Track ID: {inc.track_id}"
            f"\n      Frames:   {inc.alert_count} consecutive frames aggregated"
            f"\n      Duration: {inc.duration_seconds}s"
            f"\n      Metadata: {inc.metadata}"
        )

    logger.info("=" * 60)

    # ─── Deduplication Test Assertion ────────────────────────
    # যদি ২৫টি ফ্রেমে ২৪টি কাঁচা অ্যালার্ট আসে, এগ্রিগেটর সেগুলো একত্রিত করে
    # মাত্র ১টি Incident বানাতে পারছে কি না
    if total_raw_alerts > 0 and event_engine.aggregator.total_count < total_raw_alerts:
        ratio = total_raw_alerts / max(1, event_engine.aggregator.total_count)
        logger.success(
            f"✅ Phase 7 সফল! {total_raw_alerts}টি কাঁচা অ্যালার্টকে এগ্রিগেট করে "
            f"মাত্র {event_engine.aggregator.total_count}টি Incident এ রূপান্তর করা হয়েছে "
            f"(Deduplication Ratio: {ratio:.1f}x reduction — নোটিফিকেশন স্প্যামিং বন্ধ)।"
        )
    elif total_raw_alerts == 0:
        logger.info("কোনো কাঁচা অ্যালার্ট ট্রিগার হয়নি।")


if __name__ == "__main__":
    args = parse_args()
    run_phase7(args)
