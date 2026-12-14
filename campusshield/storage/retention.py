"""Dekhbal.ai — Storage Lifecycle & Data Retention Manager (Phase 20)

Privacy Policy 2 (Minimum Data Retention):
  - Raw uploaded video: configurable hours (default 72h)
  - Incident clips & snapshots: configurable days (default 90d)
  - Soft disk quota enforcement (oldest non-protected files evicted first)
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from loguru import logger

from campusshield.config.settings import settings


@dataclass
class _DiskItem:
    path: Path
    category: str
    size_bytes: int
    mtime: float
    age_seconds: float


class RetentionManager:
    """ভিডিও ক্লিপ, স্ন্যাপশট ও আপলোড করা ফাইলের ডিস্ক লাইফসাইকেল ম্যানেজার"""

    def __init__(
        self,
        clips_dir: Path | str | None = None,
        snapshots_dir: Path | str | None = None,
        uploads_dir: Path | str | None = None,
        db_path: Path | str | None = None,
    ):
        self.clips_dir = Path(clips_dir or settings.clip.clips_dir)
        self.snapshots_dir = Path(snapshots_dir or settings.clip.snapshots_dir)
        self.uploads_dir = Path(uploads_dir or (settings.output_dir / "uploads"))
        self.db_path = Path(db_path or (settings.output_dir.parent / "campusshield.db"))

        self.auto_cleanup_enabled = settings.retention.auto_cleanup_enabled
        self.clips_max_age_days = settings.retention.clips_max_age_days
        self.snapshots_max_age_days = settings.retention.snapshots_max_age_days
        self.uploads_max_age_hours = settings.retention.uploads_max_age_hours
        self.max_storage_mb = settings.retention.max_storage_mb

    def _scan_dir(self, directory: Path, category: str, now: float) -> list[_DiskItem]:
        if not directory.exists() or not directory.is_dir():
            return []
        items: list[_DiskItem] = []
        for entry in directory.iterdir():
            if entry.is_file():
                try:
                    st = entry.stat()
                    items.append(
                        _DiskItem(
                            path=entry,
                            category=category,
                            size_bytes=st.st_size,
                            mtime=st.st_mtime,
                            age_seconds=max(0.0, now - st.st_mtime),
                        )
                    )
                except OSError:
                    pass
        return items

    def update_policy(
        self,
        auto_cleanup_enabled: bool | None = None,
        clips_max_age_days: int | None = None,
        snapshots_max_age_days: int | None = None,
        uploads_max_age_hours: int | None = None,
        max_storage_mb: float | None = None,
    ) -> dict[str, Any]:
        if auto_cleanup_enabled is not None:
            self.auto_cleanup_enabled = bool(auto_cleanup_enabled)
        if clips_max_age_days is not None and clips_max_age_days >= 1:
            self.clips_max_age_days = int(clips_max_age_days)
        if snapshots_max_age_days is not None and snapshots_max_age_days >= 1:
            self.snapshots_max_age_days = int(snapshots_max_age_days)
        if uploads_max_age_hours is not None and uploads_max_age_hours >= 1:
            self.uploads_max_age_hours = int(uploads_max_age_hours)
        if max_storage_mb is not None and max_storage_mb >= 10.0:
            self.max_storage_mb = float(max_storage_mb)
        logger.info(
            f"RetentionPolicy আপডেট: clips={self.clips_max_age_days}d, "
            f"uploads={self.uploads_max_age_hours}h, quota={self.max_storage_mb}MB"
        )
        return self.get_storage_status()

    def get_storage_status(self) -> dict[str, Any]:
        now = time.time()
        clips = self._scan_dir(self.clips_dir, "clips", now)
        snaps = self._scan_dir(self.snapshots_dir, "snapshots", now)
        uploads = self._scan_dir(self.uploads_dir, "uploads", now)

        def _summarize(items: list[_DiskItem]) -> dict[str, Any]:
            total_bytes = sum(i.size_bytes for i in items)
            oldest_hours = round(max((i.age_seconds for i in items), default=0.0) / 3600.0, 2)
            return {
                "file_count": len(items),
                "size_mb": round(total_bytes / (1024 * 1024), 3),
                "oldest_hours": oldest_hours,
            }

        db_mb = round(self.db_path.stat().st_size / (1024 * 1024), 3) if self.db_path.exists() else 0.0
        total_media_bytes = sum(i.size_bytes for i in clips + snaps + uploads)
        total_media_mb = round(total_media_bytes / (1024 * 1024), 3)
        quota_pct = round((total_media_mb / max(self.max_storage_mb, 1.0)) * 100.0, 1)

        return {
            "policy": {
                "auto_cleanup_enabled": self.auto_cleanup_enabled,
                "clips_max_age_days": self.clips_max_age_days,
                "snapshots_max_age_days": self.snapshots_max_age_days,
                "uploads_max_age_hours": self.uploads_max_age_hours,
                "max_storage_mb": self.max_storage_mb,
            },
            "usage": {
                "total_media_mb": total_media_mb,
                "database_mb": db_mb,
                "quota_used_pct": quota_pct,
                "clips": _summarize(clips),
                "snapshots": _summarize(snaps),
                "uploads": _summarize(uploads),
            },
            "timestamp": now,
        }

    def run_cleanup(
        self,
        dry_run: bool = False,
        protected_filenames: set[str] | None = None,
    ) -> dict[str, Any]:
        """বয়স-সীমা ও ডিস্ক কোটা অনুযায়ী পুরনো ফাইল পরিষ্কার করো (বা dry-run প্রিভিউ দাও)।"""
        now = time.time()
        protected = protected_filenames or set()
        clips = self._scan_dir(self.clips_dir, "clips", now)
        snaps = self._scan_dir(self.snapshots_dir, "snapshots", now)
        uploads = self._scan_dir(self.uploads_dir, "uploads", now)

        age_limits = {
            "clips": self.clips_max_age_days * 86400.0,
            "snapshots": self.snapshots_max_age_days * 86400.0,
            "uploads": self.uploads_max_age_hours * 3600.0,
        }

        to_delete: list[_DiskItem] = []
        remaining: list[_DiskItem] = []

        for item in clips + snaps + uploads:
            if item.path.name in protected:
                remaining.append(item)
                continue
            if item.age_seconds > age_limits[item.category]:
                to_delete.append(item)
            else:
                remaining.append(item)

        # ডিস্ক কোটা পরীক্ষা: এখনো সীমার বেশি থাকলে সবচেয়ে পুরনো ফাইল আগে সরাও (uploads অগ্রাধিকার)
        quota_bytes = int(self.max_storage_mb * 1024 * 1024)
        remaining_bytes = sum(i.size_bytes for i in remaining)
        if remaining_bytes > quota_bytes:
            # uploads আগে, তারপর সবচেয়ে পুরনো mtime
            remaining.sort(key=lambda x: (0 if x.category == "uploads" else 1, x.mtime))
            for item in remaining:
                if remaining_bytes <= quota_bytes:
                    break
                to_delete.append(item)
                remaining_bytes -= item.size_bytes

        deleted_files: list[dict[str, Any]] = []
        bytes_freed = 0
        for item in to_delete:
            if not dry_run:
                try:
                    item.path.unlink(missing_ok=True)
                except OSError as exc:
                    logger.warning(f"Failed deleting retention file {item.path}: {exc}")
                    continue
            bytes_freed += item.size_bytes
            deleted_files.append({
                "name": item.path.name,
                "category": item.category,
                "size_kb": round(item.size_bytes / 1024.0, 2),
                "age_hours": round(item.age_seconds / 3600.0, 2),
            })

        if deleted_files and not dry_run:
            logger.info(
                f"🧹 Retention cleanup: {len(deleted_files)}টি ফাইল অপসারণ, "
                f"{round(bytes_freed / (1024 * 1024), 2)} MB মুক্ত হয়েছে"
            )

        return {
            "dry_run": dry_run,
            "files_deleted": len(deleted_files),
            "bytes_freed": bytes_freed,
            "mb_freed": round(bytes_freed / (1024 * 1024), 3),
            "deleted_files": deleted_files[:50],
            "storage_after": self.get_storage_status(),
        }
