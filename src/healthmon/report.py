"""Render snapshots and check results as text or JSON."""

from __future__ import annotations

import json
from typing import List, Optional

from .checks import CheckResult, Status, overall_status
from .snapshot import Snapshot

_COLORS = {Status.OK: "\033[32m", Status.WARNING: "\033[33m", Status.CRITICAL: "\033[31m"}
_RESET = "\033[0m"


def human_bytes(value: float) -> str:
    size = float(value)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if size < 1024 or unit == "TiB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TiB"  # pragma: no cover


def format_duration(seconds: float) -> str:
    total = int(seconds)
    days, rem = divmod(total, 86400)
    hours, rem = divmod(rem, 3600)
    minutes = rem // 60
    parts = []
    if days:
        parts.append(f"{days}d")
    if days or hours:
        parts.append(f"{hours}h")
    parts.append(f"{minutes}m")
    return " ".join(parts)


def _badge(status: Status, color: bool) -> str:
    text = f"[{status.label:<8}]"
    return f"{_COLORS[status]}{text}{_RESET}" if color else text


def render_text(
    snapshot: Snapshot, results: Optional[List[CheckResult]] = None, color: bool = False
) -> str:
    lines = [
        f"Host:      {snapshot.hostname}",
        f"Time:      {snapshot.timestamp}",
        f"Uptime:    {format_duration(snapshot.uptime_seconds)}",
        f"Processes: {snapshot.process_count}",
    ]
    if results is not None:
        lines.append(f"Overall:   {_badge(overall_status(results), color)}")
        lines.append("")
        lines.extend(f"{_badge(r.status, color)} {r.message}" for r in results)
    else:
        mem = snapshot.memory
        lines.append("")
        lines.append(f"CPU usage:    {snapshot.cpu_percent:g}%")
        lines.append(
            f"Memory:       {mem.percent_used:g}% "
            f"({human_bytes(mem.used_bytes)} of {human_bytes(mem.total_bytes)})"
        )
        if mem.swap_total_bytes:
            lines.append(
                f"Swap:         {mem.swap_percent_used:g}% "
                f"({human_bytes(mem.swap_used_bytes)} of {human_bytes(mem.swap_total_bytes)})"
            )
        load = snapshot.load
        lines.append(
            f"Load average: {load.load1:g} {load.load5:g} {load.load15:g} "
            f"({load.cpu_count} cores)"
        )
        for disk in snapshot.disks:
            lines.append(
                f"Disk {disk.path}: {disk.percent_used:g}% "
                f"({human_bytes(disk.used_bytes)} of {human_bytes(disk.total_bytes)})"
            )
    if snapshot.network:
        lines.append("")
        lines.append("Network:")
        for nic in snapshot.network:
            lines.append(
                f"  {nic.name:<12} rx {human_bytes(nic.rx_bytes):>10}  "
                f"tx {human_bytes(nic.tx_bytes):>10}  "
                f"errors rx/tx {nic.rx_errors}/{nic.tx_errors}"
            )
    return "\n".join(lines)


def render_json(
    snapshot: Snapshot,
    results: Optional[List[CheckResult]] = None,
    indent: Optional[int] = 2,
) -> str:
    payload = {"snapshot": snapshot.to_dict()}
    if results is not None:
        payload["overall"] = overall_status(results).label
        payload["results"] = [r.to_dict() for r in results]
    return json.dumps(payload, indent=indent, sort_keys=False)
