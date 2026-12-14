"""Dekhbal.ai — Frame Visualizer

Detection ও Tracking results ফ্রেমে আঁকার জন্য।
Phase 1: bounding box + confidence
Phase 2: track ID + per-track রঙ + trajectory trail
"""

from __future__ import annotations

import cv2
import numpy as np

from campusshield.cv.detector import Detection, FrameDetections

# Colors (BGR format for OpenCV)
COLOR_BOX = (0, 255, 0)          # সবুজ — person bounding box (Phase 1)
COLOR_LABEL_BG = (0, 255, 0)     # Label background
COLOR_LABEL_TEXT = (0, 0, 0)     # Label text (কালো)
COLOR_CENTER = (0, 0, 255)       # লাল — center point
COLOR_INFO_TEXT = (255, 255, 255) # Info bar text (সাদা)
COLOR_HEADER = (50, 50, 50)      # Header background

# Per-track color palette (Phase 2) — ১০টা আলাদা রঙ
# track_id % len(TRACK_COLORS) দিয়ে রঙ নির্বাচন
TRACK_COLORS = [
    (230, 100, 50),    # নীলচে
    (50, 220, 100),    # সবুজ
    (80, 80, 255),     # লাল
    (255, 180, 50),    # হালকা নীল
    (50, 255, 255),    # হলুদ
    (255, 50, 230),    # ম্যাজেন্টা
    (100, 255, 100),   # উজ্জ্বল সবুজ
    (50, 150, 255),    # কমলা
    (255, 255, 50),    # সায়ান
    (180, 50, 255),    # বেগুনি
]


def _color_for_track(track_id: int | None) -> tuple[int, int, int]:
    """track_id অনুযায়ী রঙ দাও। None হলে default সবুজ।"""
    if track_id is None:
        return COLOR_BOX
    return TRACK_COLORS[track_id % len(TRACK_COLORS)]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Phase 1 functions (অপরিবর্তিত)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def draw_detections(
    frame: np.ndarray,
    frame_detections: FrameDetections,
    draw_center: bool = True,
    draw_label: bool = True,
    box_thickness: int = 2,
) -> np.ndarray:
    """ফ্রেমে সব detection-এর bounding box আঁকো। (Phase 1)"""
    annotated = frame.copy()

    for det in frame_detections.detections:
        x1, y1, x2, y2 = det.bbox

        # Bounding box
        cv2.rectangle(annotated, (x1, y1), (x2, y2), COLOR_BOX, box_thickness)

        # Label with confidence
        if draw_label:
            label = f"Person {det.confidence:.0%}"
            font = cv2.FONT_HERSHEY_SIMPLEX
            font_scale = 0.5
            thickness = 1
            (text_w, text_h), baseline = cv2.getTextSize(
                label, font, font_scale, thickness
            )
            cv2.rectangle(
                annotated,
                (x1, y1 - text_h - baseline - 4),
                (x1 + text_w + 4, y1),
                COLOR_LABEL_BG, -1,
            )
            cv2.putText(
                annotated, label, (x1 + 2, y1 - baseline - 2),
                font, font_scale, COLOR_LABEL_TEXT, thickness,
            )

        if draw_center:
            cx, cy = det.center
            cv2.circle(annotated, (cx, cy), 4, COLOR_CENTER, -1)

    return annotated


def draw_info_bar(
    frame: np.ndarray,
    frame_detections: FrameDetections,
    fps: float = 0.0,
    source_name: str = "",
    extra_info: str = "",
) -> np.ndarray:
    """ফ্রেমের উপরে info bar আঁকো।"""
    annotated = frame.copy()
    h, w = annotated.shape[:2]

    bar_height = 36
    cv2.rectangle(annotated, (0, 0), (w, bar_height), COLOR_HEADER, -1)

    info_parts = [
        "Dekhbal.ai",
        f"Persons: {frame_detections.count}",
        f"Inference: {frame_detections.inference_time_ms:.0f}ms",
    ]
    if fps > 0:
        info_parts.append(f"FPS: {fps:.1f}")
    if extra_info:
        info_parts.append(extra_info)
    if source_name:
        info_parts.append(source_name)

    info_text = "  |  ".join(info_parts)
    cv2.putText(
        annotated, info_text, (10, 24),
        cv2.FONT_HERSHEY_SIMPLEX, 0.55, COLOR_INFO_TEXT, 1,
    )
    return annotated


def annotate_frame(
    frame: np.ndarray,
    frame_detections: FrameDetections,
    fps: float = 0.0,
    source_name: str = "",
) -> np.ndarray:
    """Phase 1 annotation — boxes + info bar।"""
    annotated = draw_detections(frame, frame_detections)
    annotated = draw_info_bar(annotated, frame_detections, fps, source_name)
    return annotated


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Phase 2 functions — tracking visualization
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def draw_tracked_detections(
    frame: np.ndarray,
    frame_detections: FrameDetections,
    track_states: dict | None = None,
    fall_states: dict | None = None,
    box_thickness: int = 2,
) -> np.ndarray:
    """ফ্রেমে tracked bounding box আঁকো — per-track রঙ, ID label ও telemetry।

    Phase 5: ফল ডিটেকশন অ্যালার্ট থাকলে লাল/কমলা হাইলাইট ও ব্যাজ দেখানো হয়।
    """
    annotated = frame.copy()

    for det in frame_detections.detections:
        x1, y1, x2, y2 = det.bbox
        tid = det.track_id
        color = _color_for_track(tid)
        cur_thickness = box_thickness

        # Phase 5: Fall State অনুযায়ী রঙ ও স্টাইল পরিবর্তন
        fall_st = str(fall_states.get(tid, "NORMAL")) if (fall_states and tid is not None) else "NORMAL"
        is_fall = fall_st in ("CONFIRMED_FALL", "FallState.CONFIRMED_FALL", "MEDICAL_EMERGENCY", "FallState.MEDICAL_EMERGENCY")
        is_candidate = fall_st in ("FALL_CANDIDATE", "FallState.FALL_CANDIDATE")

        if is_fall:
            color = (0, 0, 255)         # লাল (CRITICAL FALL)
            cur_thickness = 4
        elif is_candidate:
            color = (0, 140, 255)       # গাঢ় কমলা/হলুদ (CANDIDATE)
            cur_thickness = 3

        # Bounding box আঁকা
        cv2.rectangle(annotated, (x1, y1), (x2, y2), color, cur_thickness)

        # Label টেক্সট তৈরি
        if tid is not None:
            state = track_states.get(tid) if track_states else None
            if is_fall:
                label = f"FALL DETECTED | ID:{tid}"
            elif is_candidate:
                label = f"FALL CANDIDATE | ID:{tid}"
            elif state is not None:
                ang = state.current_torso_angle
                ar = state.current_aspect_ratio
                ang_str = f"{ang:.0f}°" if ang is not None else "--°"
                label = f"ID:{tid} {det.confidence:.0%} | {ang_str} | AR:{ar:.2f}"
            else:
                label = f"ID:{tid}  {det.confidence:.0%}"
        else:
            label = f"Person {det.confidence:.0%}"

        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 0.45
        thickness = 1
        (text_w, text_h), baseline = cv2.getTextSize(
            label, font, font_scale, thickness
        )
        # Label background
        cv2.rectangle(
            annotated,
            (x1, y1 - text_h - baseline - 6),
            (x1 + text_w + 6, y1),
            color, -1,
        )
        text_color = (255, 255, 255) if (is_fall or is_candidate) else (0, 0, 0)
        cv2.putText(
            annotated, label, (x1 + 3, y1 - baseline - 3),
            font, font_scale, text_color, thickness,
        )

        # Center point
        cx, cy = det.center
        cv2.circle(annotated, (cx, cy), 4, color, -1)

    return annotated


def draw_trajectories(
    frame: np.ndarray,
    track_states: dict,
    max_trail_len: int = 30,
    trail_thickness: int = 2,
) -> np.ndarray:
    """প্রতি track-এর recent trajectory trail আঁকো।

    Args:
        frame: BGR image
        track_states: {track_id: TrackState} dict
                     (TrackStateManager.active_tracks থেকে)
        max_trail_len: trail-এ সর্বোচ্চ কতগুলো point আঁকবে
        trail_thickness: trail line-এর পুরুত্ব
    """
    annotated = frame.copy()

    for tid, state in track_states.items():
        trail = state.centroid_trail
        if len(trail) < 2:
            continue

        color = _color_for_track(tid)
        # সবচেয়ে সাম্প্রতিক max_trail_len points
        recent = trail[-max_trail_len:]

        for i in range(1, len(recent)):
            # Trail ধীরে ধীরে fade হবে (পুরনো = পাতলা)
            alpha = i / len(recent)
            thick = max(1, int(trail_thickness * alpha))
            pt1 = recent[i - 1]
            pt2 = recent[i]
            cv2.line(annotated, pt1, pt2, color, thick)

    return annotated


def annotate_tracked_frame(
    frame: np.ndarray,
    frame_detections: FrameDetections,
    track_states: dict | None = None,
    fps: float = 0.0,
    source_name: str = "",
    total_unique: int = 0,
) -> np.ndarray:
    """Phase 2 full annotation — tracked boxes + trails + info bar।

    এটাই Phase 2 script-এর main visualization function।
    """
    # Trajectory trail (box-এর পেছনে আঁকো যাতে box-এর নিচে না যায়)
    if track_states:
        frame = draw_trajectories(frame, track_states)

    # Tracked bounding boxes with telemetry
    annotated = draw_tracked_detections(frame, frame_detections, track_states=track_states)

    # Info bar (tracking stats সহ)
    tracked_count = sum(
        1 for d in frame_detections.detections if d.track_id is not None
    )
    extra = f"Tracked: {tracked_count}"
    if total_unique > 0:
        extra += f"  Total seen: {total_unique}"

    annotated = draw_info_bar(
        annotated, frame_detections,
        fps=fps, source_name=source_name, extra_info=extra,
    )
    return annotated


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Phase 3 functions — Pose Skeleton Visualization
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# MediaPipe Pose 33 landmarks connections
POSE_CONNECTIONS = [
    # Torso
    (11, 12),  # left shoulder - right shoulder
    (11, 23),  # left shoulder - left hip
    (12, 24),  # right shoulder - right hip
    (23, 24),  # left hip - right hip

    # Left arm
    (11, 13),  # left shoulder - left elbow
    (13, 15),  # left elbow - left wrist

    # Right arm
    (12, 14),  # right shoulder - right elbow
    (14, 16),  # right elbow - right wrist

    # Left leg
    (23, 25),  # left hip - left knee
    (25, 27),  # left knee - left ankle
    (27, 29),  # left ankle - left heel
    (29, 31),  # left heel - left toe
    (27, 31),  # left ankle - left toe

    # Right leg
    (24, 26),  # right hip - right knee
    (26, 28),  # right knee - right ankle
    (28, 30),  # right ankle - right heel
    (30, 32),  # right heel - right toe
    (28, 32),  # right ankle - right toe

    # Head
    (0, 1), (1, 2), (2, 3), (3, 7),
    (0, 4), (4, 5), (5, 6), (6, 8),
    (9, 10),
]


def draw_pose_skeleton(
    frame: np.ndarray,
    pose,
    color: tuple[int, int, int] | None = None,
    min_vis: float = 0.5,
    line_thickness: int = 2,
    circle_radius: int = 3,
) -> np.ndarray:
    """একজন ব্যক্তির 33-point pose skeleton ফ্রেমে আঁকো।

    Args:
        frame: BGR image
        pose: PersonPose instance
        color: Skeleton line color (None হলে bright cyan/yellow)
        min_vis: Minimum confidence to draw landmark
    """
    if pose is None or not pose.keypoints:
        return frame

    annotated = frame.copy()
    limb_color = color or (0, 255, 255)  # Cyan/Yellow default
    kp_map = {kp.index: kp for kp in pose.keypoints}

    # 1. Draw connection lines
    for idx1, idx2 in POSE_CONNECTIONS:
        kp1 = kp_map.get(idx1)
        kp2 = kp_map.get(idx2)
        if (
            kp1 is not None
            and kp2 is not None
            and kp1.confidence >= min_vis
            and kp2.confidence >= min_vis
        ):
            cv2.line(
                annotated,
                (kp1.x, kp1.y),
                (kp2.x, kp2.y),
                limb_color,
                line_thickness,
                cv2.LINE_AA,
            )

    # 2. Draw keypoint circles
    for kp in pose.keypoints:
        if kp.confidence >= min_vis:
            # Highlight important joints (shoulders, hips) slightly larger
            r = circle_radius + 1 if kp.index in (11, 12, 23, 24) else circle_radius
            cv2.circle(annotated, (kp.x, kp.y), r, (0, 0, 255), -1, cv2.LINE_AA)  # Red outer
            cv2.circle(annotated, (kp.x, kp.y), max(1, r - 1), (255, 255, 255), -1, cv2.LINE_AA)  # White inner

    return annotated


def draw_poses(
    frame: np.ndarray,
    frame_detections: FrameDetections,
    min_vis: float = 0.5,
) -> np.ndarray:
    """ফ্রেমে সব detected person-এর pose skeleton আঁকো।"""
    annotated = frame.copy()
    for det in frame_detections.detections:
        if det.pose is not None:
            color = _color_for_track(det.track_id)
            annotated = draw_pose_skeleton(
                annotated,
                det.pose,
                color=color,
                min_vis=min_vis,
            )
    return annotated


def draw_zones(
    frame: np.ndarray,
    zones: list,
    intruded_zone_ids: set[str] | None = None,
    alpha: float = 0.25,
) -> np.ndarray:
    """ফ্রেমে বহুভুজ জোন (Restricted Area Polygon) আঁকো।

    Args:
        frame: BGR ইমেজ
        zones: Zone অবজেক্টের তালিকা
        intruded_zone_ids: যে জোনগুলোতে বর্তমানে অনুপ্রবেশ ঘটছে
        alpha: ফিল কালারের স্বচ্ছতা (০.২৫ = ২৫% অস্বচ্ছ)
    """
    if not zones:
        return frame

    annotated = frame.copy()
    overlay = frame.copy()
    intruded = intruded_zone_ids or set()

    for zone in zones:
        if not zone.is_active or len(zone.polygon) < 3:
            continue

        pts = np.array(zone.polygon, dtype=np.int32)
        is_intruded = zone.zone_id in intruded
        fill_color = (0, 0, 255) if is_intruded else zone.color
        cv2.fillPoly(overlay, [pts], fill_color)

    # Alpha blend the overlays
    cv2.addWeighted(overlay, alpha, annotated, 1 - alpha, 0, annotated)

    # জোন বর্ডার ও লেবেল আঁকা
    for zone in zones:
        if not zone.is_active or len(zone.polygon) < 3:
            continue

        pts = np.array(zone.polygon, dtype=np.int32)
        is_intruded = zone.zone_id in intruded
        border_color = (0, 0, 255) if is_intruded else zone.color
        border_thick = 3 if is_intruded else 2

        cv2.polylines(annotated, [pts], isClosed=True, color=border_color, thickness=border_thick)

        # লেবেল অবস্থান
        min_x = min(p[0] for p in zone.polygon)
        min_y = min(p[1] for p in zone.polygon)

        is_crowd_zone = getattr(zone, "zone_type", "") == "crowd_monitor"
        prefix = "CROWD ZONE" if is_crowd_zone else "ZONE"
        alert_prefix = "OVERLOAD" if is_crowd_zone else "INTRUSION"
        label = f"{alert_prefix}: {zone.name}" if is_intruded else f"{prefix}: {zone.name}"
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 0.45
        (tw, th), bl = cv2.getTextSize(label, font, font_scale, 1)

        box_y1 = max(0, min_y - th - bl - 6)
        box_y2 = max(th + bl + 6, min_y)
        cv2.rectangle(
            annotated,
            (min_x, box_y1),
            (min_x + tw + 6, box_y2),
            border_color,
            -1,
        )
        cv2.putText(
            annotated,
            label,
            (min_x + 3, box_y2 - bl - 2),
            font,
            font_scale,
            (255, 255, 255),
            1,
            cv2.LINE_AA,
        )

    return annotated


def draw_crowd_overlay(
    frame: np.ndarray,
    crowd_snapshot: dict | None = None,
) -> np.ndarray:
    """ফ্রেমের ডান-উপরে ছোট অকুপেন্সি HUD পিল এবং ঘন জটলার হাইলাইট আঁকো (Phase 16)।"""
    if not crowd_snapshot:
        return frame

    annotated = frame.copy()
    h, w = annotated.shape[:2]

    count = crowd_snapshot.get("current_count", 0)
    cap = crowd_snapshot.get("max_capacity", 8)
    level = crowd_snapshot.get("density_level", "LOW")
    is_overloaded = crowd_snapshot.get("is_overloaded", False)
    clusters = crowd_snapshot.get("cluster_centers") or []

    # ঘন জটলা (শুধু যখন ধারণক্ষমতা অতিক্রান্ত বা ৩+ মানুষ একদম গা ঘেঁষে থাকে)
    if is_overloaded and clusters:
        for cx, cy in clusters:
            cv2.circle(annotated, (int(cx), int(cy)), 55, (0, 80, 255), 2, cv2.LINE_AA)
            cv2.putText(
                annotated,
                "DENSE CLUSTER",
                (max(10, int(cx) - 48), max(55, int(cy) - 62)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.42,
                (0, 120, 255),
                1,
                cv2.LINE_AA,
            )

    # ডান-উপরে কম্প্যাক্ট HUD পিল (info bar-এর নিচে)
    if level == "CRITICAL" or is_overloaded:
        bg_color = (0, 0, 190)
        border_color = (80, 80, 255)
    elif level == "HIGH":
        bg_color = (0, 110, 200)
        border_color = (0, 180, 255)
    else:
        bg_color = (42, 32, 24)
        border_color = (160, 130, 60)

    hud_text = f"OCCUPANCY: {count}/{cap} [{level}]"
    font = cv2.FONT_HERSHEY_SIMPLEX
    (tw, th), bl = cv2.getTextSize(hud_text, font, 0.48, 1)
    pad_x, pad_y = 10, 6
    x2 = w - 10
    x1 = max(10, x2 - tw - pad_x * 2)
    y1 = 44
    y2 = y1 + th + pad_y * 2

    cv2.rectangle(annotated, (x1, y1), (x2, y2), bg_color, -1)
    cv2.rectangle(annotated, (x1, y1), (x2, y2), border_color, 1)
    cv2.putText(
        annotated,
        hud_text,
        (x1 + pad_x, y2 - pad_y - 1),
        font,
        0.48,
        (255, 255, 255),
        1,
        cv2.LINE_AA,
    )

    return annotated


def draw_tripwires(
    frame: np.ndarray,
    tripwires: list | None = None,
) -> np.ndarray:
    """ফ্রেমে ভার্চুয়াল গেট ট্রিপওয়্যার লাইন, দিক নির্দেশক ও IN/OUT কাউন্টার আঁকো (Phase 23)"""
    if not tripwires:
        return frame
    out = frame.copy()
    font = cv2.FONT_HERSHEY_SIMPLEX
    for tw in tripwires:
        if not getattr(tw, "is_active", True):
            continue
        p1 = tuple(int(v) for v in tw.start_point)
        p2 = tuple(int(v) for v in tw.end_point)
        allowed = getattr(tw, "allowed_direction", "both")
        line_color = (255, 220, 40) if allowed == "both" else (0, 165, 255)
        cv2.line(out, p1, p2, line_color, 3, cv2.LINE_AA)
        cv2.circle(out, p1, 5, (255, 255, 255), -1)
        cv2.circle(out, p2, 5, (255, 255, 255), -1)
        mid_x = (p1[0] + p2[0]) // 2
        mid_y = (p1[1] + p2[1]) // 2
        label = f"{tw.name} | IN:{getattr(tw, 'in_count', 0)} OUT:{getattr(tw, 'out_count', 0)}"
        cv2.putText(out, label, (max(10, mid_x - 80), max(24, mid_y - 10)), font, 0.48, line_color, 2, cv2.LINE_AA)
    return out


def annotate_pose_frame(
    frame: np.ndarray,
    frame_detections: FrameDetections,
    track_states: dict | None = None,
    fall_states: dict | None = None,
    zones: list | None = None,
    intruded_zone_ids: set[str] | None = None,
    active_alert_text: str = "",
    fps: float = 0.0,
    source_name: str = "",
    total_unique: int = 0,
    crowd_snapshot: dict | None = None,
    crowd_zones: list | None = None,
    tripwires: list | None = None,
) -> np.ndarray:
    """Phase 3-6, 16 & 23 full annotation — zones + tripwires + trajectories + poses + tracked boxes + occupancy HUD + alert banner + info bar।"""
    # 0. Polygon Zones (সবকিছুর নিচে আঁকো)
    combined_zones = list(zones or []) + list(crowd_zones or [])
    if combined_zones:
        frame = draw_zones(frame, combined_zones, intruded_zone_ids=intruded_zone_ids)

    # 0.5 Virtual Tripwires (Phase 23)
    if tripwires:
        frame = draw_tripwires(frame, tripwires)

    # 1. Trajectory trail (box-এর নিচে)
    if track_states:
        frame = draw_trajectories(frame, track_states)

    # 2. Pose skeletons
    frame = draw_poses(frame, frame_detections)

    # 3. Tracked bounding boxes with telemetry & fall highlights
    annotated = draw_tracked_detections(
        frame,
        frame_detections,
        track_states=track_states,
        fall_states=fall_states,
    )

    # 4. Info bar (Stats সহ)
    pose_count = sum(
        1 for d in frame_detections.detections if d.pose is not None and d.pose.count > 0
    )
    extra = f"Tracked: {sum(1 for d in frame_detections.detections if d.track_id is not None)}  Poses: {pose_count}"
    if total_unique > 0:
        extra += f"  Total: {total_unique}"

    annotated = draw_info_bar(
        annotated,
        frame_detections,
        fps=fps,
        source_name=source_name,
        extra_info=extra,
    )

    # 4.5 Phase 16: Occupancy & Crowd Density HUD
    if crowd_snapshot is not None:
        annotated = draw_crowd_overlay(annotated, crowd_snapshot)

    # 5. Phase 5-6 & 16: Critical Alert Banner (যদি থাকে)
    if active_alert_text:
        h, w = annotated.shape[:2]
        banner_h = 42
        # লাল ব্যাকগ্রাউন্ড ব্যানার (ফ্রেমের নিচে)
        cv2.rectangle(annotated, (0, h - banner_h), (w, h), (0, 0, 220), -1)
        cv2.putText(
            annotated,
            active_alert_text,
            (20, h - 14),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65,
            (255, 255, 255),
            2,
            cv2.LINE_AA,
        )

    return annotated

