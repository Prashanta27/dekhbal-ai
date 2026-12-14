#!/usr/bin/env python3
"""Dekhbal.ai — Phase 1 Test Script

Phase 1 (Plan Part 14):
  Video → YOLO → Person Detection
  টেস্ট: একটা MP4-এ box আঁকা দেখা যাচ্ছে কি না

ব্যবহার:
  # MP4 ফাইল দিয়ে (output ফাইলে সেভ হবে):
  python scripts/run_phase1.py --source path/to/video.mp4

  # Webcam দিয়ে (live window দেখাবে):
  python scripts/run_phase1.py --source webcam

  # Webcam নির্দিষ্ট index:
  python scripts/run_phase1.py --source webcam --webcam-index 1

  # Output ফাইলে সেভ করো:
  python scripts/run_phase1.py --source path/to/video.mp4 --save-output

  # Window-এ দেখাও (display):
  python scripts/run_phase1.py --source path/to/video.mp4 --display

  # দুটোই:
  python scripts/run_phase1.py --source path/to/video.mp4 --display --save-output

  # Custom model/confidence:
  python scripts/run_phase1.py --source video.mp4 --model yolov8s.pt --confidence 0.5
"""

import argparse
import sys
import time
from pathlib import Path

import cv2
from loguru import logger

# Windows console-এ বাংলা log যাতে crash না করে
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

# Project root-কে path-এ যোগ করো যাতে campusshield import কাজ করে
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

from campusshield.config.settings import settings
from campusshield.cv.detector import PersonDetector
from campusshield.cv.video_source import create_video_source
from campusshield.cv.visualizer import annotate_frame


def parse_args() -> argparse.Namespace:
    """Command-line arguments parse করো।"""
    parser = argparse.ArgumentParser(
        description="Dekhbal.ai — Phase 1: Person Detection Test",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
উদাহরণ:
  python scripts/run_phase1.py --source test_video.mp4 --display
  python scripts/run_phase1.py --source webcam --display
  python scripts/run_phase1.py --source test_video.mp4 --save-output
        """,
    )
    parser.add_argument(
        "--source",
        type=str,
        required=True,
        help="Video source: MP4 ফাইল path, 'webcam', অথবা RTSP URL",
    )
    parser.add_argument(
        "--webcam-index",
        type=int,
        default=0,
        help="Webcam index (default: 0)",
    )
    parser.add_argument(
        "--model",
        type=str,
        default=None,
        help=f"YOLO model path (default: {settings.detection.model})",
    )
    parser.add_argument(
        "--confidence",
        type=float,
        default=None,
        help=f"Detection confidence threshold (default: {settings.detection.confidence})",
    )
    parser.add_argument(
        "--device",
        type=str,
        default=None,
        help="Inference device: 'cpu', 'cuda', 'cuda:0' (default: auto)",
    )
    parser.add_argument(
        "--frame-skip",
        type=int,
        default=None,
        help=f"প্রতি N ফ্রেম skip (default: {settings.video.frame_skip})",
    )
    parser.add_argument(
        "--display",
        action="store_true",
        help="Annotated video window-এ দেখাও",
    )
    parser.add_argument(
        "--save-output",
        action="store_true",
        help="Annotated video ফাইলে সেভ করো (output/ ফোল্ডারে)",
    )
    parser.add_argument(
        "--max-frames",
        type=int,
        default=None,
        help="Maximum frames process করবে (testing-এর জন্য)",
    )

    return parser.parse_args()


def letterbox(frame, target_w: int, target_h: int):
    """Aspect ratio বজায় রেখে resize + কালো padding।

    সরাসরি cv2.resize করলে ছবি stretch হয় — মানুষ চওড়া/লম্বা দেখায়।
    Fall detection (Plan Part 4) bbox aspect ratio-র উপর নির্ভর করে,
    তাই display-তেও distortion রাখা যাবে না।
    """
    h, w = frame.shape[:2]
    scale = min(target_w / w, target_h / h)
    new_w, new_h = int(w * scale), int(h * scale)
    resized = cv2.resize(frame, (new_w, new_h))
    canvas = cv2.copyMakeBorder(
        resized,
        (target_h - new_h) // 2, target_h - new_h - (target_h - new_h) // 2,
        (target_w - new_w) // 2, target_w - new_w - (target_w - new_w) // 2,
        cv2.BORDER_CONSTANT, value=(0, 0, 0),
    )
    return canvas


def run_phase1(args: argparse.Namespace) -> None:
    """Phase 1 pipeline চালাও: Video → Detection → Annotated Output"""

    # ─── Setup ───────────────────────────────────────────────────
    logger.info("=" * 60)
    logger.info("  Dekhbal.ai — Phase 1: Person Detection")
    logger.info("=" * 60)

    frame_skip = args.frame_skip if args.frame_skip is not None else settings.video.frame_skip

    # ─── Video Source তৈরি ────────────────────────────────────────
    if args.source.lower() == "webcam":
        source = create_video_source(args.webcam_index)
        source_name = f"Webcam {args.webcam_index}"
    else:
        source = create_video_source(args.source)
        source_name = Path(args.source).name

    # ─── Detector তৈরি ───────────────────────────────────────────
    detector = PersonDetector(
        model_path=args.model,
        confidence=args.confidence,
        device=args.device,
    )

    # ─── Output writer তৈরি (যদি save করতে হয়) ──────────────────
    output_writer: cv2.VideoWriter | None = None
    output_path: Path | None = None

    # ─── Pipeline চালাও ─────────────────────────────────────────
    with source:
        # Model load
        detector.load()

        # Output writer setup (source খোলার পরে, কারণ fps/size দরকার)
        if args.save_output:
            output_dir = project_root / "output"
            output_dir.mkdir(exist_ok=True)

            # Output filename
            if args.source.lower() == "webcam":
                output_name = f"phase1_webcam_{int(time.time())}.mp4"
            else:
                stem = Path(args.source).stem
                output_name = f"phase1_{stem}.mp4"

            output_path = output_dir / output_name

            # Display size ব্যবহার করো output-এর জন্য
            out_w = settings.video.display_width
            out_h = settings.video.display_height
            out_fps = source.fps if source.fps > 0 else 25.0

            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            output_writer = cv2.VideoWriter(
                str(output_path), fourcc, out_fps, (out_w, out_h)
            )
            logger.info(f"Output সেভ হবে: {output_path}")

        # Stats
        total_frames = 0
        processed_frames = 0
        total_detections = 0
        start_time = time.time()
        fps_counter_start = time.time()
        fps_frame_count = 0
        current_fps = 0.0

        logger.info(f"Source: {source_name} | Frame skip: {frame_skip}")
        logger.info("Pipeline শুরু হচ্ছে... (বন্ধ করতে 'q' চাপো)")
        logger.info("-" * 60)

        for frame in source:
            total_frames += 1

            # ─── Frame Skipping (Plan Part 3) ────────────────────
            # প্রতি frame_skip ফ্রেমে ১টা process করো
            if frame_skip > 0 and (total_frames % (frame_skip + 1)) != 0:
                continue

            processed_frames += 1

            # ─── Max frames check ────────────────────────────────
            if args.max_frames and processed_frames > args.max_frames:
                logger.info(f"Max frames ({args.max_frames}) পৌঁছে গেছে, থামছি")
                break

            # ─── Detection ───────────────────────────────────────
            frame_detections = detector.detect(frame)
            total_detections += frame_detections.count

            # ─── FPS calculation (1 সেকেন্ড window) ─────────────
            fps_frame_count += 1
            elapsed = time.time() - fps_counter_start
            if elapsed >= 1.0:
                current_fps = fps_frame_count / elapsed
                fps_frame_count = 0
                fps_counter_start = time.time()

            # ─── Annotate ────────────────────────────────────────
            annotated = annotate_frame(
                frame, frame_detections,
                fps=current_fps,
                source_name=source_name,
            )

            # ─── Resize for display/output ───────────────────────
            annotated_resized = letterbox(
                annotated,
                settings.video.display_width,
                settings.video.display_height,
            )

            # ─── Display ─────────────────────────────────────────
            if args.display:
                cv2.imshow("Dekhbal.ai - Phase 1", annotated_resized)
                key = cv2.waitKey(1) & 0xFF
                if key == ord("q"):
                    logger.info("ব্যবহারকারী 'q' চেপে বন্ধ করেছে")
                    break

            # ─── Save output ─────────────────────────────────────
            if output_writer is not None:
                output_writer.write(annotated_resized)

            # ─── Periodic log ────────────────────────────────────
            if processed_frames % 100 == 0:
                logger.info(
                    f"Processed: {processed_frames} frames | "
                    f"Persons detected (total): {total_detections} | "
                    f"FPS: {current_fps:.1f}"
                )

    # ─── Cleanup ─────────────────────────────────────────────────
    if output_writer is not None:
        output_writer.release()
        logger.info(f"Output সেভ হয়েছে: {output_path}")

    if args.display:
        cv2.destroyAllWindows()

    # ─── Final Stats ─────────────────────────────────────────────
    total_time = time.time() - start_time
    avg_fps = processed_frames / total_time if total_time > 0 else 0

    logger.info("=" * 60)
    logger.info("  Phase 1 — ফলাফল")
    logger.info("=" * 60)
    logger.info(f"  মোট ফ্রেম:        {total_frames}")
    logger.info(f"  প্রসেস করা ফ্রেম:  {processed_frames}")
    logger.info(f"  Frame skip:        {frame_skip}")
    logger.info(f"  মোট detection:     {total_detections}")
    logger.info(f"  গড় FPS:           {avg_fps:.1f}")
    logger.info(f"  মোট সময়:          {total_time:.1f} সেকেন্ড")
    if output_path:
        logger.info(f"  Output ফাইল:       {output_path}")
    logger.info("=" * 60)

    # ─── Success check ───────────────────────────────────────────
    if total_detections > 0:
        logger.success(
            f"✅ Phase 1 সফল! {processed_frames} ফ্রেমে "
            f"{total_detections} জন person detect হয়েছে।"
        )
    else:
        logger.warning(
            "⚠️  কোনো person detect হয়নি! "
            "ভিডিওতে মানুষ আছে কি না এবং confidence threshold "
            f"({detector.confidence}) ঠিক আছে কি না দেখো।"
        )


if __name__ == "__main__":
    args = parse_args()
    run_phase1(args)
