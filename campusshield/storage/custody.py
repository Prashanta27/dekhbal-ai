"""Dekhbal.ai — Cryptographic Evidence Chain-of-Custody Vault (Phase 23)

ইন্সিডেন্ট ভিডিও ক্লিপ (.mp4) ও স্ন্যাপশট (.jpg) সংরক্ষণের সাথে সাথে:
  - প্রতিটি ফাইলের SHA-256 ক্রিপ্টোগ্রাফিক হ্যাশ তৈরি
  - HMAC-SHA256 টেম্পার-এভিডেন্ট সিল দিয়ে লেজারে (custody_ledger.json) সংরক্ষণ
  - অডিট বা আইনি যাচাইয়ের সময় ডিস্কের ফাইল পুনঃপরীক্ষা ('VERIFIED' / 'TAMPERED' / 'MISSING')।
"""

from __future__ import annotations

import hashlib
import hmac
import json
import threading
import time
from pathlib import Path
from typing import Any

from loguru import logger

from campusshield.config.settings import settings


def compute_file_sha256(path: Path) -> str | None:
    if not path.exists() or not path.is_file():
        return None
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class EvidenceCustodyManager:
    """SHA-256 + HMAC ভিত্তিক প্রমাণ অখণ্ডতা ও চেইন-অব-কাস্টডি ম্যানেজার"""

    def __init__(
        self,
        ledger_path: Path | str | None = None,
        secret_key: str | None = None,
        enabled: bool | None = None,
    ):
        self._lock = threading.RLock()
        self.enabled = settings.custody.enabled if enabled is None else bool(enabled)
        self.ledger_path = Path(ledger_path or settings.custody.ledger_path)
        self._secret = (secret_key or settings.security.secret_key).encode("utf-8")
        self._records: dict[str, dict[str, Any]] = {}
        self._load_ledger()

    def _load_ledger(self) -> None:
        if not self.ledger_path.exists():
            return
        try:
            data = json.loads(self.ledger_path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                self._records = data
        except Exception as exc:
            logger.warning(f"Custody ledger লোড সতর্কতা: {exc}")

    def _save_ledger(self) -> None:
        try:
            self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
            self.ledger_path.write_text(
                json.dumps(self._records, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
        except Exception as exc:
            logger.warning(f"Custody ledger সংরক্ষণ ত্রুটি: {exc}")

    def _sign_payload(self, record: dict[str, Any]) -> str:
        canonical = "|".join([
            str(record.get("incident_id", "")),
            str(record.get("camera_id", "")),
            str(record.get("clip_sha256", "")),
            str(record.get("snapshot_sha256", "")),
            str(record.get("sealed_at", "")),
        ])
        return hmac.new(self._secret, canonical.encode("utf-8"), hashlib.sha256).hexdigest()

    def seal_evidence(
        self,
        incident_id: str,
        camera_id: str,
        clip_path: Path | str | None = None,
        snapshot_path: Path | str | None = None,
        event_type: str = "general",
        severity: str = "medium",
    ) -> dict[str, Any]:
        """ক্লিপ ও স্ন্যাপশট ফাইলের SHA-256 + HMAC সিল তৈরি ও সংরক্ষণ করো"""
        cp = Path(clip_path) if clip_path else None
        sp = Path(snapshot_path) if snapshot_path else None
        clip_hash = compute_file_sha256(cp) if cp else None
        snap_hash = compute_file_sha256(sp) if sp else None

        sealed_at = round(time.time(), 3)
        rec: dict[str, Any] = {
            "incident_id": incident_id,
            "camera_id": camera_id,
            "event_type": event_type,
            "severity": severity,
            "clip_path": str(cp) if cp else None,
            "clip_name": cp.name if cp else None,
            "clip_size_bytes": cp.stat().st_size if cp and cp.exists() else 0,
            "clip_sha256": clip_hash or "",
            "snapshot_path": str(sp) if sp else None,
            "snapshot_name": sp.name if sp else None,
            "snapshot_size_bytes": sp.stat().st_size if sp and sp.exists() else 0,
            "snapshot_sha256": snap_hash or "",
            "sealed_at": sealed_at,
        }
        rec["hmac_signature"] = self._sign_payload(rec)

        with self._lock:
            self._records[incident_id] = rec
            self._save_ledger()

        logger.info(
            f"🔐 Evidence Sealed #{incident_id} | "
            f"clip_sha256={rec['clip_sha256'][:12]}... snap_sha256={rec['snapshot_sha256'][:12]}..."
        )
        return dict(rec)

    def verify_evidence(self, incident_id: str) -> dict[str, Any]:
        """ডিস্কের প্রকৃত ফাইল পুনরায় হ্যাশ করে ক্রিপ্টোগ্রাফিক অখণ্ডতা যাচাই করো"""
        with self._lock:
            rec = self._records.get(incident_id)
            if rec is None:
                return {
                    "incident_id": incident_id,
                    "status": "UNSEALED",
                    "verified": False,
                    "hmac_valid": False,
                    "clip_match": None,
                    "snapshot_match": None,
                    "message": "এই ইনসিডেন্টের কোনো সিলকৃত এভিডেন্স লেজারে পাওয়া যায়নি।",
                }
            rec = dict(rec)

        expected_sig = self._sign_payload(rec)
        hmac_valid = hmac.compare_digest(expected_sig, rec.get("hmac_signature", ""))

        clip_match: bool | None = None
        missing_any = False
        if rec.get("clip_sha256"):
            cp = Path(rec["clip_path"]) if rec.get("clip_path") else None
            actual_clip = compute_file_sha256(cp) if cp else None
            if actual_clip is None:
                clip_match = False
                missing_any = True
            else:
                clip_match = hmac.compare_digest(actual_clip, rec["clip_sha256"])

        snap_match: bool | None = None
        if rec.get("snapshot_sha256"):
            sp = Path(rec["snapshot_path"]) if rec.get("snapshot_path") else None
            actual_snap = compute_file_sha256(sp) if sp else None
            if actual_snap is None:
                snap_match = False
                missing_any = True
            else:
                snap_match = hmac.compare_digest(actual_snap, rec["snapshot_sha256"])

        all_files_ok = (clip_match in (True, None)) and (snap_match in (True, None))
        if hmac_valid and all_files_ok and (clip_match is True or snap_match is True):
            status = "VERIFIED"
            verified = True
            msg = "SHA-256 ডাইজেস্ট ও HMAC স্বাক্ষর শতভাগ অক্ষুণ্ণ (No Tampering Detected) ✅"
        elif missing_any and hmac_valid:
            status = "MISSING"
            verified = False
            msg = "সিলকৃত মিডিয়া ফাইল ডিস্ক থেকে অনুপস্থিত বা রিটেনশন ক্লিনআপে অপসারিত ⚠️"
        else:
            status = "TAMPERED"
            verified = False
            msg = "সতর্কতা! ফাইলের SHA-256 বা HMAC স্বাক্ষর মেলেনি — ফাইল পরিবর্তিত হতে পারে 🚨"

        return {
            "incident_id": incident_id,
            "status": status,
            "verified": verified,
            "hmac_valid": hmac_valid,
            "clip_match": clip_match,
            "snapshot_match": snap_match,
            "clip_sha256": rec.get("clip_sha256"),
            "snapshot_sha256": rec.get("snapshot_sha256"),
            "sealed_at": rec.get("sealed_at"),
            "camera_id": rec.get("camera_id"),
            "message": msg,
        }

    def get_ledger(self, limit: int = 50) -> dict[str, Any]:
        with self._lock:
            entries = sorted(
                self._records.values(),
                key=lambda r: r.get("sealed_at", 0.0),
                reverse=True,
            )[:limit]
            return {
                "total_sealed": len(self._records),
                "entries": [dict(e) for e in entries],
            }
