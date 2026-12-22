"""Low-level metric collectors.

Everything is read from ``/proc`` and ``os.statvfs`` so the package has no
third-party runtime dependencies.  Every collector that touches ``/proc``
accepts a ``proc_root`` argument, which makes the code easy to test against
a fake filesystem tree.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional, Union

PathLike = Union[str, "os.PathLike[str]"]
DEFAULT_PROC_ROOT = "/proc"


class CollectorError(RuntimeError):
    """Raised when a metric cannot be read or parsed."""


def _read_text(path: Path) -> str:
    try:
        return path.read_text()
    except OSError as exc:
        raise CollectorError(f"cannot read {path}: {exc.strerror or exc}") from exc


# --------------------------------------------------------------------------
# CPU
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class CpuTimes:
    """Aggregate CPU jiffies from the first line of ``/proc/stat``."""

    user: int = 0
    nice: int = 0
    system: int = 0
    idle: int = 0
    iowait: int = 0
    irq: int = 0
    softirq: int = 0
    steal: int = 0

    @property
    def total(self) -> int:
        return (
            self.user + self.nice + self.system + self.idle
            + self.iowait + self.irq + self.softirq + self.steal
        )

    @property
    def idle_total(self) -> int:
        return self.idle + self.iowait


def read_cpu_times(proc_root: PathLike = DEFAULT_PROC_ROOT) -> CpuTimes:
    text = _read_text(Path(proc_root) / "stat")
    for line in text.splitlines():
        if line.startswith("cpu "):
            try:
                values = [int(v) for v in line.split()[1:9]]
            except ValueError as exc:
                raise CollectorError(f"malformed cpu line in {proc_root}/stat") from exc
            values += [0] * (8 - len(values))
            return CpuTimes(*values)
    raise CollectorError(f"no aggregate cpu line found in {proc_root}/stat")


def cpu_usage_percent(before: CpuTimes, after: CpuTimes) -> float:
    """CPU busy percentage between two samples (0.0 - 100.0)."""
    total_delta = after.total - before.total
    if total_delta <= 0:
        return 0.0
    idle_delta = after.idle_total - before.idle_total
    busy = (total_delta - idle_delta) / total_delta * 100.0
    return round(max(0.0, min(100.0, busy)), 1)


def sample_cpu_usage(
    interval: float = 1.0,
    proc_root: PathLike = DEFAULT_PROC_ROOT,
    sleep: Callable[[float], None] = time.sleep,
) -> float:
    """Measure CPU usage over ``interval`` seconds."""
    before = read_cpu_times(proc_root)
    if interval > 0:
        sleep(interval)
    after = read_cpu_times(proc_root)
    return cpu_usage_percent(before, after)


# --------------------------------------------------------------------------
# Memory
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class MemoryInfo:
    total_bytes: int
    available_bytes: int
    used_bytes: int
    percent_used: float
    swap_total_bytes: int
    swap_used_bytes: int
    swap_percent_used: float


def _parse_meminfo(text: str) -> Dict[str, int]:
    fields: Dict[str, int] = {}
    for line in text.splitlines():
        if ":" not in line:
            continue
        key, _, rest = line.partition(":")
        parts = rest.split()
        if not parts:
            continue
        try:
            value = int(parts[0])
        except ValueError:
            continue
        if len(parts) > 1 and parts[1].lower() == "kb":
            value *= 1024
        fields[key.strip()] = value
    return fields


def _percent(part: float, whole: float) -> float:
    return round(part / whole * 100.0, 1) if whole > 0 else 0.0


def memory_info(proc_root: PathLike = DEFAULT_PROC_ROOT) -> MemoryInfo:
    fields = _parse_meminfo(_read_text(Path(proc_root) / "meminfo"))
    try:
        total = fields["MemTotal"]
    except KeyError as exc:
        raise CollectorError(f"MemTotal missing in {proc_root}/meminfo") from exc

    if "MemAvailable" in fields:
        available = fields["MemAvailable"]
    else:  # kernels older than 3.14
        available = (
            fields.get("MemFree", 0) + fields.get("Buffers", 0) + fields.get("Cached", 0)
        )
    available = min(available, total)
    used = total - available

    swap_total = fields.get("SwapTotal", 0)
    swap_used = max(swap_total - fields.get("SwapFree", 0), 0)

    return MemoryInfo(
        total_bytes=total,
        available_bytes=available,
        used_bytes=used,
        percent_used=_percent(used, total),
        swap_total_bytes=swap_total,
        swap_used_bytes=swap_used,
        swap_percent_used=_percent(swap_used, swap_total),
    )


# --------------------------------------------------------------------------
# Disk
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class DiskUsage:
    path: str
    total_bytes: int
    used_bytes: int
    free_bytes: int
    percent_used: float


def disk_usage(path: PathLike = "/") -> DiskUsage:
    """Disk usage for the filesystem containing ``path`` (matches ``df``)."""
    try:
        st = os.statvfs(path)
    except OSError as exc:
        raise CollectorError(f"cannot stat filesystem for {path}: {exc.strerror or exc}") from exc
    total = st.f_blocks * st.f_frsize
    used = (st.f_blocks - st.f_bfree) * st.f_frsize
    free = st.f_bavail * st.f_frsize
    # df computes the percentage against used + available to exclude reserved blocks.
    return DiskUsage(
        path=str(path),
        total_bytes=total,
        used_bytes=used,
        free_bytes=free,
        percent_used=_percent(used, used + free),
    )


# --------------------------------------------------------------------------
# Load average
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class LoadInfo:
    load1: float
    load5: float
    load15: float
    cpu_count: int
    load1_per_cpu: float


def load_info(
    proc_root: PathLike = DEFAULT_PROC_ROOT, cpu_count: Optional[int] = None
) -> LoadInfo:
    text = _read_text(Path(proc_root) / "loadavg")
    try:
        l1, l5, l15 = (float(v) for v in text.split()[:3])
    except ValueError as exc:
        raise CollectorError(f"malformed {proc_root}/loadavg") from exc
    cpus = cpu_count or os.cpu_count() or 1
    return LoadInfo(l1, l5, l15, cpus, round(l1 / cpus, 2))


# --------------------------------------------------------------------------
# Uptime, processes, network
# --------------------------------------------------------------------------
def uptime_seconds(proc_root: PathLike = DEFAULT_PROC_ROOT) -> float:
    text = _read_text(Path(proc_root) / "uptime")
    try:
        return float(text.split()[0])
    except (ValueError, IndexError) as exc:
        raise CollectorError(f"malformed {proc_root}/uptime") from exc


def process_count(proc_root: PathLike = DEFAULT_PROC_ROOT) -> int:
    try:
        return sum(1 for entry in os.listdir(proc_root) if entry.isdigit())
    except OSError as exc:
        raise CollectorError(f"cannot list {proc_root}: {exc.strerror or exc}") from exc


@dataclass(frozen=True)
class NetworkInterface:
    name: str
    rx_bytes: int
    tx_bytes: int
    rx_errors: int
    tx_errors: int


def network_interfaces(proc_root: PathLike = DEFAULT_PROC_ROOT) -> List[NetworkInterface]:
    text = _read_text(Path(proc_root) / "net" / "dev")
    interfaces: List[NetworkInterface] = []
    for line in text.splitlines()[2:]:  # first two lines are headers
        name, sep, rest = line.partition(":")
        if not sep:
            continue
        fields = rest.split()
        if len(fields) < 11:
            continue
        try:
            interfaces.append(
                NetworkInterface(
                    name=name.strip(),
                    rx_bytes=int(fields[0]),
                    rx_errors=int(fields[2]),
                    tx_bytes=int(fields[8]),
                    tx_errors=int(fields[10]),
                )
            )
        except ValueError:
            continue
    return interfaces
