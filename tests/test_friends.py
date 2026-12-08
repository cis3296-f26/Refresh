from datetime import date

import pytest
from sqlalchemy import func, insert, select

from app.db import friendships, make_engine, metadata, study_days, users
from app.friend_storage import (
    REQUEST_SENT,
    accept_request,
    list_friends,
    list_incoming,
    remove_friendship,
    send_request,
    study_days_for,
)


@pytest.fixture
def conn():
    engine = make_engine("sqlite:///:memory:")
    metadata.create_all(engine)
    with engine.begin() as connection:
        yield connection


def add_user(conn, username):
    return conn.execute(
        insert(users).values(username=username, password_hash="x", joined=date(2026, 11, 5))
    ).inserted_primary_key[0]


def count_rows(conn):
    return conn.execute(select(func.count()).select_from(friendships)).scalar()


def make_friends(conn, a, b):
    send_request(conn, a, conn.execute(select(users.c.username).where(users.c.id == b)).scalar())
    accept_request(conn, b, a)


def test_send_request_creates_pending_row(conn):
    alice, bob = add_user(conn, "alice"), add_user(conn, "bob")
    assert send_request(conn, alice, "bob") == (True, REQUEST_SENT)
    row = conn.execute(select(friendships)).one()
    assert (row.requester_id, row.addressee_id, row.status) == (alice, bob, "pending")


def test_cannot_add_yourself(conn):
    alice = add_user(conn, "alice")
    ok, _ = send_request(conn, alice, "alice")
    assert ok is False
    assert count_rows(conn) == 0


def test_username_search_ignores_case(conn):
    alice, bob = add_user(conn, "alice"), add_user(conn, "bob")
    assert send_request(conn, alice, "  BoB ") == (True, REQUEST_SENT)
    row = conn.execute(select(friendships)).one()
    assert (row.requester_id, row.addressee_id) == (alice, bob)


def test_cannot_add_yourself_with_different_case(conn):
    alice = add_user(conn, "alice")
    assert send_request(conn, alice, "ALICE") == (False, "You can't add yourself")
    assert count_rows(conn) == 0


def test_blank_username_rejected(conn):
    alice = add_user(conn, "alice")
    ok, _ = send_request(conn, alice, "   ")
    assert ok is False
    assert count_rows(conn) == 0


def test_unknown_username_is_rejected_and_saves_nothing(conn):
    alice = add_user(conn, "alice")
    assert send_request(conn, alice, "nobody") == (False, "No user with that username exists")
    assert count_rows(conn) == 0


def test_duplicate_request_rejected(conn):
    alice, bob = add_user(conn, "alice"), add_user(conn, "bob")
    send_request(conn, alice, "bob")
    ok, _ = send_request(conn, alice, "bob")
    assert ok is False
    assert count_rows(conn) == 1


def test_requesting_someone_who_requested_you_makes_you_friends(conn):
    alice, bob = add_user(conn, "alice"), add_user(conn, "bob")
    send_request(conn, alice, "bob")
    ok, _ = send_request(conn, bob, "alice")
    assert ok is True
    assert count_rows(conn) == 1
    assert [f["username"] for f in list_friends(conn, alice)] == ["bob"]


def test_request_to_existing_friend_rejected(conn):
    alice, bob = add_user(conn, "alice"), add_user(conn, "bob")
    make_friends(conn, alice, bob)
    ok, _ = send_request(conn, alice, "bob")
    assert ok is False
    assert count_rows(conn) == 1


def test_accept_makes_both_users_friends(conn):
    alice, bob = add_user(conn, "alice"), add_user(conn, "bob")
    send_request(conn, alice, "bob")
    assert accept_request(conn, bob, alice) is True
    assert [f["username"] for f in list_friends(conn, alice)] == ["bob"]
    assert [f["username"] for f in list_friends(conn, bob)] == ["alice"]


def test_requester_cannot_accept_their_own_request(conn):
    alice, bob = add_user(conn, "alice"), add_user(conn, "bob")
    send_request(conn, alice, "bob")
    assert accept_request(conn, alice, bob) is False
    assert list_friends(conn, alice) == []


def test_accept_without_request_changes_nothing(conn):
    alice, bob = add_user(conn, "alice"), add_user(conn, "bob")
    assert accept_request(conn, bob, alice) is False


def test_pending_request_is_not_a_friend(conn):
    alice, bob = add_user(conn, "alice"), add_user(conn, "bob")
    send_request(conn, alice, "bob")
    assert list_friends(conn, alice) == []
    assert list_friends(conn, bob) == []


def test_list_incoming_only_for_the_person_asked(conn):
    alice, bob = add_user(conn, "alice"), add_user(conn, "bob")
    send_request(conn, alice, "bob")
    assert [p["username"] for p in list_incoming(conn, bob)] == ["alice"]
    assert list_incoming(conn, alice) == []


def test_accepted_request_leaves_incoming_list(conn):
    alice, bob = add_user(conn, "alice"), add_user(conn, "bob")
    send_request(conn, alice, "bob")
    accept_request(conn, bob, alice)
    assert list_incoming(conn, bob) == []


def test_decline_removes_request(conn):
    alice, bob = add_user(conn, "alice"), add_user(conn, "bob")
    send_request(conn, alice, "bob")
    remove_friendship(conn, bob, alice)
    assert count_rows(conn) == 0


def test_unfriend_works_from_either_side(conn):
    alice, bob = add_user(conn, "alice"), add_user(conn, "bob")
    make_friends(conn, alice, bob)
    remove_friendship(conn, bob, alice)
    assert list_friends(conn, alice) == []
    assert list_friends(conn, bob) == []


def test_remove_only_affects_that_pair(conn):
    alice, bob, cara = (add_user(conn, n) for n in ("alice", "bob", "cara"))
    make_friends(conn, alice, bob)
    make_friends(conn, alice, cara)
    remove_friendship(conn, alice, bob)
    assert [f["username"] for f in list_friends(conn, alice)] == ["cara"]


def test_friends_sorted_by_username(conn):
    alice = add_user(conn, "alice")
    for name in ("zed", "bob", "mia"):
        make_friends(conn, alice, add_user(conn, name))
    assert [f["username"] for f in list_friends(conn, alice)] == ["bob", "mia", "zed"]


def test_deleting_a_user_deletes_their_friendships(conn):
    alice, bob = add_user(conn, "alice"), add_user(conn, "bob")
    make_friends(conn, alice, bob)
    conn.execute(users.delete().where(users.c.id == bob))
    assert count_rows(conn) == 0


def test_study_days_for_groups_days_by_user(conn):
    alice, bob, cara = (add_user(conn, n) for n in ("alice", "bob", "cara"))
    conn.execute(insert(study_days).values(user_id=alice, day=date(2026, 11, 1)))
    conn.execute(insert(study_days).values(user_id=alice, day=date(2026, 11, 2)))
    conn.execute(insert(study_days).values(user_id=bob, day=date(2026, 11, 3)))
    days = study_days_for(conn, [alice, bob, cara])
    assert days == {
        alice: {date(2026, 11, 1), date(2026, 11, 2)},
        bob: {date(2026, 11, 3)},
        cara: set(),
    }


def test_study_days_for_no_users(conn):
    assert study_days_for(conn, []) == {}
