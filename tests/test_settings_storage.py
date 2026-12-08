from datetime import date

import pytest
from sqlalchemy import func, insert, select

from app.db import make_engine, metadata, user_settings, users
from app.fsrs_settings import DEFAULTS, clean_settings
from app.settings_storage import restore_user_settings, save_user_settings


@pytest.fixture
def conn():
    engine = make_engine("sqlite:///:memory:")
    metadata.create_all(engine)
    with engine.begin() as connection:
        yield connection


def add_user(conn, username="alice"):
    return conn.execute(
        insert(users).values(username=username, password_hash="x", joined=date(2026, 11, 5))
    ).inserted_primary_key[0]


def test_user_with_no_saved_settings_gets_the_defaults(conn):
    user_id = add_user(conn)
    settings = {"stale": True}
    restore_user_settings(conn, user_id, settings)
    assert settings == DEFAULTS


def test_saved_settings_are_restored(conn):
    user_id = add_user(conn)
    save_user_settings(conn, user_id, clean_settings({"desired_retention": 0.8, "learning_steps": "2m 20m"}))

    settings = {}
    restore_user_settings(conn, user_id, settings)
    assert settings["desired_retention"] == 0.8
    assert settings["learning_steps"] == "2m 20m"
    assert settings["maximum_interval"] == DEFAULTS["maximum_interval"]


def test_saving_twice_updates_instead_of_adding_a_second_row(conn):
    user_id = add_user(conn)
    save_user_settings(conn, user_id, clean_settings({"desired_retention": 0.8}))
    save_user_settings(conn, user_id, clean_settings({"desired_retention": 0.95}))

    assert conn.execute(select(func.count()).select_from(user_settings)).scalar() == 1
    settings = {}
    restore_user_settings(conn, user_id, settings)
    assert settings["desired_retention"] == 0.95


def test_one_users_settings_do_not_affect_another(conn):
    alice, bob = add_user(conn, "alice"), add_user(conn, "bob")
    save_user_settings(conn, alice, clean_settings({"maximum_interval": 10}))

    settings = {}
    restore_user_settings(conn, bob, settings)
    assert settings["maximum_interval"] == DEFAULTS["maximum_interval"]


def test_restoring_replaces_whatever_was_in_memory(conn):
    alice, bob = add_user(conn, "alice"), add_user(conn, "bob")
    save_user_settings(conn, alice, clean_settings({"maximum_interval": 10}))

    settings = {}
    restore_user_settings(conn, alice, settings)
    restore_user_settings(conn, bob, settings)
    assert settings == DEFAULTS
