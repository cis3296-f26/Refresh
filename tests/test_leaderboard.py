from datetime import date, datetime

import pytest
from sqlalchemy import insert

from app.db import cards, decks, make_engine, metadata, review_logs, study_days, users
from app.friend_storage import accept_request, send_request
from app.leaderboard import cards_studied_for, leaderboard

TODAY = date(2026, 12, 3)


@pytest.fixture
def conn():
    engine = make_engine("sqlite:///:memory:")
    metadata.create_all(engine)
    with engine.begin() as connection:
        yield connection


def add_user(conn, username):
    return conn.execute(
        insert(users).values(username=username, password_hash="x", joined=datetime(2026, 11, 5))
    ).inserted_primary_key[0]


def make_friends(conn, a, b, b_name):
    send_request(conn, a, b_name)
    accept_request(conn, b, a)


def study(conn, user_id, *days):
    for day in days:
        conn.execute(insert(study_days).values(user_id=user_id, day=day))


def review(conn, user_id, times):
    deck_id = conn.execute(
        insert(decks).values(user_id=user_id, name="Bio")
    ).inserted_primary_key[0]
    card_id = conn.execute(
        insert(cards).values(deck_id=deck_id, position=0, question="q", answer="a")
    ).inserted_primary_key[0]
    for _ in range(times):
        conn.execute(
            insert(review_logs).values(card_id=card_id, rating=3, reviewed_at=datetime(2026, 12, 3), log="{}")
        )


def test_cards_studied_counts_reviews(conn):
    alice, bob = add_user(conn, "alice"), add_user(conn, "bob")
    review(conn, alice, 3)
    assert cards_studied_for(conn, [alice, bob]) == {alice: 3, bob: 0}


def test_leaderboard_just_me(conn):
    alice = add_user(conn, "alice")
    board = leaderboard(conn, alice, TODAY)
    assert [p["username"] for p in board] == ["alice"]
    assert board[0]["is_me"] and board[0]["rank"] == 1


def test_leaderboard_ranks_by_streak_then_cards(conn):
    alice, bob, cara = (add_user(conn, n) for n in ("alice", "bob", "cara"))

    make_friends(conn, alice, bob, "bob")
    make_friends(conn, alice, cara, "cara")
    study(conn, bob, date(2026, 12, 2), date(2026, 12, 3))
    study(conn, cara, date(2026, 12, 3))
    study(conn, alice, date(2026, 12, 3))
    review(conn, alice, 5)
    board = leaderboard(conn, alice, TODAY)
    assert [(p["username"], p["streak"], p["cards"]) for p in board] == [
        ("bob", 2, 0), ("alice", 1, 5), ("cara", 1, 0),
    ]


def test_leaderboard_hides_non_friends(conn):
    alice, bob = add_user(conn, "alice"), add_user(conn, "bob")
    send_request(conn, alice, "bob")  # pending, not accepted
    assert [p["username"] for p in leaderboard(conn, alice, TODAY)] == ["alice"]
