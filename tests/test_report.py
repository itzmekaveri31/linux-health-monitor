import json

from healthmon.checks import Thresholds, evaluate
from healthmon.report import format_duration, human_bytes, render_json, render_text
from test_checks import make_snapshot


def test_human_bytes():
    assert human_bytes(512) == "512 B"
    assert human_bytes(2048) == "2.0 KiB"
    assert human_bytes(5 * 1024 ** 3) == "5.0 GiB"
    assert human_bytes(3 * 1024 ** 5) == "3072.0 TiB"


def test_format_duration():
    assert format_duration(59) == "0m"
    assert format_duration(3 * 3600 + 120) == "3h 2m"
    assert format_duration(93784) == "1d 2h 3m"


def test_render_text_with_results():
    snap = make_snapshot(cpu=99.0)
    text = render_text(snap, evaluate(snap, Thresholds()))
    assert "Overall:   [CRITICAL]" in text
    assert "CPU usage 99%" in text


def test_render_text_color():
    snap = make_snapshot()
    assert "\033[32m" in render_text(snap, evaluate(snap, Thresholds()), color=True)


def test_render_text_snapshot_only_includes_swap_and_disks():
    snap = make_snapshot(swap_total=2048, swap_pct=10.0)
    text = render_text(snap)
    assert "Swap:" in text and "Disk /:" in text and "Overall" not in text


def test_render_json_roundtrip():
    snap = make_snapshot()
    data = json.loads(render_json(snap, evaluate(snap, Thresholds())))
    assert data["overall"] == "OK"
    assert data["snapshot"]["hostname"] == "h"
    assert data["results"][0]["name"] == "cpu"


def test_render_json_without_results():
    assert "results" not in json.loads(render_json(make_snapshot()))
