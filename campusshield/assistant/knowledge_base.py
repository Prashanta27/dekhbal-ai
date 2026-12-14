"""Dekhbal.ai — Verified Bilingual Knowledge Base for RAG Search Engine (Phase 25)

সিস্টেমের প্রতিটি ফেজ (Phase 1–24), UI ট্যাব, মডাল, AI রুল, RBAC রোল এবং কনফিগারেশন সেটিংসের
যাচাইকৃত তথ্য (বাংলা ও ইংরেজি), ধাপে ধাপে ব্যবহারবিধি ও সোর্স সাইটেশন সংরক্ষণ করে।
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class KnowledgeChunk:
    """RAG-এর জন্য একটি একক ডকুমেন্টেশন চাঙ্ক ও সাইটেশন মেটাডেটা"""
    chunk_id: str
    phase: str
    phase_numbers: tuple[int, ...]
    title: str
    title_bn: str
    ui_tab: str                    # monitoring | incidents | analytics | evaluation | alerts | security
    ui_action: str | None          # open_source_modal | open_emergency_modal | open_login_modal | None
    ui_action_label: str
    source_ref: str                # সঠিক কোড/UI রেফারেন্স (Citation)
    keywords: tuple[str, ...]
    summary_bn: str
    steps_bn: tuple[str, ...]
    summary_en: str = ""
    steps_en: tuple[str, ...] = ()
    related_questions: tuple[str, ...] = field(default_factory=tuple)

    def searchable_text(self) -> str:
        return " ".join([
            self.phase,
            self.title,
            self.title_bn,
            self.source_ref,
            " ".join(self.keywords),
            self.summary_bn,
            " ".join(self.steps_bn),
            self.summary_en,
            " ".join(self.steps_en),
        ])

    def to_citation(self, index: int, score: float, language: str = "bn") -> dict[str, Any]:
        return {
            "index": index,
            "chunk_id": self.chunk_id,
            "phase": self.phase,
            "title": self.title,
            "title_bn": self.title_bn,
            "source_ref": self.source_ref,
            "ui_tab": self.ui_tab,
            "ui_action": self.ui_action,
            "ui_action_label": self.ui_action_label,
            "score": round(float(score), 3),
            "excerpt": self.summary_en if (language == "en" and self.summary_en) else self.summary_bn,
        }


def build_knowledge_chunks(readme_path: Path | None = None) -> list[KnowledgeChunk]:
    """Dekhbal.ai-এর সব ফিচার ও ফেজের সম্পূর্ণ দ্বিভাষিক RAG নলেজ বেস"""
    chunks: list[KnowledgeChunk] = [
        KnowledgeChunk(
            chunk_id="kb_video_sources",
            phase="Phase 1, 8, 14",
            phase_numbers=(1, 8, 14),
            title="Live Monitoring & Video Sources Setup (Upload / Mobile IP / RTSP / Webcam)",
            title_bn="লাইভ সিসিটিভি মনিটরিং ও ভিডিও সোর্স (Upload / Mobile / RTSP / Webcam) সেটআপ",
            ui_tab="monitoring",
            ui_action="open_source_modal",
            ui_action_label="Open Video Source Config Modal",
            source_ref="Live CCTV Monitoring → Configure Video Source | campusshield/cv/video_source.py",
            keywords=(
                "video", "source", "webcam", "camera", "rtsp", "cctv", "mobile", "ip", "upload",
                "mp4", "stream", "feed", "2x2", "grid", "single", "phase 1", "phase 8", "phase 14",
                "ভিডিও", "ক্যামেরা", "ওয়েবক্যাম", "মোবাইল", "আপলোড", "স্ট্রিম", "সোর্স",
            ),
            summary_bn=(
                "আপনি লাইভ মনিটরিং ট্যাব থেকে একাধিক ক্যামেরা (cam_001–cam_003 বা কাস্টম ক্যামেরা) পরিচালনা করতে, "
                "MP4 ফাইল আপলোড করতে, মোবাইলের IP Webcam/DroidCam লিংক করতে অথবা RTSP সিসিটিভি স্ট্রিম যুক্ত করতে পারেন।"
            ),
            steps_bn=(
                "প্রথমে উপরে 'Live CCTV Monitoring' ট্যাবে যান।",
                "ভিডিও ফিডের নিচে বা টুলবার থেকে 'Configure Source / Upload Video' বাটনে ক্লিক করুন।",
                "টার্গেট ক্যামেরা (যেমন cam_001) সিলেক্ট করে 'File Upload', 'Mobile Camera', 'CCTV / RTSP', অথবা 'Webcam' ট্যাব বেছে নিন।",
                "Webcam ব্যবহারের সময় লোকাল ডিভাইস ইনডেক্স (0 বা 1) দিন; সমস্যা হলে অটো-রিস্টার্ট ও ফ্রেম-ফলব্যাক কাজ করবে।",
                "একসাথে সব ক্যামেরা দেখতে টপ-রাইটে '2x2 Grid View' বাটনে ক্লিক করুন।",
            ),
            summary_en=(
                "From the Live CCTV Monitoring tab, you can manage multiple camera pipelines (cam_001–cam_003 or custom streams), "
                "upload MP4 files, connect Mobile IP Webcam/DroidCam feeds, or attach live RTSP CCTV streams."
            ),
            steps_en=(
                "Open the 'Live CCTV Monitoring' tab.",
                "Click 'Configure Source / Upload Video' in the monitoring toolbar.",
                "Select your target camera (e.g., cam_001) and pick 'File Upload', 'Mobile Camera', 'CCTV / RTSP', or 'Webcam'.",
                "For local webcams, enter device index 0 or 1; built-in reconnect fallback handles timeouts gracefully.",
                "Switch to '2x2 Grid View' to monitor all active camera feeds side by side.",
            ),
            related_questions=(
                "নতুন ক্যামেরা কিভাবে যোগ বা রিস্টার্ট করবো?",
                "How do I draw a custom restricted zone?",
            ),
        ),
        KnowledgeChunk(
            chunk_id="kb_visual_zones",
            phase="Phase 6 & Phase 19",
            phase_numbers=(6, 19),
            title="Restricted Zone Configuration & Interactive Visual Polygon Zone Editor",
            title_bn="রেস্ট্রিক্টেড জোন ও ইন্টারেক্টিভ ভিজ্যুয়াল জোন এডিটর (Phase 6 & 19)",
            ui_tab="monitoring",
            ui_action=None,
            ui_action_label="Go to Live Monitoring → Visual Zone Editor",
            source_ref="Live CCTV Monitoring → Visual Zone Editor | campusshield/cv/multi_camera.py & events/rules/zone_rule.py",
            keywords=(
                "zone", "restricted", "polygon", "draw", "editor", "canvas", "preset", "intrusion",
                "boundary", "point", "undo", "clear", "phase 6", "phase 19",
                "জোন", "রেস্ট্রিক্টেড", "আঁকা", "বাউন্ডারি", "অনুপ্রবেশ", "পলিগন", "এডিটর",
            ),
            summary_bn=(
                "অ্যাডমিন নিজ পছন্দের ক্যামেরার লাইভ স্ন্যাপশটের ওপর সরাসরি মাউস ক্লিক করে কাস্টম রেস্ট্রিক্টেড পলিগন জোন আঁকতে বা প্রিসেট জোন চালু/বন্ধ করতে পারেন (কোনো হার্ডকোডেড জোন ডিফল্টভাবে চাপিয়ে দেওয়া হয় না)।"
            ),
            steps_bn=(
                "'Live CCTV Monitoring' ট্যাবের নিচের অংশে 'Visual Zone Editor' কার্ডে যান।",
                "টার্গেট ক্যামেরা সিলেক্ট করে 'Draw Custom Polygon' মোড বেছে নিন এবং স্ন্যাপশট রিফ্রেশ করুন।",
                "ছবির ওপর ৩ বা ততোধিক পয়েন্টে ক্লিক করে পলিগন সীমানা তৈরি করুন (প্রয়োজনে Undo Point বা Clear ব্যবহার করুন)।",
                "জোনের নাম (যেমন: Chemical Storage) ও Severity ('high' বা 'critical') লিখে 'Save Custom Zone' চাপুন।",
                "যেকোনো সময় পুরনো জোন নিষ্ক্রিয় করতে 'Clear All Zones' ব্যবহার করুন।",
            ),
            summary_en=(
                "Admins can interactively draw custom restricted polygon zones directly over any camera's live snapshot or toggle preset zones—no hardcoded zones are enforced by default."
            ),
            steps_en=(
                "Scroll to the 'Visual Zone Editor' panel inside the 'Live CCTV Monitoring' tab.",
                "Select your target camera, switch to 'Draw Custom Polygon', and click 'Refresh Snapshot'.",
                "Click 3 or more points on the canvas to outline the restricted boundary (use Undo Point or Clear if needed).",
                "Enter a zone name and severity ('high' or 'critical'), then click 'Save Custom Zone'.",
                "Use 'Clear All Zones' anytime to remove active zones for that camera.",
            ),
            related_questions=(
                "Camera Fleet Health অফলাইন দেখালে কি করবো?",
                "How do I set up After-Hours Curfew Escalation?",
            ),
        ),
        KnowledgeChunk(
            chunk_id="kb_fleet_watchdog",
            phase="Phase 19",
            phase_numbers=(19,),
            title="Camera Fleet Health Watchdog & Dynamic Camera Management",
            title_bn="ক্যামেরা ফ্লিট হেলথ ওয়াচডগ ও নতুন ক্যামেরা ব্যবস্থাপনা (Phase 19)",
            ui_tab="monitoring",
            ui_action=None,
            ui_action_label="Go to Camera Fleet Health Panel",
            source_ref="Live CCTV Monitoring → Camera Fleet Health & Stream Watchdog | campusshield/cv/multi_camera.py & api/app.py",
            keywords=(
                "health", "watchdog", "fleet", "offline", "degraded", "initializing", "online",
                "restart", "add", "delete", "camera", "fps", "resolution", "phase 19",
                "হেলথ", "ওয়াচডগ", "অফলাইন", "রিস্টার্ট", "নতুন ক্যামেরা", "ডিলিট",
            ),
            summary_bn=(
                "প্রতিটি ক্যামেরার লাইভ স্ট্যাটাস (ONLINE, INITIALIZING, DEGRADED, OFFLINE, STOPPED), FPS, রেজোলিউশন এবং রিকানেক্ট কাউন্ট রিয়েল-টাইমে পর্যবেক্ষণ ও ১-ক্লিকে রিস্টার্ট করা যায়।"
            ),
            steps_bn=(
                "'Live CCTV Monitoring' ট্যাবে 'Camera Fleet Health & Stream Watchdog' সেকশন দেখুন।",
                "কোনো ক্যামেরা OFFLINE বা DEGRADED হলে সেই কার্ডের 'Restart' বাটনে ক্লিক করে থ্রেড পুনরায় চালু করুন।",
                "নতুন সিসিটিভি/ফাইল ক্যামেরা যুক্ত করতে '+ Add Camera' বাটনে ক্লিক করে নাম, সোর্স টাইপ (mp4/rtsp/webcam) ও URI দিন।",
                "কাস্টম ক্যামেরা বাদ দিতে কার্ডের ডিলিট আইকনে ক্লিক করুন।",
            ),
            summary_en=(
                "Monitor every camera's real-time health state (ONLINE, INITIALIZING, DEGRADED, OFFLINE, STOPPED), live FPS, resolution, and reconnect count with one-click stream restarts."
            ),
            steps_en=(
                "Locate the 'Camera Fleet Health & Stream Watchdog' section in 'Live CCTV Monitoring'.",
                "Click 'Restart' on any OFFLINE or DEGRADED camera card to cleanly reinitialize its pipeline thread.",
                "Click '+ Add Camera' to dynamically register a new MP4, RTSP, or webcam source.",
                "Click the delete button on any custom camera card to remove it.",
            ),
            related_questions=(
                "Phase 19 Visual Zone Editor কিভাবে ব্যবহার করবো?",
                "How do I configure video sources?",
            ),
        ),
        KnowledgeChunk(
            chunk_id="kb_behavioral_rules",
            phase="Phase 2, 3, 4, 5, 20, 21",
            phase_numbers=(2, 3, 4, 5, 20, 21),
            title="AI Behavioral Safety Rules (Fall, Worker-Down Inactivity, Perimeter Loitering)",
            title_bn="AI আচরণগত নিরাপত্তা রুলস (Fall, Prolonged Inactivity / Worker-Down, Loitering)",
            ui_tab="evaluation",
            ui_action=None,
            ui_action_label="Go to Accuracy & Tuning Tab",
            source_ref="campusshield/events/rules/fall_rule.py, inactivity_rule.py, loitering_rule.py | Accuracy & Tuning",
            keywords=(
                "fall", "pose", "mediapipe", "yolo", "bytetrack", "inactivity", "worker", "down",
                "stationary", "fainted", "loitering", "pacing", "dwell", "rule", "threshold",
                "phase 2", "phase 3", "phase 4", "phase 5", "phase 20", "phase 21",
                "পড়ে", "পতন", "নিশ্চল", "অচেতন", "লোইটারিং", "ঘোরাফেরা", "রুল",
            ),
            summary_bn=(
                "সিস্টেম YOLOv8n + ByteTrack + MediaPipe 33-কীপয়েন্ট পোজ বিশ্লেষণ করে ৩টি আচরণগত ঝুঁকি স্বয়ংক্রিয়ভাবে ধরে: হঠাৎ পতন (FallRule), দীর্ঘক্ষণ নিশ্চলতা/অচেতনতা (InactivityRule: >25s High, >60s Critical) এবং সন্দেহজনক পায়চারি (LoiteringRule: 150px সীমায় >30s ঘোরাফেরা)।"
            ),
            steps_bn=(
                "লাইভ স্ট্রিমে ক্যামেরা চালু থাকলে AI পাইপলাইন স্বয়ংক্রিয়ভাবে সব রুল মূল্যায়ন করে।",
                "ফলস-পজিটিভ কমাতে বা থ্রেশহোল্ড টিউন করতে 'Accuracy & Tuning' ট্যাবে যান।",
                "সেখানে 'Run Benchmark Validation' চাপলে F1 স্কোর, প্রিসিশন/রিকল ও থ্রেশহোল্ড স্লাইডার পাওয়া যায়।",
                ".env ফাইলে FALL_, INACTIVITY_, LOITERING_ প্রিফিক্স দিয়ে স্থায়ী সময়সীমা ও ব্যাসার্ধ সেট করা যায়।",
            ),
            summary_en=(
                "Using YOLOv8n + ByteTrack + MediaPipe 33-keypoint pose estimation, the engine detects sudden falls (FallRule), worker-down stillness (InactivityRule: >25s High / >60s Critical), and perimeter pacing (LoiteringRule: >30s within 150px)."
            ),
            steps_en=(
                "Behavioral rules run automatically across all active camera threads.",
                "Open the 'Accuracy & Tuning' tab to suppress false positives and calibrate thresholds.",
                "Click 'Run Benchmark Validation' to inspect Precision, Recall, F1 Score, and threshold sliders.",
                "Override defaults persistently in .env using FALL_, INACTIVITY_, or LOITERING_ prefixes.",
            ),
            related_questions=(
                "কিভাবে অ্যালার্ট সাউন্ড বা ডিসপ্যাচার সেটআপ করবো?",
                "How do I acknowledge incidents and track SLA?",
            ),
        ),
        KnowledgeChunk(
            chunk_id="kb_incidents_ai_sla",
            phase="Phase 7, 9, 11, 15, 24",
            phase_numbers=(7, 9, 11, 15, 24),
            title="Incident Desk, Bengali AI Audit Reports, Clip Playback & SLA Assignment",
            title_bn="ইনসিডেন্ট ডেস্ক, বাংলা AI রিপোর্ট, ভিডিও ক্লিপ এবং SLA অ্যাসাইনমেন্ট (Phase 15 & 24)",
            ui_tab="incidents",
            ui_action=None,
            ui_action_label="Open Incident Desk",
            source_ref="Incident Desk → Detail Modal & SLA Watchdog | campusshield/reports/providers.py & events/sla.py",
            keywords=(
                "incident", "report", "ai", "summary", "clip", "snapshot", "resolve", "csv", "json",
                "export", "sla", "acknowledge", "assign", "breach", "deadline", "ollama", "openai",
                "phase 7", "phase 9", "phase 11", "phase 15", "phase 24",
                "ইনসিডেন্ট", "রিপোর্ট", "ক্লিপ", "স্ন্যাপশট", "অ্যাকনলেজ", "অ্যাসাইন", "ব্রীচ",
            ),
            summary_bn=(
                "প্রতিটি ঘটনার সাথে প্রি/পোস্ট ভিডিও ক্লিপ, স্ন্যাপশট, বাংলা AI তদন্ত রিপোর্ট, অপারেটর SLA অ্যাকনলেজমেন্ট (Critical: 60s, High: 180s) এবং CSV/JSON এক্সপোর্ট যুক্ত থাকে।"
            ),
            steps_bn=(
                "'Incident Desk' ট্যাবে গিয়ে উপরে SLA Watchdog কার্ডে কতগুলো ঘটনা অ্যাকনলেজ বা ব্রীচ হয়েছে দেখুন।",
                "যেকোনো ইনসিডেন্ট কার্ডে ক্লিক করলে পূর্ণাঙ্গ মডাল খুলবে যেখানে ভিডিও ক্লিপ, স্ন্যাপশট ও বাংলা AI রিপোর্ট রয়েছে।",
                "দায়িত্ব নিতে 'Assign responder' ও নোট লিখে 'ACK & Assign' চাপুন (এতে SLA টাইমার থেমে IN_PROGRESS হবে)।",
                "কাজ শেষ হলে 'Acknowledge & Resolve Incident' চাপুন; চাইলে 'Export CSV' দিয়ে অডিট রিপোর্ট নামাতে পারেন।",
            ),
            summary_en=(
                "Every incident captures pre/post-event video clips, snapshots, AI diagnostic audit reports, operator SLA countdown tracking (Critical: 60s, High: 180s), and CSV/JSON exports."
            ),
            steps_en=(
                "Open the 'Incident Desk' tab to monitor SLA ACK Compliance and any breached incidents.",
                "Click an incident card to open the detail modal with video playback, snapshot, and AI audit report.",
                "Enter a responder name and note, then click 'ACK & Assign' to lock the SLA timer and transition to IN_PROGRESS.",
                "Click 'Acknowledge & Resolve Incident' once handled, or use 'Export CSV/JSON' for compliance reporting.",
            ),
            related_questions=(
                "SHA-256 এভিডেন্স টেম্পারিং কিভাবে যাচাই করবো?",
                "How do I send alerts to Telegram or Slack?",
            ),
        ),
        KnowledgeChunk(
            chunk_id="kb_crowd_heatmap_briefing",
            phase="Phase 16, 20, 22",
            phase_numbers=(16, 20, 22),
            title="Crowd Occupancy Analytics, Spatial Motion Heatmap & Shift Safety Briefing",
            title_bn="ক্রাউড ডেনসিটি অ্যানালিটিক্স, স্পেশাল মোশন হিটম্যাপ ও শিফট ব্রিফিং (Phase 16, 20, 22)",
            ui_tab="analytics",
            ui_action=None,
            ui_action_label="Open Analytics & Metrics Tab",
            source_ref="Analytics & Metrics → Crowd, Heatmap & Shift Briefing | campusshield/cv/heatmap.py & reports/briefing.py",
            keywords=(
                "analytics", "crowd", "occupancy", "capacity", "cluster", "heatmap", "hotspot", "jet",
                "overlay", "briefing", "shift", "markdown", "phase 16", "phase 20", "phase 22",
                "অ্যানালিটিক্স", "ভিড়", "ক্রাউড", "ধারণক্ষমতা", "হিটম্যাপ", "হটস্পট", "ব্রিফিং", "শিফট",
            ),
            summary_bn=(
                "Analytics ট্যাবে রিয়েল-টাইম জনসংখ্যা গ্রাফ, ধারণক্ষমতা অতিক্রমের সতর্কতা (CrowdRule), ২৪×১৮ স্পেশাল মোশন হিটম্যাপ ওভারলে এবং ম্যানেজমেন্টের জন্য Markdown শিফট সেফটি ব্রিফিং পাওয়া যায়।"
            ),
            steps_bn=(
                "'Analytics & Metrics' ট্যাবে যান।",
                "'Configure Capacity' ব্যবহার করে প্রতিটি ক্যামেরার সর্বোচ্চ ধারণক্ষমতা (যেমন ৮ জন) ও ক্লাস্টার অ্যালার্ট সেট করুন।",
                "'Spatial Motion & Dwell Heatmap' সেকশনে কোন জায়গায় চলাচল বেশি তা দেখুন এবং চাইলে 'Video Overlay: ON' করে লাইভ ফিডের ওপর কালারম্যাপ চালু করুন।",
                "শিফট শেষে 'Shift Safety & Compliance Briefing' কার্ড থেকে 'Refresh Briefing' বা 'Export .MD' ক্লিক করে রিপোর্ট ডাউনলোড করুন।",
            ),
            summary_en=(
                "The Analytics & Metrics tab provides live crowd occupancy timelines, capacity overload alerts, a 24x18 Spatial Motion Heatmap with optional live video JET overlay, and automated Markdown Shift Briefings."
            ),
            steps_en=(
                "Switch to the 'Analytics & Metrics' tab.",
                "Use 'Configure Capacity' to set per-camera occupancy limits and cluster thresholds.",
                "Inspect traffic hotspots in 'Spatial Motion & Dwell Heatmap' and toggle 'Video Overlay: ON' to project the JET heatmap onto live feeds.",
                "Generate or download management shift reports via 'Shift Safety & Compliance Briefing' → 'Export .MD'.",
            ),
            related_questions=(
                "ভার্চুয়াল ট্রিপওয়্যার ও গেট IN/OUT কাউন্টার কিভাবে সেট করবো?",
                "How do I configure storage cleanup?",
            ),
        ),
        KnowledgeChunk(
            chunk_id="kb_tripwires",
            phase="Phase 23",
            phase_numbers=(23,),
            title="Virtual Directional Tripwires (IN/OUT Gate Footfall & Wrong-Way Breach)",
            title_bn="ভার্চুয়াল ডিরেকশনাল ট্রিপওয়্যার ও গেট ফুটফল কাউন্টার (Phase 23)",
            ui_tab="analytics",
            ui_action=None,
            ui_action_label="Go to Analytics → Virtual Tripwires",
            source_ref="Analytics & Metrics → Virtual Tripwires | campusshield/events/rules/tripwire_rule.py",
            keywords=(
                "tripwire", "line", "crossing", "in", "out", "footfall", "counter", "wrong", "way",
                "one-way", "gate", "a_to_b", "b_to_a", "phase 23",
                "ট্রিপওয়্যার", "গেট", "গণনা", "উল্টো", "লাইন", "প্রবেশ", "প্রস্থান",
            ),
            summary_bn=(
                "গেট বা করিডোর ফ্রেমের ওপর কোঅর্ডিনেট লাইন দিয়ে কতজন প্রবেশ করলো (IN), কতজন বের হলো (OUT) এবং একমুখী গেটে কেউ উল্টো দিকে ঢুকলে (Wrong-Way Breach) অ্যালার্ট তৈরি করা যায়।"
            ),
            steps_bn=(
                "'Analytics & Metrics' ট্যাবের 'Virtual Tripwires & Gate Footfall Counters' কার্ডে যান।",
                "ফর্মে গেটের নাম, শুরু ও শেষ বিন্দু (X1, Y1 → X2, Y2) এবং 'Allowed Flow' ('Both Ways', 'One-Way A→B' বা 'One-Way B→A') দিন।",
                "'Add Line' চাপলে লাইভ ভিডিও ফিডে লাইন ও IN/OUT কাউন্টার দেখা যাবে।",
                "গণনা শূন্য করতে 'Reset All Counters' বা লাইন সরাতে ডিলিট আইকন চাপুন।",
            ),
            summary_en=(
                "Draw directional coordinate tripwire lines over gates or corridors to count entries (IN), exits (OUT), net occupancy flow, and detect one-way wrong-way breaches."
            ),
            steps_en=(
                "Open 'Analytics & Metrics' and scroll to 'Virtual Tripwires & Gate Footfall Counters'.",
                "Enter a gate name, coordinates (X1, Y1 → X2, Y2), and 'Allowed Flow' ('Both Ways', 'One-Way A→B', or 'One-Way B→A').",
                "Click 'Add Line' to render the directional tripwire and live counters on the video feed.",
                "Use 'Reset All Counters' or the delete button to clear or remove tripwires.",
            ),
            related_questions=(
                "SHA-256 ফরেনসিক এভিডেন্স কাস্টডি কিভাবে যাচাই করবো?",
                "How do I configure crowd capacity?",
            ),
        ),
        KnowledgeChunk(
            chunk_id="kb_alerts_dispatcher",
            phase="Phase 17",
            phase_numbers=(17,),
            title="Multi-Channel Alert Dispatcher (Webhook / Slack / Telegram / SMTP Email)",
            title_bn="মাল্টি-চ্যানেল অ্যালার্ট ডিসপ্যাচার (Slack / Telegram / Webhook / Email) (Phase 17)",
            ui_tab="alerts",
            ui_action=None,
            ui_action_label="Open Alerts & Channels Tab",
            source_ref="Alerts & Channels → Dispatcher & Audit Logs | campusshield/alerts/dispatcher.py",
            keywords=(
                "alert", "slack", "telegram", "webhook", "email", "smtp", "bot", "token", "hmac",
                "cooldown", "severity", "dispatch", "notification", "test", "phase 17",
                "অ্যালার্ট", "টেলিগ্রাম", "স্ল্যাক", "ইমেইল", "ওয়েবহুক", "নোটিফিকেশন",
            ),
            summary_bn=(
                "কোনো গুরুতর ঘটনা ঘটলে স্বয়ংক্রিয়ভাবে Slack, Telegram Bot, HTTP Webhook (HMAC-SHA256 সহ) এবং SMTP Email-এ রিট্রাই ও কুলডাউনসহ অ্যালার্ট পাঠানো যায়।"
            ),
            steps_bn=(
                "'Alerts & Channels' ট্যাবে যান।",
                "প্রথমে গ্লোবাল পলিসিতে 'Minimum Severity' (যেমন high/critical) ও 'Cooldown (s)' সেট করে সংরক্ষণ করুন।",
                "যে চ্যানেল ব্যবহার করতে চান (Telegram Bot Token + Chat ID, Slack Webhook URL, অথবা Email SMTP) তা পূরণ করে 'Save' দিন।",
                "'Send Test Alert' বাটনে ক্লিক করে লাইভ ডেলিভারি ও নিচের Alert Audit Logs-এ DELIVERED স্ট্যাটাস যাচাই করুন।",
            ),
            summary_en=(
                "Automatically dispatch incident alerts with retry backoff and cooldowns to Slack, Telegram Bot API, HTTP Webhooks (HMAC-SHA256 signed), and SMTP Email."
            ),
            steps_en=(
                "Open the 'Alerts & Channels' tab.",
                "Configure global 'Minimum Severity' and 'Cooldown (s)' settings and save.",
                "Fill in credentials for Telegram, Slack, Webhook, or SMTP Email and save your channel.",
                "Click 'Send Test Alert' and verify delivery status in the Alert Audit Logs table below.",
            ),
            related_questions=(
                "নতুন ইউজার তৈরি বা RBAC পারমিশন কিভাবে সেট করবো?",
                "How do I trigger Emergency Lockdown?",
            ),
        ),
        KnowledgeChunk(
            chunk_id="kb_rbac_security",
            phase="Phase 18",
            phase_numbers=(18,),
            title="RBAC Authentication, JWT Enforcement & Security Audit Trail",
            title_bn="RBAC রোল অ্যাক্সেস কন্ট্রোল, JWT লগইন ও সিকিউরিটি অডিট ট্রেইল (Phase 18)",
            ui_tab="security",
            ui_action="open_login_modal",
            ui_action_label="Open Login / Role Switch Modal",
            source_ref="Security & RBAC → Access Control & Audit Trail | campusshield/security/auth.py",
            keywords=(
                "rbac", "auth", "jwt", "login", "password", "admin", "operator", "auditor", "viewer",
                "role", "permission", "audit", "trail", "enforce", "phase 18",
                "লগইন", "পাসওয়ার্ড", "রোল", "সিকিউরিটি", "অ্যাডমিন", "অডিট", "পারমিশন",
            ),
            summary_bn=(
                "সিস্টেমে ৪টি বিল্ট-ইন RBAC রোল রয়েছে: admin, operator, auditor, viewer (ডিফল্ট ইউজারনেম admin/operator/auditor/viewer এবং পাসওয়ার্ড যথাক্রমে Admin@123, Operator@123, Auditor@123, Viewer@123)। পাবলিশ করার সময় Strict JWT Enforcement চালু করা জরুরি।"
            ),
            steps_bn=(
                "পাবলিশ/প্রোডাকশনের জন্য 'Security & RBAC' ট্যাবে গিয়ে 'Enforce Strict JWT Auth' টগলটি চালু করুন।",
                "ওপরে ডানদিকের ইউজার/রোল পিল বাটনে ক্লিক করে Admin একাউন্টে লগইন করুন এবং ডিফল্ট পাসওয়ার্ড পরিবর্তন বা নতুন ইউজার তৈরি করুন।",
                "'User Management' থেকে টিম মেম্বারদের Operator, Auditor বা Viewer রোল দিয়ে তৈরি করুন।",
                "'Security Audit Trail' টেবিলে অ্যাকশন হিস্টোরি দেখুন এবং 'Export Security Audit CSV' দিয়ে রেকর্ড ডাউনলোড করুন।",
            ),
            summary_en=(
                "Dekhbal.ai enforces 4 RBAC roles (admin, operator, auditor, viewer; default passwords Admin@123, Operator@123, Auditor@123, Viewer@123) backed by HS256 JWT tokens and immutable security audit logs."
            ),
            steps_en=(
                "Open the 'Security & RBAC' tab and enable 'Enforce Strict JWT Auth' before publishing.",
                "Click the top-right User/Role pill to sign in as Admin and update default credentials.",
                "Create team accounts under 'User Management' with Operator, Auditor, or Viewer roles.",
                "Review activity in the 'Security Audit Trail' table or export it via 'Export Security Audit CSV'.",
            ),
            related_questions=(
                "GDPR Privacy Shield (Face Blur) কিভাবে চালু করবো?",
                "How do I configure data retention cleanup?",
            ),
        ),
        KnowledgeChunk(
            chunk_id="kb_privacy_retention",
            phase="Phase 20 & Phase 21",
            phase_numbers=(20, 21),
            title="GDPR Visual Privacy Shield & Automated Storage Retention Lifecycle",
            title_bn="GDPR ভিজ্যুয়াল প্রাইভেসি শিল্ড (Face Blur / Mosaic) ও স্টোরেজ রিটেনশন (Phase 20 & 21)",
            ui_tab="security",
            ui_action=None,
            ui_action_label="Go to Security → Privacy Shield & Retention",
            source_ref="Security & RBAC → Privacy Shield & Storage Retention | campusshield/cv/privacy.py & storage/retention.py",
            keywords=(
                "privacy", "gdpr", "blur", "face", "pixelate", "mosaic", "anonymize", "exempt",
                "retention", "storage", "cleanup", "dry-run", "disk", "quota", "ttl", "days",
                "phase 20", "phase 21",
                "প্রাইভেসি", "ব্লার", "মুখ", "পিক্সেলেট", "স্টোরেজ", "ক্লিনআপ", "ডিস্ক", "রিটেনশন",
            ),
            summary_bn=(
                "Privacy Policy 1 (Privacy Shield) লাইভ ভিডিওতে AI ডিটেকশন অক্ষুণ্ণ রেখে মুখ ব্লার ('face_blur') বা পুরো বডি পিক্সেলেট ('pixelate_body') করে, আর Privacy Policy 2 (Retention Manager) পুরনো ক্লিপ/আপলোড স্বয়ংক্রিয়ভাবে বা Dry-Run প্রিভিউ দিয়ে পরিষ্কার করে।"
            ),
            steps_bn=(
                "দ্রুত প্রাইভেসি মোড পাল্টাতে Live Monitoring হেডারের ড্রপডাউন থেকে 'Face Blur' বা 'Body Mosaic' বেছে নিন।",
                "বিস্তারিত সেটিংসের জন্য 'Security & RBAC' ট্যাবে গিয়ে Blur Strength, Mosaic Block Size ও 'অ্যালার্ট ট্র্যাক আনব্লার রাখুন' অপশন সেট করে 'Apply Shield' চাপুন।",
                "একই ট্যাবে 'Storage Lifecycle & Data Retention' কার্ডে Clips (দিন), Snapshots (দিন), Uploads (ঘণ্টা) ও Disk Quota (MB) সেট করে 'Save Policy' দিন।",
                "পুরনো ফাইল দেখতে 'Preview Dry-Run' এবং নিশ্চিত হয়ে ডিলিট করতে 'Run Cleanup Now' ব্যবহার করুন।",
            ),
            summary_en=(
                "GDPR Privacy Shield blurs faces ('face_blur') or pixelates full bodies ('pixelate_body') on live feeds and clips without hurting AI detection accuracy, while RetentionManager enforces TTL age limits and disk quotas."
            ),
            steps_en=(
                "Quickly switch privacy modes from the 'Live Monitoring' toolbar dropdown ('Face Blur' or 'Body Mosaic').",
                "Open 'Security & RBAC' → 'GDPR Visual Privacy Shield' to tune Blur Strength, Mosaic Block Size, or active-incident exemptions.",
                "Under 'Storage Lifecycle & Data Retention', configure Clips/Snapshots days, Uploads TTL hours, and Disk Quota (MB), then click 'Save Policy'.",
                "Run 'Preview Dry-Run' before clicking 'Run Cleanup Now' to reclaim disk space safely.",
            ),
            related_questions=(
                "After-Hours Curfew Escalation কিভাবে কাজ করে?",
                "What is the SHA-256 Custody Ledger?",
            ),
        ),
        KnowledgeChunk(
            chunk_id="kb_curfew_custody",
            phase="Phase 22 & Phase 23",
            phase_numbers=(22, 23),
            title="After-Hours Curfew Schedule & Forensic SHA-256 Chain-of-Custody Vault",
            title_bn="আফটার-আওয়ার্স কারফিউ শিডিউল ও SHA-256 এভিডেন্স কাস্টডি ভল্ট (Phase 22 & 23)",
            ui_tab="security",
            ui_action=None,
            ui_action_label="Go to Security → Curfew & Custody Ledger",
            source_ref="Security & RBAC → Curfew & Custody Ledger | campusshield/security/curfew.py & storage/custody.py",
            keywords=(
                "curfew", "night", "after-hours", "schedule", "escalate", "custody", "sha256",
                "sha-256", "hmac", "tamper", "forensic", "verify", "ledger", "phase 22", "phase 23",
                "কারফিউ", "রাত", "কাস্টডি", "হ্যাশ", "যাচাই", "টেম্পার",
            ),
            summary_bn=(
                "কারফিউ মোড চালু থাকলে রাতের নির্ধারিত সময়ে (যেমন 22:00–06:00) কোনো ঘটনা ঘটলে তীব্রতা স্বয়ংক্রিয়ভাবে এক ধাপ বেড়ে যায়, এবং সংরক্ষিত প্রতিটি ভিডিও ক্লিপ/স্ন্যাপশট SHA-256 + HMAC দ্বারা সিল হয়ে টেম্পার-এভিডেন্ট থাকে।"
            ),
            steps_bn=(
                "'Security & RBAC' ট্যাবের 'After-Hours Curfew Escalation Schedule' কার্ডে গিয়ে চেকবক্স টিক দিন, শুরু/শেষ সময় (24h) ও সপ্তাহের দিন (Mon–Sun) সিলেক্ট করে 'Save Curfew Schedule' চাপুন।",
                "ক্লিপ তৈরি হওয়া মাত্র 'Forensic Evidence Chain-of-Custody Ledger'-এ SHA-256 ও HMAC স্বাক্ষর রেকর্ড হয়।",
                "কোনো নির্দিষ্ট ক্লিপ পরিবর্তিত হয়েছে কি না পরীক্ষা করতে Incident Desk থেকে ঘটনাটি খুলে 'Verify SHA-256 Integrity' বাটনে ক্লিক করুন।",
            ),
            summary_en=(
                "After-Hours Curfew automatically escalates incident severity (e.g., High → Critical) during scheduled night windows, while EvidenceCustodyManager seals saved clips/snapshots with SHA-256 + HMAC digests."
            ),
            steps_en=(
                "Open 'Security & RBAC' → 'After-Hours Curfew Escalation Schedule', enable the schedule, set start/end 24h times and active days, then click 'Save Curfew Schedule'.",
                "All recorded clips and snapshots are automatically sealed in the 'Forensic Evidence Chain-of-Custody Ledger'.",
                "Open any incident modal in 'Incident Desk' and click 'Verify SHA-256 Integrity' to confirm zero tampering.",
            ),
            related_questions=(
                "Emergency Command / Evacuation Muster Roll-Call কিভাবে চালাবো?",
                "How do I enable Strict JWT Auth?",
            ),
        ),
        KnowledgeChunk(
            chunk_id="kb_emergency_command",
            phase="Phase 24",
            phase_numbers=(24,),
            title="Emergency Lockdown, Fire Evacuation & Sector Muster Roll-Call Command",
            title_bn="ইমার্জেন্সি লকডাউন, ইভাকুয়েশন ও সেক্টর মাস্টার রোল-কল কমান্ড (Phase 24)",
            ui_tab="monitoring",
            ui_action="open_emergency_modal",
            ui_action_label="Open Emergency Command Modal",
            source_ref="Header → Emergency Command | campusshield/security/emergency.py & api/app.py",
            keywords=(
                "emergency", "evacuation", "lockdown", "medical", "code", "muster", "roll-call",
                "sector", "clear", "all-clear", "fire", "alarm", "drill", "phase 24",
                "জরুরি", "ইমার্জেন্সি", "লকডাউন", "ইভাকুয়েশন", "আগুন", "ড্রিল", "মাস্টার",
            ),
            summary_bn=(
                "অগ্নিকাণ্ড, রাসায়নিক লিক বা সিকিউরিটি থ্রেটে এক ক্লিকে পুরো ক্যাম্পাসে EVACUATION / LOCKDOWN / MEDICAL_CODE ঘোষণা করে প্রতিটি ক্যামেরা সেক্টরের ক্লিয়ারেন্স রোল-কল ও ভেতরে থাকা লাইভ মানুষের সংখ্যা ট্র্যাক করা যায়।"
            ),
            steps_bn=(
                "টপ হেডারের ডানদিকে লাল বর্ডারের 'Emergency Command' বাটনে ক্লিক করুন।",
                "প্রোটোকল ('Fire / Evacuation', 'Security Lockdown' বা 'Medical Code Blue') বেছে নিয়ে কারণ লিখে 'Declare Campus Emergency Mode' চাপুন।",
                "এতে স্ক্রিনের ওপরে ফ্ল্যাশিং জরুরি ব্যানার ও সব ক্যামেরা সেক্টরের মাস্টার তালিকা চালু হবে।",
                "নিরাপত্তা কর্মীরা এলাকা খালি করলে প্রতিটি সেক্টরে 'Mark CLEAR' চাপুন এবং সব স্বাভাবিক হলে 'Declare All-Clear (NORMAL)' চাপুন।",
            ),
            summary_en=(
                "Declare campus-wide EVACUATION, LOCKDOWN, or MEDICAL_CODE posture in one click, broadcast live banners, track remaining headcount inside, and run sector-by-sector Muster Roll-Call clearance."
            ),
            steps_en=(
                "Click the 'Emergency Command' button in the top header.",
                "Choose 'Fire / Evacuation', 'Security Lockdown', or 'Medical Code Blue', enter a reason, and click 'Declare Campus Emergency Mode'.",
                "Track live headcount inside and mark each camera sector 'Mark CLEAR' or 'Need Help' in the Muster Roll-Call checklist.",
                "Click 'Declare All-Clear (NORMAL)' once all sectors are accounted for.",
            ),
            related_questions=(
                "SLA Breached ঘটনা কিভাবে হ্যান্ডেল করবো?",
                "How do I add new Operator users?",
            ),
        ),
        KnowledgeChunk(
            chunk_id="kb_docker_deploy",
            phase="Phase 12",
            phase_numbers=(12,),
            title="Docker Deployment, Environment Variables & Production Startup",
            title_bn="ডকার ডেপ্লয়মেন্ট, .env কনফিগারেশন ও প্রোডাকশন স্টার্টআপ (Phase 12)",
            ui_tab="monitoring",
            ui_action=None,
            ui_action_label="View Live System Status",
            source_ref="Dockerfile, docker-compose.yml, .env.example, campusshield/config/settings.py",
            keywords=(
                "docker", "compose", "deploy", "publish", "production", "env", "uvicorn", "fastapi",
                "port", "postgres", "sqlite", "phase 12",
                "ডকার", "পাবলিশ", "প্রোডাকশন", "সার্ভার", "চালু", "কনফিগ",
            ),
            summary_bn=(
                "প্রোডাকশনে পাবলিশ করার জন্য .env ফাইলে SECURITY_SECRET_KEY, SECURITY_ENFORCE_AUTH=true, ALERT_ কীসমূহ এবং DB_URL সেট করে Docker Compose বা Uvicorn দিয়ে সার্ভার চালানো যায়।"
            ),
            steps_bn=(
                "প্রজেক্ট রুটে '.env.example' কপি করে '.env' তৈরি করুন এবং 'SECURITY_SECRET_KEY' ও ডিফল্ট অ্যাডমিন পাসওয়ার্ড পরিবর্তন করুন।",
                "পাবলিক পাবলিশের আগে ড্যাশবোর্ডের 'Security & RBAC' ট্যাব থেকে 'Enforce Strict JWT Auth' চালু করুন।",
                "সরাসরি চালাতে '.venv\\Scripts\\uvicorn.exe app:app --host 0.0.0.0 --port 8000' অথবা কন্টেইনারে চালাতে 'docker compose up --build -d' ব্যবহার করুন।",
            ),
            summary_en=(
                "Configure production secrets in .env (SECURITY_SECRET_KEY, SECURITY_ENFORCE_AUTH=true, ALERT_* keys, DB_URL) and launch via Uvicorn or Docker Compose."
            ),
            steps_en=(
                "Copy '.env.example' to '.env' and replace default secrets and admin passwords.",
                "Enable 'Enforce Strict JWT Auth' in 'Security & RBAC' before exposing the dashboard publicly.",
                "Run '.venv\\Scripts\\uvicorn.exe app:app --host 0.0.0.0 --port 8000' or 'docker compose up --build -d'.",
            ),
            related_questions=(
                "RBAC Strict Auth কিভাবে চালু করবো?",
                "How do I configure storage retention?",
            ),
        ),
    ]

    target_readme = readme_path or (Path(__file__).resolve().parent.parent.parent / "README.md")
    if target_readme.exists():
        try:
            lines = target_readme.read_text(encoding="utf-8").splitlines()
            roadmap_rows: list[str] = []
            for ln in lines:
                s = ln.strip()
                if s.startswith("|") and "python scripts/run_phase" in s:
                    roadmap_rows.append(s)
            if roadmap_rows:
                chunks.append(
                    KnowledgeChunk(
                        chunk_id="kb_roadmap_index",
                        phase="Phase 1–25 Roadmap",
                        phase_numbers=tuple(range(1, 26)),
                        title="Complete Dekhbal.ai Phase Roadmap & Verification Index",
                        title_bn="Dekhbal.ai-এর সম্পূর্ণ ফেজ রোডম্যাপ (Phase 1–25) ও ভেরিফিকেশন সূচি",
                        ui_tab="monitoring",
                        ui_action=None,
                        ui_action_label="Open Live Dashboard",
                        source_ref="README.md (Roadmap Table Lines 57–84)",
                        keywords=(
                            "roadmap", "phase", "all", "list", "features", "verification", "script",
                            "dekhbal", "dekhbal.ai", "রোডম্যাপ", "ফেজ", "কয়টি", "বাকি", "লিস্ট", "ফিচার", "দেখভাল",
                        ),
                        summary_bn=(
                            f"বর্তমানে Dekhbal.ai প্ল্যাটফর্মে মোট {len(roadmap_rows)}টি প্রোডাকশন ফেজ সম্পন্ন হয়েছে — "
                            "যেখানে YOLO ডিটেকশন, ByteTrack, MediaPipe পোজ, ভিজ্যুয়াল জোন, ক্রাউড, মাল্টি-চ্যানেল অ্যালার্ট, "
                            "RBAC, প্রাইভেসি শিল্ড, হিটম্যাপ, কারফিউ, ট্রিপওয়্যার, SHA-256 কাস্টডি, SLA, ইমার্জেন্সি কমান্ড ও RAG সার্চ ইঞ্জিন অন্তর্ভুক্ত রয়েছে।"
                        ),
                        steps_bn=tuple(row.replace("|", " ").strip() for row in roadmap_rows[-8:]),
                        summary_en=(
                            f"Dekhbal.ai currently includes {len(roadmap_rows)} completed production phases covering AI CV detection/tracking/pose, "
                            "interactive zones, multi-channel alerts, RBAC, GDPR Privacy Shield, heatmaps, curfew escalation, directional tripwires, SHA-256 custody, SLA & emergency command, and this RAG search guide."
                        ),
                        steps_en=tuple(row.replace("|", " ").strip() for row in roadmap_rows[-8:]),
                        related_questions=(
                            "আমি প্রোডাকশনে পাবলিশ করার আগে কি কি সেট করবো?",
                            "How do I set up Restricted Zones?",
                        ),
                    )
                )
        except OSError:
            pass

    return chunks
