from datetime import datetime, timedelta, timezone

from fsrs import Card as FsrsCard, Rating

from app.card_schedule import (
    RATINGS,
    due_cards,
    format_interval,
    load,
    next_due,
    preview_intervals,
    review,
)


def new_card(card_id=1):
    return {"id": card_id, "question": "q", "answer": "a", "fsrs": None}


def reviewed_card(card_id, due_in):
    """A card that has been reviewed once and whose next review is `due_in` from now."""
    state, _ = review(new_card(card_id), Rating.Good)
    state["due"] = (datetime.now(timezone.utc) + due_in).isoformat()
    return {"id": card_id, "question": "q", "answer": "a", "fsrs": state}


# load ----------------------------------------------------------------------

def test_load_gives_a_fresh_card_when_never_reviewed():
    assert isinstance(load(new_card()), FsrsCard)


def test_load_restores_a_saved_card():
    state, _ = review(new_card(), Rating.Good)
    card = {"fsrs": state}
    assert load(card).to_dict() == state


# review --------------------------------------------------------------------

def test_review_returns_new_state_and_a_log():
    state, log = review(new_card(), Rating.Good)
    assert "due" in state
    assert log["rating"] == int(Rating.Good)
    assert "review_datetime" in log


def test_review_pushes_the_due_date_into_the_future():
    state, _ = review(new_card(), Rating.Good)
    assert FsrsCard.from_dict(state).due > datetime.now(timezone.utc)


def test_review_does_not_change_the_card_it_was_given():
    card = new_card()
    review(card, Rating.Good)
    assert card["fsrs"] is None


def test_good_schedules_further_out_than_again():
    again, _ = review(new_card(), Rating.Again)
    good, _ = review(new_card(), Rating.Good)
    assert FsrsCard.from_dict(good).due > FsrsCard.from_dict(again).due


# due_cards -----------------------------------------------------------------

def test_new_cards_are_due():
    cards = [new_card(1), new_card(2)]
    assert due_cards(cards) == cards


def test_cards_due_in_the_future_are_not_returned():
    cards = [reviewed_card(1, timedelta(days=3))]
    assert due_cards(cards) == []


def test_overdue_cards_are_returned():
    cards = [reviewed_card(1, timedelta(days=-1))]
    assert due_cards(cards) == cards


def test_overdue_cards_come_before_new_cards_most_overdue_first():
    older = reviewed_card(1, timedelta(days=-5))
    newer = reviewed_card(2, timedelta(days=-1))
    fresh = new_card(3)
    assert due_cards([fresh, newer, older]) == [older, newer, fresh]


def test_no_cards_means_nothing_due():
    assert due_cards([]) == []


# next_due ------------------------------------------------------------------

def test_next_due_is_none_when_no_card_was_reviewed():
    assert next_due([new_card()]) is None
    assert next_due([]) is None


def test_next_due_is_the_earliest_due_date():
    soon = reviewed_card(1, timedelta(hours=2))
    later = reviewed_card(2, timedelta(days=4))
    assert next_due([later, soon, new_card(3)]) == load(soon).due


# format_interval -----------------------------------------------------------

def test_format_interval_units():
    assert format_interval(timedelta(seconds=30)) == "1m"
    assert format_interval(timedelta(minutes=10)) == "10m"
    assert format_interval(timedelta(hours=5)) == "5h"
    assert format_interval(timedelta(days=3)) == "3d"
    assert format_interval(timedelta(days=60)) == "2mo"
    assert format_interval(timedelta(days=730)) == "2.0y"


def test_format_interval_never_goes_negative():
    assert format_interval(timedelta(seconds=-500)) == "1m"


# preview_intervals ---------------------------------------------------------

def test_preview_has_an_interval_for_every_rating():
    preview = preview_intervals(new_card())
    assert set(preview) == set(RATINGS)
    assert all(isinstance(text, str) and text for text in preview.values())


def test_preview_for_a_new_card_follows_the_learning_steps():
    preview = preview_intervals(new_card())
    assert preview[Rating.Again] == "1m"
    assert preview[Rating.Good] == "10m"
