"""Command line interface for healthmon.

Exit codes follow the Nagios plugin convention so the tool can be used from
cron, systemd, or any monitoring agent:

    0 OK        1 WARNING        2 CRITICAL        3 UNKNOWN / usage error
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from dataclasses import replace
from typing import List, Optional

from . import __version__
from .checks import CheckResult, Status, ThresholdError, Thresholds, evaluate, overall_status
from .collectors import DEFAULT_PROC_ROOT, CollectorError
from .config import ConfigError, load_thresholds
from .report import render_json, render_text
from .snapshot import Snapshot, collect_snapshot

EXIT_UNKNOWN = 3

_THRESHOLD_HELP = {
    "cpu": "CPU usage percent",
    "mem": "memory usage percent",
    "swap": "swap usage percent",
    "disk": "disk usage percent",
    "load": "1-minute load average per CPU core",
}


class _Parser(argparse.ArgumentParser):
    """ArgumentParser that exits with 3 (UNKNOWN) on usage errors, not 2 (CRITICAL)."""

    def error(self, message: str) -> None:  # type: ignore[override]
        self.print_usage(sys.stderr)
        self.exit(EXIT_UNKNOWN, f"{self.prog}: error: {message}\n")


def _add_collect_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--path", action="append", metavar="DIR",
                        help="filesystem path to check (repeatable, default: /)")
    parser.add_argument("--interval", type=float, default=1.0, metavar="SEC",
                        help="CPU sampling window in seconds (default: 1.0)")
    parser.add_argument("--json", action="store_true", help="emit JSON instead of text")
    parser.add_argument("--no-color", action="store_true", help="disable ANSI colors")
    parser.add_argument("--proc-root", default=DEFAULT_PROC_ROOT, help=argparse.SUPPRESS)


def _add_threshold_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--config", metavar="FILE", help="JSON file with threshold overrides")
    parser.add_argument("--log-file", metavar="FILE",
                        help="append one JSON line per check to FILE")
    for prefix, description in _THRESHOLD_HELP.items():
        for level in ("warn", "crit"):
            parser.add_argument(f"--{prefix}-{level}", type=float, default=None,
                                metavar="N", help=f"{level} threshold for {description}")


def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog="healthmon",
        description="Linux system health monitor (CPU, memory, swap, disk, load).",
        epilog="Exit codes: 0=OK 1=WARNING 2=CRITICAL 3=UNKNOWN/usage error.",
    )
    parser.add_argument("--version", action="version", version=f"healthmon {__version__}")
    sub = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    check = sub.add_parser("check", help="run health checks against thresholds")
    _add_collect_args(check)
    _add_threshold_args(check)
    check.set_defaults(func=_cmd_check)

    snap = sub.add_parser("snapshot", help="print current metrics without evaluating them")
    _add_collect_args(snap)
    snap.set_defaults(func=_cmd_snapshot)

    watch = sub.add_parser("watch", help="run checks repeatedly")
    _add_collect_args(watch)
    _add_threshold_args(watch)
    watch.add_argument("--every", type=float, default=5.0, metavar="SEC",
                       help="seconds between checks (default: 5)")
    watch.add_argument("--count", type=int, default=0, metavar="N",
                       help="number of checks to run, 0 = forever (default: 0)")
    watch.set_defaults(func=_cmd_watch)
    return parser


def _resolve_thresholds(args: argparse.Namespace) -> Thresholds:
    thresholds = load_thresholds(args.config) if args.config else Thresholds()
    overrides = {
        name: getattr(args, name)
        for name in Thresholds.field_names()
        if getattr(args, name, None) is not None
    }
    try:
        return replace(thresholds, **overrides).validate()
    except ThresholdError as exc:
        raise ConfigError(str(exc)) from exc


def _collect(args: argparse.Namespace) -> Snapshot:
    if args.interval < 0:
        raise ConfigError("--interval must not be negative")
    return collect_snapshot(args.path, args.interval, args.proc_root)


def _use_color(args: argparse.Namespace) -> bool:
    return sys.stdout.isatty() and not args.no_color and "NO_COLOR" not in os.environ


def _append_log(path: str, snapshot: Snapshot, results: List[CheckResult]) -> None:
    try:
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(render_json(snapshot, results, indent=None) + "\n")
    except OSError as exc:
        raise ConfigError(f"cannot write log file {path}: {exc.strerror or exc}") from exc


def _run_check(args: argparse.Namespace, thresholds: Thresholds) -> Status:
    snapshot = _collect(args)
    results = evaluate(snapshot, thresholds)
    if args.json:
        print(render_json(snapshot, results))
    else:
        print(render_text(snapshot, results, color=_use_color(args)))
    if args.log_file:
        _append_log(args.log_file, snapshot, results)
    return overall_status(results)


def _cmd_check(args: argparse.Namespace) -> int:
    return int(_run_check(args, _resolve_thresholds(args)))


def _cmd_snapshot(args: argparse.Namespace) -> int:
    snapshot = _collect(args)
    print(render_json(snapshot) if args.json else render_text(snapshot))
    return 0


def _cmd_watch(args: argparse.Namespace) -> int:
    if args.every < 0 or args.count < 0:
        raise ConfigError("--every and --count must not be negative")
    thresholds = _resolve_thresholds(args)
    worst = Status.OK
    runs = 0
    try:
        while True:
            worst = max(worst, _run_check(args, thresholds))
            runs += 1
            if args.count and runs >= args.count:
                break
            print()
            time.sleep(args.every)
    except KeyboardInterrupt:
        pass
    return int(worst)


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (CollectorError, ConfigError) as exc:
        print(f"healthmon: error: {exc}", file=sys.stderr)
        return EXIT_UNKNOWN
    except BrokenPipeError:  # e.g. `healthmon snapshot | head`
        try:  # silence the interpreter's flush error at shutdown
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        except (OSError, ValueError):
            pass
        return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
