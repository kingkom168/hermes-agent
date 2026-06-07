from pathlib import Path

from agent.workflows.dailyreport import (
    DailyreportWorkflowConfig,
    collect_status,
    dry_run_text,
    dry_run_today,
)


def write_csv(path: Path, lines: list[str]) -> None:
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_collect_status_counts_pending_photos(tmp_path):
    root = tmp_path / "dailyreport"
    photo = root / "photo"
    photo.mkdir(parents=True)
    (root / "runs").mkdir()
    (photo / "a.jpg").write_bytes(b"\xff\xd8\xff")
    (photo / "b.jpg").write_bytes(b"\xff\xd8\xff")
    write_csv(root / "processed_photo_manifest.csv", [
        '"照片文件名","处理状态","设备记录时间","照片角色","铭牌照片文件名"',
        '"a.jpg","已处理","2026-06-07 10:00","铭牌","a.jpg"',
    ])
    write_csv(root / "device_daily_records.csv", [
        "设备巡检登记表",
        '"序号","记录时间","地点","设备名称","设备型号","设备编号","设备生产日期","铭牌照片文件名"',
    ])

    config = DailyreportWorkflowConfig(root=root)
    status = collect_status(config)

    assert status["photo_count"] == 2
    assert status["manifest_count"] == 1
    assert status["pending_photo_files"] == ["b.jpg"]


def test_dry_run_today_reports_only_pending_photos(tmp_path):
    root = tmp_path / "dailyreport"
    photo = root / "photo"
    photo.mkdir(parents=True)
    (root / "runs").mkdir()
    (photo / "new.jpg").write_bytes(b"\xff\xd8\xff")
    write_csv(root / "processed_photo_manifest.csv", [
        '"照片文件名","处理状态","设备记录时间","照片角色","铭牌照片文件名"',
    ])
    write_csv(root / "processed_text_manifest.csv", [
        '"来源文件","文本哈希","处理状态"',
    ])
    write_csv(root / "device_daily_records.csv", [
        "设备巡检登记表",
        '"序号","记录时间","地点","设备名称","设备型号","设备编号","设备生产日期","铭牌照片文件名"',
    ])

    report = dry_run_today(DailyreportWorkflowConfig(root=root))

    assert report["photo"]["would_run"] is True
    assert report["photo"]["pending_count"] == 1
    assert report["text"]["would_run"] is False


def test_dry_run_text_ignores_processed_text_by_hash(tmp_path):
    root = tmp_path / "dailyreport"
    inbox = root / "inbox" / "weixin"
    inbox.mkdir(parents=True)
    (root / "runs").mkdir()
    processed = inbox / "processed.txt"
    pending_dir = inbox / "2026-06-07"
    pending_dir.mkdir()
    pending = pending_dir / "pending.txt"
    processed.write_text("已处理文字", encoding="utf-8")
    pending.write_text("新文字", encoding="utf-8")

    import hashlib

    processed_hash = hashlib.sha256("已处理文字".encode("utf-8")).hexdigest()
    write_csv(root / "processed_text_manifest.csv", [
        '"来源文件","文本哈希","处理状态"',
        f'"processed.txt","{processed_hash}","已处理"',
    ])
    write_csv(root / "processed_photo_manifest.csv", [
        '"照片文件名","处理状态","设备记录时间","照片角色","铭牌照片文件名"',
    ])
    write_csv(root / "device_daily_records.csv", [
        "设备巡检登记表",
        '"序号","记录时间","地点","设备名称","设备型号","设备编号","设备生产日期","铭牌照片文件名"',
    ])

    report = dry_run_text(DailyreportWorkflowConfig(root=root))

    assert report["would_run"] is True
    assert report["pending_count"] == 1
    assert report["pending_files"] == ["2026-06-07/pending.txt"]
