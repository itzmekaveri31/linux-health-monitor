import json

import pytest

from healthmon.config import ConfigError, load_thresholds


def write(tmp_path, content):
    path = tmp_path / "cfg.json"
    path.write_text(content if isinstance(content, str) else json.dumps(content))
    return str(path)


def test_valid_config(tmp_path):
    t = load_thresholds(write(tmp_path, {"thresholds": {"cpu_warn": 50, "cpu_crit": 70}}))
    assert (t.cpu_warn, t.cpu_crit, t.mem_warn) == (50.0, 70.0, 80.0)


def test_empty_object_gives_defaults(tmp_path):
    assert load_thresholds(write(tmp_path, {})).cpu_warn == 80.0


def test_missing_file(tmp_path):
    with pytest.raises(ConfigError):
        load_thresholds(str(tmp_path / "nope.json"))


def test_invalid_json(tmp_path):
    with pytest.raises(ConfigError, match="invalid JSON"):
        load_thresholds(write(tmp_path, "{not json"))


def test_top_level_not_object(tmp_path):
    with pytest.raises(ConfigError):
        load_thresholds(write(tmp_path, [1, 2]))


def test_thresholds_not_object(tmp_path):
    with pytest.raises(ConfigError):
        load_thresholds(write(tmp_path, {"thresholds": 5}))


def test_unknown_key(tmp_path):
    with pytest.raises(ConfigError, match="unknown"):
        load_thresholds(write(tmp_path, {"thresholds": {"gpu_warn": 1}}))


@pytest.mark.parametrize("bad", ["50", True, None])
def test_non_numeric_value(tmp_path, bad):
    with pytest.raises(ConfigError, match="must be a number"):
        load_thresholds(write(tmp_path, {"thresholds": {"cpu_warn": bad}}))


def test_inverted_values(tmp_path):
    with pytest.raises(ConfigError):
        load_thresholds(write(tmp_path, {"thresholds": {"cpu_warn": 90, "cpu_crit": 10}}))


def test_example_config_is_valid():
    from pathlib import Path
    example = Path(__file__).resolve().parents[1] / "config" / "healthmon.example.json"
    assert load_thresholds(str(example)).validate()
