"""Threshold evaluation: turn a snapshot into OK / WARNING / CRITICAL results."""

from __future__ import annotations

from dataclasses import dataclass, fields
from enum import IntEnum
from typing import Any, Dict, List

from .snapshot import Snapshot


class Status(IntEnum):
    """Values double as process exit codes (Nagios convention)."""

    OK = 0
    WARNING = 1
    CRITICAL = 2

    @property
    def label(self) -> str:
        return self.name


class ThresholdError(ValueError):
    """Raised for invalid threshold values."""


@dataclass(frozen=True)
class Thresholds:
    cpu_warn: float = 80.0
    cpu_crit: float = 95.0
    mem_warn: float = 80.0
    mem_crit: float = 95.0
    swap_warn: float = 50.0
    swap_crit: float = 80.0
    disk_warn: float = 80.0
    disk_crit: float = 90.0
    load_warn: float = 1.0  # 1-minute load average per CPU core
    load_crit: float = 2.0

    def validate(self) -> "Thresholds":
        for prefix in ("cpu", "mem", "swap", "disk", "load"):
            warn = getattr(self, f"{prefix}_warn")
            crit = getattr(self, f"{prefix}_crit")
            if warn < 0 or crit < 0:
                raise ThresholdError(f"{prefix}: thresholds must not be negative")
            if prefix != "load" and (warn > 100 or crit > 100):
                raise ThresholdError(f"{prefix}: percentage thresholds must be <= 100")
            if warn > crit:
                raise ThresholdError(
                    f"{prefix}: warning threshold ({warn:g}) must not exceed "
                    f"critical threshold ({crit:g})"
                )
        return self

    @classmethod
    def field_names(cls) -> List[str]:
        return [f.name for f in fields(cls)]


@dataclass(frozen=True)
class CheckResult:
    name: str
    status: Status
    value: float
    unit: str
    message: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "status": self.status.label,
            "value": self.value,
            "unit": self.unit,
            "message": self.message,
        }


def grade(value: float, warn: float, crit: float) -> Status:
    """Return the status for ``value``; thresholds are inclusive (>=)."""
    if value >= crit:
        return Status.CRITICAL
    if value >= warn:
        return Status.WARNING
    return Status.OK


def _result(name: str, label: str, value: float, unit: str, warn: float, crit: float) -> CheckResult:
    status = grade(value, warn, crit)
    message = f"{label} {value:g}{unit} (warn >= {warn:g}, crit >= {crit:g})"
    return CheckResult(name, status, value, unit, message)


def evaluate(snapshot: Snapshot, thresholds: Thresholds) -> List[CheckResult]:
    results = [
        _result("cpu", "CPU usage", snapshot.cpu_percent, "%", thresholds.cpu_warn, thresholds.cpu_crit),
        _result("memory", "Memory usage", snapshot.memory.percent_used, "%", thresholds.mem_warn, thresholds.mem_crit),
    ]
    if snapshot.memory.swap_total_bytes > 0:
        results.append(
            _result("swap", "Swap usage", snapshot.memory.swap_percent_used, "%", thresholds.swap_warn, thresholds.swap_crit)
        )
    results.append(
        _result("load", "Load per core", snapshot.load.load1_per_cpu, "", thresholds.load_warn, thresholds.load_crit)
    )
    for disk in snapshot.disks:
        results.append(
            _result(f"disk:{disk.path}", f"Disk {disk.path}", disk.percent_used, "%", thresholds.disk_warn, thresholds.disk_crit)
        )
    return results


def overall_status(results: List[CheckResult]) -> Status:
    return max((r.status for r in results), default=Status.OK)
