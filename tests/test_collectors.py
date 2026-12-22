import pytest

from healthmon import collectors as c
from conftest import write_stat


def test_read_cpu_times(fake_proc):
    times = c.read_cpu_times(fake_proc)
    assert (times.user, times.system, times.idle) == (100, 50, 850)
    assert times.total == 1000


def test_cpu_usage_percent():
    before = c.CpuTimes(user=100, idle=900)
    after = c.CpuTimes(user=200, idle=1000)
    assert c.cpu_usage_percent(before, after) == 50.0


def test_cpu_usage_no_delta_is_zero():
    t = c.CpuTimes(user=1, idle=1)
    assert c.cpu_usage_percent(t, t) == 0.0


def test_sample_cpu_usage_uses_two_samples(fake_proc):
    def fake_sleep(_seconds):
        write_stat(fake_proc, user=300, system=50, idle=1650)

    # delta: total 1000, idle 800 -> 20% busy
    assert c.sample_cpu_usage(1.0, fake_proc, sleep=fake_sleep) == 20.0


def test_cpu_missing_file(tmp_path):
    with pytest.raises(c.CollectorError):
        c.read_cpu_times(tmp_path)


def test_cpu_missing_aggregate_line(tmp_path):
    (tmp_path / "stat").write_text("intr 1 2 3\n")
    with pytest.raises(c.CollectorError):
        c.read_cpu_times(tmp_path)


def test_cpu_malformed(tmp_path):
    (tmp_path / "stat").write_text("cpu  a b c d\n")
    with pytest.raises(c.CollectorError):
        c.read_cpu_times(tmp_path)


def test_memory_info(fake_proc):
    mem = c.memory_info(fake_proc)
    assert mem.total_bytes == 16000000 * 1024
    assert mem.percent_used == 50.0
    assert mem.swap_percent_used == 25.0


def test_memory_fallback_without_memavailable(tmp_path):
    (tmp_path / "meminfo").write_text(
        "MemTotal: 1000 kB\nMemFree: 100 kB\nBuffers: 100 kB\nCached: 300 kB\n"
    )
    mem = c.memory_info(tmp_path)
    assert mem.percent_used == 50.0
    assert mem.swap_total_bytes == 0 and mem.swap_percent_used == 0.0


def test_memory_missing_total(tmp_path):
    (tmp_path / "meminfo").write_text("MemFree: 1 kB\n")
    with pytest.raises(c.CollectorError):
        c.memory_info(tmp_path)


def test_disk_usage_real_path(tmp_path):
    d = c.disk_usage(tmp_path)
    assert d.total_bytes > 0
    assert 0.0 <= d.percent_used <= 100.0


def test_disk_usage_missing_path():
    with pytest.raises(c.CollectorError):
        c.disk_usage("/definitely/not/here")


def test_load_info(fake_proc):
    load = c.load_info(fake_proc, cpu_count=2)
    assert (load.load1, load.load5, load.load15) == (0.1, 0.2, 0.3)
    assert load.load1_per_cpu == 0.05


def test_load_malformed(tmp_path):
    (tmp_path / "loadavg").write_text("x y z\n")
    with pytest.raises(c.CollectorError):
        c.load_info(tmp_path)


def test_uptime(fake_proc):
    assert c.uptime_seconds(fake_proc) == pytest.approx(93784.12)


def test_uptime_malformed(tmp_path):
    (tmp_path / "uptime").write_text("\n")
    with pytest.raises(c.CollectorError):
        c.uptime_seconds(tmp_path)


def test_process_count_counts_only_numeric_dirs(fake_proc):
    assert c.process_count(fake_proc) == 3


def test_process_count_missing_root(tmp_path):
    with pytest.raises(c.CollectorError):
        c.process_count(tmp_path / "nope")


def test_network_interfaces(fake_proc):
    nics = {n.name: n for n in c.network_interfaces(fake_proc)}
    assert set(nics) == {"lo", "eth0"}
    assert nics["eth0"].rx_bytes == 5000000
    assert nics["eth0"].tx_bytes == 2500000
    assert (nics["eth0"].rx_errors, nics["eth0"].tx_errors) == (2, 1)
