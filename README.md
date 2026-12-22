# Linux Health Monitor

![Python](https://img.shields.io/badge/python-3.8%2B-blue)
![Platform](https://img.shields.io/badge/platform-linux-lightgrey)
![License](https://img.shields.io/badge/license-MIT-green)

A small, dependency-free toolkit that reports Linux system health and returns
monitoring-friendly exit codes. It ships with:

- **`healthmon`** - a Python CLI (CPU, memory, swap, disk, load, uptime, processes, network)
- **`scripts/health_check.sh`** - a standalone Bash check for minimal hosts
- **Automated tests** - 75 pytest tests (about 96% coverage) and a Bash test suite
- **Deployment examples** - systemd timer and cron
- **GitHub Actions CI** - Python 3.8-3.12, ShellCheck, Bash tests

## Quick start

```bash
git clone https://github.com/itzmekaveri31/linux-health-monitor.git
cd linux-health-monitor
./scripts/install.sh
source .venv/bin/activate

healthmon check
```

Requires Linux and Python 3.8+. There are no runtime dependencies.

## Usage

```bash
healthmon check                     # evaluate against thresholds
healthmon check --json              # machine-readable output
healthmon check --path / --path /var --disk-warn 70 --disk-crit 85
healthmon check --config config/healthmon.example.json
healthmon check --log-file /tmp/health.jsonl   # append a JSON line per run
healthmon snapshot                  # raw metrics, no evaluation
healthmon watch --every 5 --count 3 # repeat checks
python -m healthmon check           # without installing the entry point
```

### Sample output

```text
Host:      web-01
Time:      2026-12-22T14:58:21+00:00
Uptime:    1m
Processes: 58
Overall:   [OK      ]

[OK      ] CPU usage 0% (warn >= 80, crit >= 95)
[OK      ] Memory usage 7.5% (warn >= 80, crit >= 95)
[OK      ] Load per core 0 (warn >= 1, crit >= 2)
[OK      ] Disk / 39% (warn >= 80, crit >= 90)

Network:
  lo           rx        0 B  tx        0 B  errors rx/tx 0/0
  eth0         rx    4.3 MiB  tx   44.7 KiB  errors rx/tx 0/0
```

### Exit codes

| Code | Meaning |
|------|---------|
| 0 | OK |
| 1 | WARNING |
| 2 | CRITICAL |
| 3 | UNKNOWN (unreadable data, bad config, usage error) |

### Thresholds

Thresholds are inclusive (`>=`). Precedence: built-in defaults, then `--config`, then CLI flags.

| Metric | Warn | Crit | Flags |
|--------|------|------|-------|
| CPU usage % | 80 | 95 | `--cpu-warn/--cpu-crit` |
| Memory usage % | 80 | 95 | `--mem-warn/--mem-crit` |
| Swap usage % (only if swap exists) | 50 | 80 | `--swap-warn/--swap-crit` |
| Disk usage % (per `--path`) | 80 | 90 | `--disk-warn/--disk-crit` |
| 1-min load per core | 1.0 | 2.0 | `--load-warn/--load-crit` |

## Bash health check

```bash
./scripts/health_check.sh
./scripts/health_check.sh --disk-path /var --mem-warn 70 --quiet
echo $?
```

Checks disk, memory and load per core using only `df`, `awk` and `/proc`, with the same exit codes.

## Scheduling

systemd:

```bash
sudo cp deploy/healthmon.service deploy/healthmon.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now healthmon.timer
```

Cron: see [`deploy/crontab.example`](deploy/crontab.example). Edit the `ExecStart` path in the
service file if `healthmon` is installed elsewhere.

## Testing

```bash
./scripts/run_tests.sh        # pytest + Bash tests (+ ShellCheck if installed)
# or individually
python3 -m pytest
bash tests/shell/test_health_check.sh
```

Tests run against a fake `/proc` tree, so results are deterministic on any machine.
A smoke test also exercises the real `/proc`.

## Project structure

```text
linux-health-monitor/
├── src/healthmon/        # Python package (collectors, snapshot, checks, config, report, cli)
├── scripts/              # health_check.sh, install.sh, run_tests.sh
├── tests/                # pytest suite
│   └── shell/            # Bash test suite
├── config/               # example JSON configuration
├── deploy/               # systemd unit/timer, crontab example
├── docs/ARCHITECTURE.md  # design notes
└── .github/workflows/    # CI
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for design decisions.

## License

MIT - see [LICENSE](LICENSE).
