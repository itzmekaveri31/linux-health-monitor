"""Smoke tests against the real /proc of the machine running the tests."""

import os
import sys

import pytest

from healthmon.checks import Thresholds, evaluate
from healthmon.snapshot import collect_snapshot

pytestmark = pytest.mark.skipif(
    not sys.platform.startswith("linux") or not os.path.exists("/proc/meminfo"),
    reason="requires a Linux /proc filesystem",
)


def test_real_snapshot_is_sane():
    snap = collect_snapshot(["/"], cpu_interval=0.1)
    assert 0.0 <= snap.cpu_percent <= 100.0
    assert snap.memory.total_bytes > 0
    assert snap.process_count > 0
    assert snap.uptime_seconds > 0
    assert evaluate(snap, Thresholds())
