# Architecture

```
          +-----------+     +------------+     +----------+     +---------+
 /proc -> | collectors| --> |  snapshot  | --> |  checks  | --> | report  |
 statvfs  +-----------+     +------------+     +----------+     +---------+
                                  ^                  ^                |
                                  |                  |                v
                               cli.py  <----- config.py (JSON)   text / JSON / log
```

| Module | Responsibility |
|--------|----------------|
| `collectors.py` | Parse `/proc/stat`, `meminfo`, `loadavg`, `uptime`, `net/dev`; `statvfs` for disks. Pure functions, each accepts `proc_root`. |
| `snapshot.py` | Combine collectors into one immutable `Snapshot` dataclass. |
| `checks.py` | `Thresholds`, `Status` (values are exit codes), `evaluate()` and `overall_status()`. |
| `config.py` | Strict JSON loader: unknown keys, wrong types and inverted thresholds are rejected. |
| `report.py` | Text (optionally colored) and JSON rendering. |
| `cli.py` | `argparse` front-end; maps results to exit codes. |

## Design decisions

- **No runtime dependencies.** Everything comes from `/proc` and the standard library, so the tool
  installs anywhere Python 3.8+ runs.
- **Testability.** Every `/proc` reader takes a `proc_root`, so unit tests build a fake tree in a
  temporary directory. The Bash script honours `PROC_ROOT` and `CPU_COUNT` for the same reason.
- **Nagios exit codes.** `0` OK, `1` WARNING, `2` CRITICAL, `3` UNKNOWN. Usage errors also return
  `3` (argparse's default of `2` would be mistaken for CRITICAL).
- **CPU usage is a delta**, sampled twice over `--interval` seconds, as a single `/proc/stat` read
  only gives totals since boot.
- **Disk percentage matches `df`**: `used / (used + available)`, ignoring root-reserved blocks.
- **Load is normalised per core** so one threshold works on any machine.
