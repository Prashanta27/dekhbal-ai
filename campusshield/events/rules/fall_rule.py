"""Dekhbal.ai — Fall Detection Rule (Plan Part 4)

State Machine:
  NORMAL
    ↓ [velocity spike > 50 px/frame OR aspect ratio > 1.2 OR torso angle > 60°]
  FALL_CANDIDATE
    ↓ [ব্যক্তি horizontal অবস্থায় থাকে > 2.5 সেকেন্ড (torso angle >= 60° বা AR >= 1.2)]
  CONFIRMED_FALL (severity: critical)
    ↓ [ব্যক্তি ground-এ নিশ্চল থাকে > 30 সেকেন্ড]
  MEDICAL_EMERGENCY (severity: critical)

False Alarm Suppression:
  - বসে পড়া (sitting): aspect ratio ~0.7-0.95, torso angle 20°-45° (never >= 60°) -> NORMAL
  - হোঁচট খেয়ে সাথে সাথে ওঠা: < 2.5 সেকেন্ডে torso angle < 35° -> NORMAL
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from loguru import logger

from campusshield.config.settings import settings
from campusshield.events.schema import BaseRule, RuleResult
from campusshield.tracking.state import TrackState


class FallState(str, Enum):
    NORMAL = "NORMAL"
    FALL_CANDIDATE = "FALL_CANDIDATE"
    CONFIRMED_FALL = "CONFIRMED_FALL"
    MEDICAL_EMERGENCY = "MEDICAL_EMERGENCY"


@dataclass
class TrackFallContext:
    """একটি নির্দিষ্ট track_id-র ফল স্টেট ও টাইমিং তথ্য"""
    state: FallState = FallState.NORMAL
    candidate_start_time: float = 0.0     # কখন ফল ক্যান্ডিডেট হলো
    confirmed_start_time: float = 0.0     # কখন ফল কনফার্ম হলো
    last_horizontal_time: float = 0.0     # সর্বশেষ কখন শুয়ে থাকতে দেখা গেছে
    peak_velocity: float = 0.0            # পতনের মুহূর্তের সর্বোচ্চ বেগ
    trigger_reason: str = ""              # কী সিগন্যালে ট্রিগার হলো


class FallRule(BaseRule):
    """Event Engine Rule: মানুষের পতন শনাক্তকরণ (Plan Part 4)

    ৩টি সিগন্যাল একত্রিত করে মাল্টি-কিউ স্টেট মেশিন:
      1. Torso Angle (MediaPipe 33 keypoints)
      2. BBox Aspect Ratio (width / height)
      3. Vertical Velocity & Height Drop Pct
    """

    def __init__(
        self,
        torso_angle_thresh: float | None = None,
        aspect_ratio_thresh: float | None = None,
        velocity_thresh: float | None = None,
        confirmation_seconds: float | None = None,
        bbox_height_drop_pct: float | None = None,
        emergency_seconds: float = 30.0,
    ):
        super().__init__(name="FallRule")
        self.angle_thresh = (
            torso_angle_thresh
            if torso_angle_thresh is not None
            else settings.fall.torso_angle_threshold
        )
        self.ar_thresh = (
            aspect_ratio_thresh
            if aspect_ratio_thresh is not None
            else settings.fall.aspect_ratio_threshold
        )
        self.vel_thresh = (
            velocity_thresh
            if velocity_thresh is not None
            else settings.fall.velocity_threshold
        )
        self.conf_sec = (
            confirmation_seconds
            if confirmation_seconds is not None
            else settings.fall.confirmation_seconds
        )
        self.drop_thresh = (
            bbox_height_drop_pct
            if bbox_height_drop_pct is not None
            else settings.fall.bbox_height_drop_pct
        )
        self.emergency_sec = emergency_seconds

        self._contexts: dict[int, TrackFallContext] = {}

    def get_track_fall_state(self, track_id: int) -> FallState:
        """নির্দিষ্ট ট্র্যাকের বর্তমান ফল স্টেট রিটার্ন করো।"""
        ctx = self._contexts.get(track_id)
        return ctx.state if ctx else FallState.NORMAL

    def get_all_fall_states(self) -> dict[int, FallState]:
        """সব ট্র্যাকের স্টেট ডিকশনারি"""
        return {tid: ctx.state for tid, ctx in self._contexts.items()}

    def evaluate(
        self,
        track_state: TrackState,
        frame_index: int,
        timestamp: float,
    ) -> RuleResult | None:
        """একটি ব্যক্তির ট্র্যাক স্টেট বিশ্লেষণ করে স্টেট মেশিন আপডেট করো।"""
        tid = track_state.track_id
        if tid not in self._contexts:
            self._contexts[tid] = TrackFallContext()

        ctx = self._contexts[tid]
        snap = track_state.latest
        if snap is None:
            return None

        # ─── 1. সিগন্যাল সংগ্রহ (Plan Part 4) ──────────────────────
        angle = track_state.current_torso_angle
        ar = track_state.current_aspect_ratio
        vy = track_state.vertical_velocity
        height_drop = track_state.height_drop_pct

        # ব্যক্তি অনুভূমিক/মাটিতে পড়ে আছে কি না
        is_angle_horizontal = (angle is not None and angle >= self.angle_thresh)
        is_ar_horizontal = (ar >= self.ar_thresh)
        is_horizontal = is_angle_horizontal or is_ar_horizontal

        if is_horizontal:
            ctx.last_horizontal_time = timestamp

        # ─── 2. স্টেট মেশিন ট্রানজিশন ─────────────────────────────

        # CASE A: NORMAL স্টেট
        if ctx.state == FallState.NORMAL:
            # পতনের সূচনা পরীক্ষা (Velocity spike, sudden height drop, or sudden horizontal angle)
            has_vel_spike = (vy >= self.vel_thresh)
            has_height_drop = (height_drop >= self.drop_thresh)

            if (has_vel_spike or has_height_drop or is_angle_horizontal) and is_horizontal:
                # ফল ক্যান্ডিডেট ট্রিগার
                ctx.state = FallState.FALL_CANDIDATE
                ctx.candidate_start_time = timestamp
                ctx.peak_velocity = max(ctx.peak_velocity, vy)
                reasons = []
                if is_angle_horizontal:
                    reasons.append(f"Angle={angle:.0f}°")
                if is_ar_horizontal:
                    reasons.append(f"AR={ar:.2f}")
                if has_vel_spike:
                    reasons.append(f"VelSpike={vy:.1f}px")
                if has_height_drop:
                    reasons.append(f"Drop={height_drop:.0%}")
                ctx.trigger_reason = ", ".join(reasons)

                logger.warning(
                    f"⚠️ Fall Candidate [Track #{tid}] @ Frame {frame_index}: {ctx.trigger_reason}"
                )

                # ক্যান্ডিডেট ইভেন্ট (ইন্টারনাল সতর্কতা)
                return RuleResult(
                    rule_name=self.name,
                    event_type="fall_candidate",
                    severity="medium",
                    confidence=self._calculate_confidence(angle, ar, vy, height_drop),
                    timestamp=timestamp,
                    frame_index=frame_index,
                    track_id=tid,
                    bbox=snap.bbox,
                    metadata={
                        "state": ctx.state.value,
                        "torso_angle": angle,
                        "aspect_ratio": ar,
                        "velocity": vy,
                        "height_drop_pct": height_drop,
                        "trigger_reason": ctx.trigger_reason,
                    },
                )

        # CASE B: FALL_CANDIDATE স্টেট
        elif ctx.state == FallState.FALL_CANDIDATE:
            duration_horizontal = timestamp - ctx.candidate_start_time

            # ফলস পজিটিভ সমাধান: ব্যক্তি কি আবার উঠে দাঁড়িয়েছেন?
            # যদি torso angle < 35° (বা pose বন্ধ থাকলে None) এবং AR < 0.75 হয় -> স্বাভাবিক
            if self._is_person_upright(angle, ar) and not is_horizontal:
                logger.info(
                    f"✅ False Fall Suppressed [Track #{tid}]: ব্যক্তি স্বাভাবিক খাড়া অবস্থানে ফিরেছেন (Angle={angle}°)"
                )
                ctx.state = FallState.NORMAL
                ctx.candidate_start_time = 0.0
                return None

            # কনফার্মেশন শর্ত: ব্যক্তি অনুভূমিক অবস্থায় কাটিয়েছে >= confirmation_seconds
            if duration_horizontal >= self.conf_sec and is_horizontal:
                ctx.state = FallState.CONFIRMED_FALL
                ctx.confirmed_start_time = timestamp
                confidence = self._calculate_confidence(angle, ar, ctx.peak_velocity, height_drop)

                logger.critical(
                    f"🚨 CONFIRMED FALL [Track #{tid}] @ Frame {frame_index}! "
                    f"Duration={duration_horizontal:.1f}s | Confidence={confidence:.0%}"
                )

                return RuleResult(
                    rule_name=self.name,
                    event_type="fall_detected",
                    severity="critical",
                    confidence=confidence,
                    timestamp=timestamp,
                    frame_index=frame_index,
                    track_id=tid,
                    bbox=snap.bbox,
                    metadata={
                        "state": ctx.state.value,
                        "torso_angle": angle,
                        "aspect_ratio": ar,
                        "duration_horizontal": round(duration_horizontal, 2),
                        "peak_velocity": ctx.peak_velocity,
                        "trigger_reason": ctx.trigger_reason,
                    },
                )

        # CASE C: CONFIRMED_FALL স্টেট
        elif ctx.state == FallState.CONFIRMED_FALL:
            # ব্যক্তি যদি উঠে দাঁড়ান
            if self._is_person_upright(angle, ar):
                logger.info(f"ℹ️ Track #{tid} পতনের পর পুনরায় উঠে দাঁড়িয়েছেন। স্টেট NORMAL করা হলো।")
                ctx.state = FallState.NORMAL
                ctx.confirmed_start_time = 0.0
                return None

            # প্রোলংড ইনঅ্যাক্টিভিটি / মেডিক্যাল ইমার্জেন্সি (> 30 সেকেন্ড নিশ্চল)
            time_on_ground = timestamp - ctx.confirmed_start_time
            if time_on_ground >= self.emergency_sec and ctx.state != FallState.MEDICAL_EMERGENCY:
                ctx.state = FallState.MEDICAL_EMERGENCY
                logger.critical(
                    f"🆘 MEDICAL EMERGENCY [Track #{tid}]! ব্যক্তি {time_on_ground:.0f} সেকেন্ড ধরে মাটিতে নিশ্চল!"
                )
                return RuleResult(
                    rule_name=self.name,
                    event_type="medical_emergency",
                    severity="critical",
                    confidence=0.98,
                    timestamp=timestamp,
                    frame_index=frame_index,
                    track_id=tid,
                    bbox=snap.bbox,
                    metadata={
                        "state": ctx.state.value,
                        "time_on_ground": round(time_on_ground, 1),
                        "torso_angle": angle,
                        "aspect_ratio": ar,
                    },
                )

        # CASE D: MEDICAL_EMERGENCY স্টেট
        elif ctx.state == FallState.MEDICAL_EMERGENCY:
            if self._is_person_upright(angle, ar):
                ctx.state = FallState.NORMAL
                return None

        return None

    @staticmethod
    def _is_person_upright(angle: float | None, aspect_ratio: float) -> bool:
        """ব্যক্তি পুনরায় সোজা হয়ে দাঁড়িয়েছেন কি না (pose বন্ধ থাকলে শুধু aspect ratio দিয়ে)।"""
        if angle is not None:
            return angle < 35.0 and aspect_ratio < 0.75
        return aspect_ratio < 0.75

    def _calculate_confidence(
        self,
        angle: float | None,
        aspect_ratio: float,
        velocity: float,
        height_drop: float,
    ) -> float:
        """মাল্টি-কিউ কনফিডেন্স স্কোর গণনা (0.60 - 0.98)।"""
        score = 0.5

        # 1. Torso Angle Cue (0.0 - 0.25)
        if angle is not None:
            if angle >= 75.0:
                score += 0.25
            elif angle >= 60.0:
                score += 0.18
            elif angle >= 45.0:
                score += 0.10

        # 2. Aspect Ratio Cue (0.0 - 0.20)
        if aspect_ratio >= 1.4:
            score += 0.20
        elif aspect_ratio >= 1.1:
            score += 0.15
        elif aspect_ratio >= 0.9:
            score += 0.08

        # 3. Height Drop Cue (0.0 - 0.15)
        if height_drop >= 0.40:
            score += 0.15
        elif height_drop >= 0.25:
            score += 0.08

        # 4. Velocity Spike Cue (0.0 - 0.10)
        if velocity >= 40.0:
            score += 0.10
        elif velocity >= 20.0:
            score += 0.05

        return round(min(0.98, max(0.60, score)), 2)

    def reset(self) -> None:
        """সব ট্র্যাকের স্টেট মেমরি পরিষ্কার করো"""
        self._contexts.clear()
        logger.info("FallRule স্টেট রিসেট করা হয়েছে")
