"""Collect every metric into a single immutable snapshot."""

from __future__ import annotations

import socket
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Sequence

from . import collectors
from .collectors import (
    DiskUsage,
    LoadInfo,
    MemoryInfo,
    NetworkInterface,
    PathLike,
)


@dataclass(frozen=True)
class Snapshot:
    hostname: str
    timestamp: str
    uptime_seconds: float
    cpu_percent: float
    memory: MemoryInfo
    load: LoadInfo
    disks: List[DiskUsage]
    network: List[NetworkInterface]
    process_count: int

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def collect_snapshot(
    paths: Optional[Sequence[str]] = None,
    cpu_interval: float = 1.0,
    proc_root: PathLike = collectors.DEFAULT_PROC_ROOT,
    sleep: Callable[[float], None] = time.sleep,
) -> Snapshot:
    """Gather all metrics.  Raises ``CollectorError`` if any source is unreadable."""
    disk_paths = list(paths) if paths else ["/"]
    cpu = collectors.sample_cpu_usage(cpu_interval, proc_root, sleep)
    return Snapshot(
        hostname=socket.gethostname(),
        timestamp=datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        uptime_seconds=collectors.uptime_seconds(proc_root),
        cpu_percent=cpu,
        memory=collectors.memory_info(proc_root),
        load=collectors.load_info(proc_root),
        disks=[collectors.disk_usage(p) for p in disk_paths],
        network=collectors.network_interfaces(proc_root),
        process_count=collectors.process_count(proc_root),
    )
