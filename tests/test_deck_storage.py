from datetime import date

import pytest
from fsrs import Rating
from sqlalchemy import func, insert, select

from app.card_schedule import review
from app.card_storage import add_card, delete_card, save_order, save_review, update_card_text
from app.db import cards, decks, make_engine, metadata, progress, review_logs, study_days, users
from app.deck_storage import (
    delete_saved_deck,
    get_all_decks,
    get_deck_data,
    get_saved_decks,
    load_decks,
    restore_user_decks,
    save_deck,
    update_saved_deck,
)
from app.study_storage import restore_study_data, save_progress, save_study_day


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


def make_deck(conn, user_id, name="Bio", questions=("q1", "q2", "q3")):
    deck_cards = [{"question": q, "answer": f"a-{q}"} for q in questions]
    save_deck(conn, user_id, name, deck_cards)
    return deck_cards


def count(conn, table):
    return conn.execute(select(func.count()).select_from(table)).scalar()


# Deck helpers kept in memory -------------------------------------------------

def test_get_deck_data_returns_a_copy_of_the_cards():
    in_memory = {"Bio": [{"question": "q", "answer": "a"}]}
    data = get_deck_data("Bio", in_memory)
    assert data["name"] == "Bio"
    data["cards"].append({"question": "x", "answer": "y"})
    assert len(in_memory["Bio"]) == 1


def test_get_deck_data_for_a_missing_deck_is_none():
    assert get_deck_data("Nope", {}) is None


def test_get_all_decks_lists_every_deck():
    in_memory = {"Bio": [], "Chem": [{"question": "q", "answer": "a"}]}
    assert [d["name"] for d in get_all_decks(in_memory)] == ["Bio", "Chem"]


def test_load_decks_replaces_what_was_in_memory():
    in_memory = {"Old": []}
    load_decks([{"name": "New", "cards": [{"question": "q", "answer": "a"}]}], in_memory)
    assert list(in_memory) == ["New"]


# Saving and loading decks --------------------------------------------------

def test_save_deck_gives_each_card_an_id_and_an_empty_schedule(conn):
    user_id = add_user(conn)
    deck_cards = make_deck(conn, user_id)
    assert all(isinstance(c["id"], int) for c in deck_cards)
    assert all(c["fsrs"] is None for c in deck_cards)


def test_saved_cards_come_back_in_order(conn):
    user_id = add_user(conn)
    make_deck(conn, user_id)
    saved = get_saved_decks(conn, user_id)
    assert [d["name"] for d in saved] == ["Bio"]
    assert [c["question"] for c in saved[0]["cards"]] == ["q1", "q2", "q3"]
    assert saved[0]["cards"][0]["answer"] == "a-q1"


def test_users_only_see_their_own_decks(conn):
    alice, bob = add_user(conn, "alice"), add_user(conn, "bob")
    make_deck(conn, alice, "Bio")
    make_deck(conn, bob, "Chem")
    assert [d["name"] for d in get_saved_decks(conn, alice)] == ["Bio"]
    assert [d["name"] for d in get_saved_decks(conn, bob)] == ["Chem"]


def test_restore_user_decks_fills_the_in_memory_decks(conn):
    user_id = add_user(conn)
    make_deck(conn, user_id)
    in_memory = {"stale": []}
    restore_user_decks(conn, user_id, in_memory)
    assert list(in_memory) == ["Bio"]
    assert len(in_memory["Bio"]) == 3


def test_deleting_a_deck_removes_its_cards(conn):
    user_id = add_user(conn)
    make_deck(conn, user_id)
    delete_saved_deck(conn, user_id, "Bio")
    assert get_saved_decks(conn, user_id) == []
    assert count(conn, cards) == 0


def test_deleting_one_deck_leaves_the_others(conn):
    user_id = add_user(conn)
    make_deck(conn, user_id, "Bio")
    make_deck(conn, user_id, "Chem")
    delete_saved_deck(conn, user_id, "Bio")
    assert [d["name"] for d in get_saved_decks(conn, user_id)] == ["Chem"]


def test_update_saved_deck_replaces_the_cards(conn):
    user_id = add_user(conn)
    make_deck(conn, user_id)
    new_cards = [{"question": "only", "answer": "one"}]
    update_saved_deck(conn, user_id, "Bio", new_cards)
    saved = get_saved_decks(conn, user_id)[0]["cards"]
    assert [c["question"] for c in saved] == ["only"]
    assert isinstance(new_cards[0]["id"], int)


def test_updating_a_missing_deck_does_nothing(conn):
    user_id = add_user(conn)
    update_saved_deck(conn, user_id, "Nope", [{"question": "q", "answer": "a"}])
    assert count(conn, cards) == 0


# Cards ---------------------------------------------------------------------

def test_add_card_puts_it_at_the_end(conn):
    user_id = add_user(conn)
    make_deck(conn, user_id)
    card = add_card(conn, user_id, "Bio", "q4", "a4")
    assert card["fsrs"] is None
    questions = [c["question"] for c in get_saved_decks(conn, user_id)[0]["cards"]]
    assert questions == ["q1", "q2", "q3", "q4"]


def test_add_card_to_an_empty_deck_starts_at_the_beginning(conn):
    user_id = add_user(conn)
    make_deck(conn, user_id, questions=())
    add_card(conn, user_id, "Bio", "first", "a")
    position = conn.execute(select(cards.c.position)).scalar_one()
    assert position == 0


def test_update_card_text_changes_the_question_and_answer(conn):
    user_id = add_user(conn)
    deck_cards = make_deck(conn, user_id)
    update_card_text(conn, deck_cards[0]["id"], "new q", "new a")
    first = get_saved_decks(conn, user_id)[0]["cards"][0]
    assert (first["question"], first["answer"]) == ("new q", "new a")


def test_delete_card_removes_only_that_card(conn):
    user_id = add_user(conn)
    deck_cards = make_deck(conn, user_id)
    delete_card(conn, deck_cards[1]["id"])
    questions = [c["question"] for c in get_saved_decks(conn, user_id)[0]["cards"]]
    assert questions == ["q1", "q3"]


def test_save_order_keeps_the_new_card_order(conn):
    user_id = add_user(conn)
    deck_cards = make_deck(conn, user_id)
    save_order(conn, list(reversed(deck_cards)))
    questions = [c["question"] for c in get_saved_decks(conn, user_id)[0]["cards"]]
    assert questions == ["q3", "q2", "q1"]


def test_save_review_stores_the_schedule_and_a_log(conn):
    user_id = add_user(conn)
    deck_cards = make_deck(conn, user_id)
    card = deck_cards[0]
    state, log = review(card, Rating.Good)
    save_review(conn, card["id"], state, Rating.Good, log)

    saved = get_saved_decks(conn, user_id)[0]["cards"][0]
    assert saved["fsrs"] == state
    row = conn.execute(select(review_logs)).one()
    assert row.card_id == card["id"]
    assert row.rating == int(Rating.Good)


def test_deleting_a_card_removes_its_review_history(conn):
    user_id = add_user(conn)
    card = make_deck(conn, user_id)[0]
    state, log = review(card, Rating.Good)
    save_review(conn, card["id"], state, Rating.Good, log)
    delete_card(conn, card["id"])
    assert count(conn, review_logs) == 0


# Study progress and days ---------------------------------------------------

def test_save_progress_records_how_far_the_user_got(conn):
    user_id = add_user(conn)
    make_deck(conn, user_id)
    save_progress(conn, user_id, "Bio", 2)
    assert conn.execute(select(progress.c.cards_reached)).scalar_one() == 2


def test_progress_only_ever_goes_up(conn):
    user_id = add_user(conn)
    make_deck(conn, user_id)
    save_progress(conn, user_id, "Bio", 3)
    save_progress(conn, user_id, "Bio", 1)
    assert conn.execute(select(progress.c.cards_reached)).scalar_one() == 3
    save_progress(conn, user_id, "Bio", 5)
    assert conn.execute(select(progress.c.cards_reached)).scalar_one() == 5


def test_progress_for_a_missing_deck_is_an_error(conn):
    user_id = add_user(conn)
    with pytest.raises(ValueError, match="Deck not found"):
        save_progress(conn, user_id, "Nope", 1)


def test_a_study_day_is_only_saved_once(conn):
    user_id = add_user(conn)
    save_study_day(conn, user_id, date(2026, 11, 5))
    save_study_day(conn, user_id, date(2026, 11, 5))
    save_study_day(conn, user_id, date(2026, 11, 6))
    assert count(conn, study_days) == 2


def test_restore_study_data_loads_progress_and_days(conn):
    user_id = add_user(conn)
    make_deck(conn, user_id)
    save_progress(conn, user_id, "Bio", 2)
    save_study_day(conn, user_id, date(2026, 11, 5))

    saved_progress, saved_days = {"stale": 9}, {date(2000, 1, 1)}
    restore_study_data(conn, user_id, saved_progress, saved_days)
    assert saved_progress == {"Bio": 2}
    assert saved_days == {date(2026, 11, 5)}


def test_restore_study_data_for_a_new_user_is_empty(conn):
    user_id = add_user(conn)
    saved_progress, saved_days = {"stale": 9}, {date(2000, 1, 1)}
    restore_study_data(conn, user_id, saved_progress, saved_days)
    assert saved_progress == {}
    assert saved_days == set()
