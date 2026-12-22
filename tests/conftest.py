"""Shared fixtures: a fake /proc tree."""

from __future__ import annotations

import pytest

from healthmon.collectors import DiskUsage

STAT = "cpu  {user} 0 {system} {idle} {iowait} 0 0 0 0 0\ncpu0 1 1 1 1 0 0 0 0 0 0\n"

MEMINFO = """MemTotal:       16000000 kB
MemFree:         2000000 kB
MemAvailable:    8000000 kB
Buffers:          100000 kB
Cached:          3000000 kB
SwapTotal:       4000000 kB
SwapFree:        3000000 kB
"""

NET_DEV = """Inter-|   Receive                                                |  Transmit
 face |bytes    packets errs drop fifo frame compressed multicast|bytes    packets errs drop fifo colls carrier compressed
    lo:    1000      10    0    0    0     0          0         0     1000      10    0    0    0     0       0          0
  eth0: 5000000    4000    2    0    0     0          0         0  2500000    3000    1    0    0     0       0          0
"""


def write_stat(root, user=100, system=50, idle=850, iowait=0):
    (root / "stat").write_text(STAT.format(user=user, system=system, idle=idle, iowait=iowait))


@pytest.fixture
def fake_proc(tmp_path):
    root = tmp_path / "proc"
    (root / "net").mkdir(parents=True)
    write_stat(root)
    (root / "meminfo").write_text(MEMINFO)
    (root / "loadavg").write_text("0.10 0.20 0.30 1/100 999\n")
    (root / "uptime").write_text("93784.12 180000.00\n")
    (root / "net" / "dev").write_text(NET_DEV)
    for pid in ("1", "42", "1337"):
        (root / pid).mkdir()
    (root / "self").mkdir()
    return root


@pytest.fixture
def fixed_disk(monkeypatch):
    """Make disk usage deterministic (40%) regardless of the host."""
    def fake(path="/"):
        return DiskUsage(str(path), 1000, 400, 600, 40.0)
    monkeypatch.setattr("healthmon.collectors.disk_usage", fake)
