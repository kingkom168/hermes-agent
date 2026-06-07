from plugins.dailyreport import _format_dry_run, _format_status


def test_format_status_shows_pending_photo_count():
    text = _format_status({
        "root": "F:\\Project\\Learn&practice\\dailyreport",
        "photo_count": 10,
        "manifest_count": 8,
        "pending_photo_count": 2,
        "pending_photo_files": ["a.jpg", "b.jpg"],
        "device_records_exists": True,
        "photo_manifest_exists": True,
    })

    assert "pending photos: 2" in text
    assert "a.jpg" in text
    assert "b.jpg" in text


def test_format_dry_run_shows_child_workflows():
    text = _format_dry_run({
        "photo": {"would_run": True, "pending_count": 1},
        "text": {"would_run": False, "pending_count": 0},
    })

    assert "photo-record: would run" in text
    assert "text-log: nothing pending" in text
