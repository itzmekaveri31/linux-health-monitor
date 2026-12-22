#!/usr/bin/env bash
#
# health_check.sh - lightweight Linux health check with no Python dependency.
#
# Checks disk usage, memory usage and per-core load average against
# configurable thresholds.  Exit codes follow the Nagios convention:
#   0 OK, 1 WARNING, 2 CRITICAL, 3 UNKNOWN / usage error.
#
# Environment (mainly for testing):
#   PROC_ROOT   path to the proc filesystem (default: /proc)
#   CPU_COUNT   override detected CPU core count

set -euo pipefail

readonly VERSION="1.0.0"
readonly PROG="${0##*/}"

PROC_ROOT="${PROC_ROOT:-/proc}"
DISK_PATH="/"
DISK_WARN=80
DISK_CRIT=90
MEM_WARN=80
MEM_CRIT=95
LOAD_WARN=1.0
LOAD_CRIT=2.0
QUIET=0

usage() {
  cat <<USAGE
Usage: ${PROG} [options]

Options:
  --disk-path DIR     filesystem to check (default: /)
  --disk-warn N       disk usage warning percent   (default: ${DISK_WARN})
  --disk-crit N       disk usage critical percent  (default: ${DISK_CRIT})
  --mem-warn N        memory usage warning percent  (default: ${MEM_WARN})
  --mem-crit N        memory usage critical percent (default: ${MEM_CRIT})
  --load-warn N       1-min load per core, warning  (default: ${LOAD_WARN})
  --load-crit N       1-min load per core, critical (default: ${LOAD_CRIT})
  -q, --quiet         print only the overall status line
  -h, --help          show this help and exit
  -V, --version       show version and exit

Exit codes: 0=OK 1=WARNING 2=CRITICAL 3=UNKNOWN/usage error.
USAGE
}

die() {
  echo "${PROG}: error: $*" >&2
  exit 3
}

is_number() {
  [[ "$1" =~ ^[0-9]+([.][0-9]+)?$ ]]
}

require_value() {
  [[ $# -ge 2 ]] || die "option $1 requires a value"
  is_number "$2" || die "option $1 expects a non-negative number, got '$2'"
}

# grade VALUE WARN CRIT -> prints 0, 1 or 2
grade() {
  awk -v v="$1" -v w="$2" -v c="$3" \
    'BEGIN { if (v + 0 >= c + 0) print 2; else if (v + 0 >= w + 0) print 1; else print 0 }'
}

label() {
  case "$1" in
    0) echo "OK" ;;
    1) echo "WARNING" ;;
    *) echo "CRITICAL" ;;
  esac
}

disk_percent() {
  [[ -d "$DISK_PATH" ]] || die "disk path not found: ${DISK_PATH}"
  local pct
  pct="$(df -P "$DISK_PATH" 2>/dev/null | awk 'NR == 2 { gsub("%", "", $5); print $5 }')"
  is_number "${pct:-}" || die "could not determine disk usage for ${DISK_PATH}"
  echo "$pct"
}

mem_percent() {
  local meminfo="${PROC_ROOT}/meminfo"
  [[ -r "$meminfo" ]] || die "cannot read ${meminfo}"
  local pct
  pct="$(awk '
    /^MemTotal:/     { total = $2 }
    /^MemAvailable:/ { avail = $2; have = 1 }
    /^MemFree:/      { free = $2 }
    /^Buffers:/      { buf = $2 }
    /^Cached:/       { cache = $2 }
    END {
      if (!have) avail = free + buf + cache
      if (total > 0) printf "%.1f", (total - avail) / total * 100
    }' "$meminfo")"
  is_number "${pct:-}" || die "could not parse ${meminfo}"
  echo "$pct"
}

load_per_core() {
  local loadavg="${PROC_ROOT}/loadavg"
  [[ -r "$loadavg" ]] || die "cannot read ${loadavg}"
  local cores="${CPU_COUNT:-$(nproc 2>/dev/null || echo 1)}"
  is_number "$cores" || die "invalid CPU_COUNT '${cores}'"
  local load
  load="$(awk -v n="$cores" 'NR == 1 && n > 0 { printf "%.2f", $1 / n }' "$loadavg")"
  is_number "${load:-}" || die "could not parse ${loadavg}"
  echo "$load"
}

parse_args() {
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --disk-path) [[ $# -ge 2 ]] || die "option $1 requires a value"; DISK_PATH="$2"; shift 2 ;;
      --disk-warn) require_value "$@"; DISK_WARN="$2"; shift 2 ;;
      --disk-crit) require_value "$@"; DISK_CRIT="$2"; shift 2 ;;
      --mem-warn)  require_value "$@"; MEM_WARN="$2"; shift 2 ;;
      --mem-crit)  require_value "$@"; MEM_CRIT="$2"; shift 2 ;;
      --load-warn) require_value "$@"; LOAD_WARN="$2"; shift 2 ;;
      --load-crit) require_value "$@"; LOAD_CRIT="$2"; shift 2 ;;
      -q|--quiet)  QUIET=1; shift ;;
      -h|--help)   usage; exit 0 ;;
      -V|--version) echo "${PROG} ${VERSION}"; exit 0 ;;
      *) usage >&2; die "unknown option: $1" ;;
    esac
  done
}

check_threshold_order() {
  local name="$1" warn="$2" crit="$3"
  awk -v w="$warn" -v c="$crit" 'BEGIN { exit !(w + 0 <= c + 0) }' ||
    die "${name}: warning threshold (${warn}) must not exceed critical (${crit})"
}

main() {
  parse_args "$@"
  check_threshold_order disk "$DISK_WARN" "$DISK_CRIT"
  check_threshold_order mem "$MEM_WARN" "$MEM_CRIT"
  check_threshold_order load "$LOAD_WARN" "$LOAD_CRIT"

  local disk mem load
  disk="$(disk_percent)"
  mem="$(mem_percent)"
  load="$(load_per_core)"

  local s_disk s_mem s_load overall
  s_disk="$(grade "$disk" "$DISK_WARN" "$DISK_CRIT")"
  s_mem="$(grade "$mem" "$MEM_WARN" "$MEM_CRIT")"
  s_load="$(grade "$load" "$LOAD_WARN" "$LOAD_CRIT")"

  overall=$s_disk
  (( s_mem > overall )) && overall=$s_mem
  (( s_load > overall )) && overall=$s_load

  echo "Overall: $(label "$overall")"
  if (( QUIET == 0 )); then
    printf '[%-8s] Disk %s: %s%% (warn >= %s, crit >= %s)\n' \
      "$(label "$s_disk")" "$DISK_PATH" "$disk" "$DISK_WARN" "$DISK_CRIT"
    printf '[%-8s] Memory: %s%% (warn >= %s, crit >= %s)\n' \
      "$(label "$s_mem")" "$mem" "$MEM_WARN" "$MEM_CRIT"
    printf '[%-8s] Load per core: %s (warn >= %s, crit >= %s)\n' \
      "$(label "$s_load")" "$load" "$LOAD_WARN" "$LOAD_CRIT"
  fi
  exit "$overall"
}

main "$@"
