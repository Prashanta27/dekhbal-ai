---
title: Dekhbal.ai
emoji: 🛡️
colorFrom: indigo
colorTo: blue
sdk: docker
app_port: 8000
pinned: false
---

# Dekhbal.ai

AI-Powered Safety & Operations Intelligence Platform

## Current Status: Phase 1 — Person Detection ✅

```
Video (MP4 / Webcam / RTSP) → Frame Skip → YOLOv8n (person only) → Annotated Output
```

## Setup (একবারই)

```powershell
powershell -ExecutionPolicy Bypass -File setup.ps1
```

অথবা manually:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

## Quick Test (zip-এর সাথে sample video আছে)

```powershell
.\.venv\Scripts\Activate.ps1
python scripts\run_phase1.py --source output\sample_test.mp4 --display
```

## Run Phase 1

```powershell
# MP4 + window
python scripts/run_phase1.py --source path\to\video.mp4 --display

# MP4 → output/ ফোল্ডারে সেভ
python scripts/run_phase1.py --source path\to\video.mp4 --save-output

# Webcam
python scripts/run_phase1.py --source webcam --display
```

Window বন্ধ করতে `q` চাপো।

## Phase 1 Test Criteria (Plan Part 14)

- [ ] প্রতিটা মানুষের চারপাশে সবুজ box দেখা যাচ্ছে
- [ ] মানুষ ছাড়া অন্য কিছু (চেয়ার, ব্যাগ) detect হচ্ছে না
- [ ] FPS ও person count উপরের bar-এ দেখাচ্ছে
- [ ] CPU-তে effective FPS ≥ 8

## Roadmap (Plan Part 14 — Core 12-Phase MVP)

| Phase | কাজ | Status | Verification Script |
|---|---|---|---|
| 1 | Video → YOLO → Person detection | ✅ Complete | `python scripts/run_phase1.py` |
| 2 | Detection → Tracking (ByteTrack) | ✅ Complete | `python scripts/run_phase2.py` |
| 3 | Tracking → Pose (MediaPipe BlazePose 33 KP) | ✅ Complete | `python scripts/run_phase3.py` |
| 4 | Track State buffer (Rolling Deque 30 frames) | ✅ Complete | `python scripts/run_phase4.py` |
| 5 | FallRule (Torso angle, velocity, bbox ratio) | ✅ Complete | `python scripts/run_phase5.py` |
| 6 | ZoneRule (Polygon boundary & intrusion) | ✅ Complete | `python scripts/run_phase6.py` |
| 7 | Event Engine + Aggregator (Deduplication) | ✅ Complete | `python scripts/run_phase7.py` |
| 8 | FastAPI (REST + MJPEG Live Video Stream) | ✅ Complete | `python scripts/run_phase8.py` |
| 9 | Database Persistence (SQLAlchemy 2.0 / PostgreSQL) | ✅ Complete | `python scripts/run_phase9.py` |
| 10 | React 18 + Tailwind Dashboard | ✅ Complete | `python scripts/run_phase10.py` |
| 11 | Incident Clip & Snapshot Saving | ✅ Complete | `python scripts/run_phase11.py` |
| 12 | Docker Packaging & Compose Orchestration | ✅ Complete | `python scripts/run_phase12.py` |
| 13 | Validation & Threshold Tuning (Alert Fatigue Suppression) | ✅ Complete | `python scripts/run_phase13.py` |
| 14 | Multi-Camera Support & Concurrency | ✅ Complete | `python scripts/run_phase14.py` |
| 15 | LLM-Powered AI Incident Reports & Investigation Suite | ✅ Complete | `python scripts/run_phase15.py` |
| 16 | Crowd Density & Occupancy Analytics | ✅ Complete | `python scripts/run_phase16.py` |
| 17 | Multi-Channel Alert Dispatcher & Audit Logs | ✅ Complete | `python scripts/run_phase17.py` |
| 18 | RBAC Auth, Security Audit Trail & Compliance Export | ✅ Complete | `python scripts/run_phase18.py` |
| 19 | Visual Zone Editor & Camera Fleet Health Watchdog | ✅ Complete | `python scripts/run_phase19.py` |
| 20 | Worker-Down Inactivity Rule, Storage Retention & Shift Briefing | ✅ Complete | `python scripts/run_phase20.py` |
| 21 | GDPR Visual Privacy Shield & Loitering / Pacing Rule | ✅ Complete | `python scripts/run_phase21.py` |
| 22 | Spatial Motion Heatmap Analytics & Curfew Escalation | ✅ Complete | `python scripts/run_phase22.py` |
| 23 | Directional Tripwires (IN/OUT & Wrong-Way) + SHA-256 Custody Vault | ✅ Complete | `python scripts/run_phase23.py` |
| 24 | Incident SLA Escalation & Emergency Evacuation Muster Command | ✅ Complete | `python scripts/run_phase24.py` |
| 25 | RAG-Based Interactive Search Engine & Cited Operator Guide | ✅ Complete | `python scripts/run_phase25.py` |


