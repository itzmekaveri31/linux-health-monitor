import pytest

from healthmon.checks import (
    Status, ThresholdError, Thresholds, evaluate, grade, overall_status,
)
from healthmon.collectors import DiskUsage, LoadInfo, MemoryInfo
from healthmon.snapshot import Snapshot


def make_snapshot(cpu=10.0, mem=20.0, swap_total=0, swap_pct=0.0, load=0.1, disk=30.0):
    return Snapshot(
        hostname="h", timestamp="t", uptime_seconds=1.0, cpu_percent=cpu,
        memory=MemoryInfo(100, 80, 20, mem, swap_total, 0, swap_pct),
        load=LoadInfo(load, load, load, 1, load),
        disks=[DiskUsage("/", 100, 30, 70, disk)],
        network=[], process_count=1,
    )


@pytest.mark.parametrize(
    "value, expected",
    [(79.9, Status.OK), (80, Status.WARNING), (94.9, Status.WARNING),
     (95, Status.CRITICAL), (100, Status.CRITICAL)],
)
def test_grade_boundaries(value, expected):
    assert grade(value, 80, 95) == expected


def test_status_values_are_exit_codes():
    assert [int(s) for s in Status] == [0, 1, 2]


def test_all_ok():
    results = evaluate(make_snapshot(), Thresholds())
    assert overall_status(results) == Status.OK
    assert {r.name for r in results} == {"cpu", "memory", "load", "disk:/"}


def test_swap_only_checked_when_present():
    results = evaluate(make_snapshot(swap_total=100, swap_pct=90.0), Thresholds())
    swap = next(r for r in results if r.name == "swap")
    assert swap.status == Status.CRITICAL


def test_overall_is_worst():
    results = evaluate(make_snapshot(cpu=85.0, disk=95.0), Thresholds())
    assert overall_status(results) == Status.CRITICAL


def test_overall_empty():
    assert overall_status([]) == Status.OK


def test_result_to_dict():
    result = evaluate(make_snapshot(), Thresholds())[0].to_dict()
    assert result["status"] == "OK" and result["name"] == "cpu"


@pytest.mark.parametrize(
    "kwargs",
    [{"cpu_warn": 96}, {"mem_warn": -1}, {"disk_crit": 101}, {"load_warn": 3.0}],
)
def test_invalid_thresholds(kwargs):
    with pytest.raises(ThresholdError):
        Thresholds(**kwargs).validate()


def test_defaults_are_valid():
    assert Thresholds().validate() == Thresholds()
