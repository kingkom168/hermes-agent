from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class DailyreportWorkflowConfig:
    root: Path
    photo_dir: str = "photo"
    runs_dir: str = "runs"
    device_records_csv: str = "device_daily_records.csv"
    photo_manifest_csv: str = "processed_photo_manifest.csv"
    text_manifest_csv: str = "processed_text_manifest.csv"


def _read_manifest_names(path: Path) -> set[str]:
    if not path.exists():
        return set()
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        return {
            row.get("照片文件名", "").strip()
            for row in reader
            if row.get("照片文件名", "").strip()
        }


def _photo_files(photo_dir: Path) -> list[str]:
    if not photo_dir.exists():
        return []
    allowed = {".jpg", ".jpeg", ".png", ".webp"}
    return sorted(
        item.name
        for item in photo_dir.iterdir()
        if item.is_file() and item.suffix.lower() in allowed
    )


def collect_status(config: DailyreportWorkflowConfig) -> dict[str, object]:
    root = Path(config.root)
    photo_files = _photo_files(root / config.photo_dir)
    manifest_names = _read_manifest_names(root / config.photo_manifest_csv)
    pending = [name for name in photo_files if name not in manifest_names]

    return {
        "root": str(root),
        "photo_count": len(photo_files),
        "manifest_count": len(manifest_names),
        "pending_photo_files": pending,
        "pending_photo_count": len(pending),
        "device_records_exists": (root / config.device_records_csv).exists(),
        "photo_manifest_exists": (root / config.photo_manifest_csv).exists(),
        "text_manifest_exists": (root / config.text_manifest_csv).exists(),
    }


def dry_run_photos(config: DailyreportWorkflowConfig) -> dict[str, object]:
    status = collect_status(config)
    pending_count = int(status["pending_photo_count"])
    return {
        "workflow_id": "dailyreport.photo-record",
        "would_run": pending_count > 0,
        "pending_count": pending_count,
        "pending_files": status["pending_photo_files"],
    }


def _read_processed_text_hashes(path: Path) -> set[str]:
    if not path.exists():
        return set()
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        return {
            row.get("文本哈希", "").strip()
            for row in reader
            if row.get("文本哈希", "").strip()
        }


def _text_hash(path: Path) -> str:
    import hashlib

    return hashlib.sha256(path.read_bytes()).hexdigest()


def dry_run_text(config: DailyreportWorkflowConfig) -> dict[str, object]:
    root = Path(config.root)
    inbox_text_dir = root / "inbox" / "weixin"
    processed_hashes = _read_processed_text_hashes(root / config.text_manifest_csv)
    pending_files: list[str] = []
    if inbox_text_dir.exists():
        for path in sorted(inbox_text_dir.rglob("*.txt")):
            if path.is_file() and _text_hash(path) not in processed_hashes:
                pending_files.append(path.relative_to(inbox_text_dir).as_posix())
    return {
        "workflow_id": "dailyreport.text-log",
        "would_run": len(pending_files) > 0,
        "pending_count": len(pending_files),
        "pending_files": pending_files,
    }


def dry_run_today(config: DailyreportWorkflowConfig) -> dict[str, object]:
    return {
        "photo": dry_run_photos(config),
        "text": dry_run_text(config),
    }
