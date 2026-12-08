from datetime import timedelta

import pytest

from app.fsrs_settings import DEFAULTS, clean_settings, make_scheduler, parse_steps


# parse_steps ---------------------------------------------------------------

def test_parse_steps_reads_minutes_and_hours():
    assert parse_steps("1m 10m 2h") == [
        timedelta(minutes=1),
        timedelta(minutes=10),
        timedelta(hours=2),
    ]


def test_parse_steps_is_case_insensitive():
    assert parse_steps("5M") == [timedelta(minutes=5)]


def test_parse_steps_allows_no_steps():
    assert parse_steps("") == []
    assert parse_steps(None) == []


@pytest.mark.parametrize("text", ["10", "m", "ten minutes", "5s", "1.5m", "-3m"])
def test_parse_steps_rejects_bad_format(text):
    with pytest.raises(ValueError, match="Bad step"):
        parse_steps(text)


@pytest.mark.parametrize("text", ["0m", "1d", "24h"])
def test_parse_steps_rejects_steps_outside_one_minute_to_one_day(text):
    with pytest.raises(ValueError, match="at least 1m and under 1 day"):
        parse_steps(text)


def test_parse_steps_must_go_from_shortest_to_longest():
    with pytest.raises(ValueError, match="shortest to longest"):
        parse_steps("10m 1m")


# clean_settings ------------------------------------------------------------

def test_clean_settings_fills_in_defaults():
    assert clean_settings({}) == DEFAULTS


def test_clean_settings_keeps_valid_overrides():
    cleaned = clean_settings({"desired_retention": "0.8", "maximum_interval": "100"})
    assert cleaned["desired_retention"] == 0.8
    assert cleaned["maximum_interval"] == 100


def test_clean_settings_ignores_unknown_keys():
    assert "colour" not in clean_settings({"colour": "red"})


def test_clean_settings_turns_fuzzing_into_a_bool():
    assert clean_settings({"enable_fuzzing": 0})["enable_fuzzing"] is False
    assert clean_settings({"enable_fuzzing": 1})["enable_fuzzing"] is True


@pytest.mark.parametrize("retention", [0.7, 0.97])
def test_retention_limits_are_allowed(retention):
    assert clean_settings({"desired_retention": retention})["desired_retention"] == retention


@pytest.mark.parametrize("retention", [0.69, 0.98, 0, 1])
def test_retention_outside_limits_is_rejected(retention):
    with pytest.raises(ValueError, match="Retention"):
        clean_settings({"desired_retention": retention})


@pytest.mark.parametrize("days", [1, 36500])
def test_max_interval_limits_are_allowed(days):
    assert clean_settings({"maximum_interval": days})["maximum_interval"] == days


@pytest.mark.parametrize("days", [0, -5, 36501])
def test_max_interval_outside_limits_is_rejected(days):
    with pytest.raises(ValueError, match="Max interval"):
        clean_settings({"maximum_interval": days})


def test_bad_learning_steps_are_rejected():
    with pytest.raises(ValueError):
        clean_settings({"learning_steps": "abc"})


def test_bad_relearning_steps_are_rejected():
    with pytest.raises(ValueError):
        clean_settings({"relearning_steps": "10m 1m"})


def test_non_numeric_retention_is_rejected():
    with pytest.raises(ValueError):
        clean_settings({"desired_retention": "high"})


# make_scheduler ------------------------------------------------------------

def test_default_scheduler_uses_the_default_settings():
    scheduler = make_scheduler()
    assert scheduler.desired_retention == DEFAULTS["desired_retention"]
    assert scheduler.maximum_interval == DEFAULTS["maximum_interval"]


def test_scheduler_uses_custom_settings():
    scheduler = make_scheduler({"desired_retention": 0.8, "maximum_interval": 30})
    assert scheduler.desired_retention == 0.8
    assert scheduler.maximum_interval == 30


def test_same_settings_reuse_one_scheduler():
    assert make_scheduler({"desired_retention": 0.85}) is make_scheduler({"desired_retention": 0.85})
