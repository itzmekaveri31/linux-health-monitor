import json

import pytest

import healthmon
from healthmon.cli import main


@pytest.fixture
def run(fake_proc, fixed_disk, capsys):
    def _run(*args, proc=True):
        argv = list(args)
        if proc:
            argv += ["--proc-root", str(fake_proc), "--interval", "0"]
        code = main(argv)
        captured = capsys.readouterr()
        return code, captured.out, captured.err
    return _run


def test_check_ok(run):
    code, out, _ = run("check")
    assert code == 0
    assert "Overall:   [OK" in out


def test_check_warning_and_critical(run):
    assert run("check", "--mem-warn", "50", "--mem-crit", "90")[0] == 1
    assert run("check", "--mem-warn", "10", "--mem-crit", "20")[0] == 2


def test_check_json(run):
    code, out, _ = run("check", "--json")
    data = json.loads(out)
    assert code == 0 and data["overall"] == "OK"


def test_check_config_file(run, tmp_path):
    cfg = tmp_path / "c.json"
    cfg.write_text(json.dumps({"thresholds": {"mem_warn": 10, "mem_crit": 20}}))
    assert run("check", "--config", str(cfg))[0] == 2


def test_cli_flag_overrides_config(run, tmp_path):
    cfg = tmp_path / "c.json"
    cfg.write_text(json.dumps({"thresholds": {"mem_warn": 10, "mem_crit": 20}}))
    code, _, _ = run("check", "--config", str(cfg), "--mem-warn", "60", "--mem-crit", "70")
    assert code == 0


def test_inverted_thresholds_exit_3(run):
    code, _, err = run("check", "--mem-warn", "90", "--mem-crit", "10")
    assert code == 3 and "must not exceed" in err


def test_missing_config_exit_3(run, tmp_path):
    code, _, err = run("check", "--config", str(tmp_path / "x.json"))
    assert code == 3 and "cannot read config" in err


def test_unreadable_proc_exit_3(run, tmp_path):
    code, _, err = run("check", "--proc-root", str(tmp_path / "missing"), "--interval", "0", proc=False)
    assert code == 3 and "error" in err


def test_negative_interval_exit_3(run, fake_proc):
    code, _, _ = run("check", "--proc-root", str(fake_proc), "--interval", "-1", proc=False)
    assert code == 3


def test_log_file_written(run, tmp_path):
    log = tmp_path / "h.jsonl"
    run("check", "--log-file", str(log))
    run("check", "--log-file", str(log))
    lines = log.read_text().splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0])["overall"] == "OK"


def test_log_file_unwritable(run, tmp_path):
    code, _, err = run("check", "--log-file", str(tmp_path / "no" / "dir" / "f"))
    assert code == 3 and "cannot write log file" in err


def test_snapshot_text_and_json(run):
    code, out, _ = run("snapshot")
    assert code == 0 and "Memory:" in out and "eth0" in out
    code, out, _ = run("snapshot", "--json")
    assert json.loads(out)["snapshot"]["process_count"] == 3


def test_watch_runs_count_times(run):
    code, out, _ = run("watch", "--count", "2", "--every", "0", "--json")
    assert code == 0
    assert out.count('"overall"') == 2


def test_watch_returns_worst_status(run):
    code, _, _ = run("watch", "--count", "1", "--mem-warn", "10", "--mem-crit", "20")
    assert code == 2


def test_watch_negative_args(run):
    assert run("watch", "--count", "-1")[0] == 3


def test_usage_error_exits_3(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["check", "--bogus"])
    assert exc.value.code == 3


def test_no_command_exits_3(capsys):
    with pytest.raises(SystemExit) as exc:
        main([])
    assert exc.value.code == 3


def test_version(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert healthmon.__version__ in capsys.readouterr().out


def test_version_matches_pyproject():
    from pathlib import Path
    text = (Path(__file__).resolve().parents[1] / "pyproject.toml").read_text()
    assert f'version = "{healthmon.__version__}"' in text


def test_broken_pipe_is_handled(monkeypatch):
    import healthmon.cli as cli

    def boom(_args):
        raise BrokenPipeError

    original = cli.build_parser

    def patched():
        parser = original()
        parser.set_defaults(func=boom)
        return parser

    monkeypatch.setattr(cli, "build_parser", patched)
    assert cli.main(["snapshot"]) == 0
