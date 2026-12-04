
from datetime import date, timedelta

from app.achievements import (
    get_achievements,
    calculate_user_achievements,
)


def find_badge(achievements, badge_id):
    return next(
        badge
        for badge in achievements
        if badge["id"] == badge_id
    )


def test_no_achievements_unlocked():
    achievements = get_achievements(0, 0, 0)

    assert len(achievements) == 8
    assert not any(
        badge["unlocked"]
        for badge in achievements
    )


def test_first_deck_unlocked():
    achievements = get_achievements(1, 0, 0)

    assert find_badge(
        achievements, "first_deck"
    )["unlocked"]


def test_deck_collector():
    achievements = get_achievements(5, 0, 0)

    assert find_badge(
        achievements, "deck_collector"
    )["unlocked"]


def test_first_steps():
    achievements = get_achievements(0, 1, 0)

    assert find_badge(
        achievements, "first_steps"
    )["unlocked"]


def test_brain_boost_partial_progress():
    achievements = get_achievements(0, 25, 0)

    badge = find_badge(
        achievements, "brain_boost"
    )

    assert badge["progress"] == 0.5
    assert not badge["unlocked"]


def test_streak_achievement():
    achievements = get_achievements(0, 0, 3)

    assert find_badge(
        achievements, "on_a_roll"
    )["unlocked"]

    assert not find_badge(
        achievements, "dedicated_learner"
    )["unlocked"]


def test_all_achievements_unlocked():
    achievements = get_achievements(5, 100, 30)

    assert all(
        badge["unlocked"]
        for badge in achievements
    )


def test_progress_is_capped():
    achievements = get_achievements(20, 500, 100)

    assert all(
        badge["progress"] == 1.0
        for badge in achievements
    )


def test_negative_progress():
    achievements = get_achievements(-1, -1, -1)

    assert all(
        badge["progress"] == 0
        for badge in achievements
    )


def test_calculate_from_saved_cards():
    decks = {
        "Computer Science": [
            {
                "question": "What is Python?",
                "answer": "A programming language",
                "fsrs": {
                    "last_review": "2026-12-04T10:00:00+00:00"
                },
            },
            {
                "question": "What is Java?",
                "answer": "A programming language",
            },
        ]
    }

    achievements = calculate_user_achievements(
        decks, set()
    )

    assert find_badge(
        achievements, "first_deck"
    )["unlocked"]

    assert find_badge(
        achievements, "first_steps"
    )["unlocked"]

    assert find_badge(
        achievements, "brain_boost"
    )["current"] == 1


def test_longest_streak_used():
    first_day = date(2026, 11, 1)

    study_days = {
        first_day + timedelta(days=i)
        for i in range(7)
    }

    achievements = calculate_user_achievements(
        {}, study_days
    )

    assert find_badge(
        achievements, "dedicated_learner"
    )["unlocked"]


def test_unreviewed_cards_not_counted():
    decks = {
        "Example": [
            {"fsrs": {"last_review": None}},
            {"fsrs": {}},
            {},
        ]
    }

    achievements = calculate_user_achievements(
        decks, set()
    )

    assert not find_badge(
        achievements, "first_steps"
    )["unlocked"]
