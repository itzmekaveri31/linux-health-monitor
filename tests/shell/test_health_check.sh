#!/usr/bin/env bash
# Tests for scripts/health_check.sh using a fake /proc tree.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SCRIPT="${ROOT}/scripts/health_check.sh"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

PASS=0
FAIL=0

make_proc() { # make_proc MEM_TOTAL_KB MEM_AVAIL_KB LOAD1
  mkdir -p "${TMP}/proc"
  cat >"${TMP}/proc/meminfo" <<MEM
MemTotal:       $1 kB
MemFree:        1000 kB
MemAvailable:   $2 kB
Buffers:        0 kB
Cached:         0 kB
MEM
  echo "$3 0.50 0.25 1/100 1234" >"${TMP}/proc/loadavg"
}

# run_script ARGS... -> sets OUT and RC
run_script() {
  OUT="$(PROC_ROOT="${TMP}/proc" CPU_COUNT="${CPU_COUNT:-2}" bash "$SCRIPT" "$@" 2>&1)"
  RC=$?
}

assert_rc() {
  local name="$1" expected="$2"
  if [[ "$RC" -eq "$expected" ]]; then
    PASS=$((PASS + 1)); echo "ok   - ${name}"
  else
    FAIL=$((FAIL + 1)); echo "FAIL - ${name}: expected exit ${expected}, got ${RC}"; echo "$OUT"
  fi
}

assert_contains() {
  local name="$1" needle="$2"
  if [[ "$OUT" == *"$needle"* ]]; then
    PASS=$((PASS + 1)); echo "ok   - ${name}"
  else
    FAIL=$((FAIL + 1)); echo "FAIL - ${name}: output missing '${needle}'"; echo "$OUT"
  fi
}

# Disk thresholds that can never trigger (percent is at most 100).
NO_DISK=(--disk-warn 101 --disk-crit 102)

make_proc 10000 9000 0.10          # 10% memory, 0.05 load per core
run_script "${NO_DISK[@]}"
assert_rc "healthy host exits 0" 0
assert_contains "healthy host reports OK" "Overall: OK"

run_script "${NO_DISK[@]}" --quiet
assert_rc "quiet mode exits 0" 0
if [[ "$OUT" == "Overall: OK" ]]; then PASS=$((PASS + 1)); echo "ok   - quiet mode prints one line"
else FAIL=$((FAIL + 1)); echo "FAIL - quiet mode printed: $OUT"; fi

make_proc 10000 1500 0.10          # 85% memory
run_script "${NO_DISK[@]}"
assert_rc "memory warning exits 1" 1
assert_contains "memory warning reported" "Overall: WARNING"

make_proc 10000 300 0.10           # 97% memory
run_script "${NO_DISK[@]}"
assert_rc "memory critical exits 2" 2
assert_contains "memory critical reported" "Overall: CRITICAL"

make_proc 10000 9000 3.0           # 1.5 load per core on 2 cores
run_script "${NO_DISK[@]}"
assert_rc "load warning exits 1" 1

make_proc 10000 9000 8.0           # 4.0 load per core
run_script "${NO_DISK[@]}"
assert_rc "load critical exits 2" 2

make_proc 10000 9000 0.10
run_script --disk-warn 0 --disk-crit 0
assert_rc "disk critical exits 2" 2

run_script --disk-path /definitely/not/here
assert_rc "missing disk path exits 3" 3

run_script --mem-warn 90 --mem-crit 50
assert_rc "inverted thresholds exit 3" 3

run_script --mem-warn abc
assert_rc "non-numeric threshold exits 3" 3

run_script --mem-warn
assert_rc "missing option value exits 3" 3

run_script --bogus
assert_rc "unknown option exits 3" 3

run_script --help
assert_rc "--help exits 0" 0
assert_contains "--help shows usage" "Usage:"

run_script --version
assert_rc "--version exits 0" 0
assert_contains "--version prints version" "health_check.sh 1."

rm -f "${TMP}/proc/meminfo"
run_script "${NO_DISK[@]}"
assert_rc "missing meminfo exits 3" 3

echo
echo "Passed: ${PASS}  Failed: ${FAIL}"
[[ "$FAIL" -eq 0 ]]
