import asyncio
import importlib
import sys
from datetime import date

from nicegui import ui
from nicegui.testing.user_interaction import UserInteraction
from nicegui.testing.user_simulation import user_simulation
from sqlalchemy import func, insert, select

from app.db import engine, friendships, review_logs, study_days, user_settings, users
from app.dev_user import get_test_user_id
from app.deck_storage import create_saved_deck
from app.store import decks, progress, settings, study_days as memory_study_days

PAGES = (
    "app.pages.home",
    "app.pages.deck_details",
    "app.pages.study",
    "app.pages.settings",
    "app.pages.friends",
    "app.pages.achievements",
)


def run(test_body, path):
    """Open `path` as the signed-in test user and hand the page to `test_body`."""

    async def runner():
        decks.clear()
        progress.clear()
        memory_study_days.clear()
        async with user_simulation() as user:
            for module in PAGES:
                sys.modules.pop(module, None)
                importlib.import_module(module)
            await user.open(path)
            await test_body(user)

    asyncio.run(runner())


def click(user, label):
    # find() returns an unordered set, so sort by creation order to pick the same button every run
    buttons = sorted(
        (b for b in user.find(kind=ui.button).elements if b.text == label), key=lambda b: b.id
    )
    UserInteraction(user, set(buttons[:1]), None).click()


def inputs(user):
    return sorted(user.find(kind=ui.input).elements, key=lambda e: e.id)


def make_deck(name="Bio", cards=(("q1", "a1"), ("q2", "a2"))):
    create_saved_deck(
        engine, get_test_user_id(), name, [{"question": q, "answer": a} for q, a in cards]
    )


def add_user(username):
    with engine.begin() as conn:
        return conn.execute(
            insert(users).values(username=username, password_hash="x", joined=date(2026, 11, 5))
        ).inserted_primary_key[0]


def count(table):
    with engine.connect() as conn:
        return conn.execute(select(func.count()).select_from(table)).scalar()


# Study page ----------------------------------------------------------------

def test_study_page_shows_the_first_card_without_its_answer():
    make_deck()

    async def body(user):
        await user.should_see("Studying Bio")
        await user.should_see("q1")
        await user.should_see("Show Answer")
        await user.should_not_see("a1")

    run(body, "/study/Bio")


def test_show_answer_reveals_the_answer_and_the_rating_buttons():
    make_deck()

    async def body(user):
        click(user, "Show Answer")
        await user.should_see("a1")
        await user.should_see("Again")
        await user.should_see("Good")

    run(body, "/study/Bio")


def test_rating_a_card_saves_the_review_and_the_study_day():
    make_deck()

    async def body(user):
        click(user, "Show Answer")
        await user.should_see("a1")
        click(user, "Good")
        await user.should_see("q2")
        assert count(review_logs) == 1
        assert count(study_days) == 1

    run(body, "/study/Bio")


def test_finishing_every_due_card_shows_all_caught_up():
    make_deck()

    async def body(user):
        for question, answer in (("q1", "a1"), ("q2", "a2")):
            await user.should_see(question)
            click(user, "Show Answer")
            await user.should_see(answer)
            click(user, "Good")
        await user.should_see("All caught up!")
        await user.should_see("Reviewed 2 cards this session.")
        assert count(review_logs) == 2

    run(body, "/study/Bio")


def test_again_keeps_the_card_coming_back_soon():
    make_deck(cards=(("only", "revealed"),))

    async def body(user):
        click(user, "Show Answer")
        await user.should_see("revealed")
        click(user, "Again")
        await user.should_see("Reviewed 1 cards this session.")
        assert count(review_logs) == 1

    run(body, "/study/Bio")


def test_studying_an_empty_deck_tells_the_user_to_add_cards():
    make_deck(cards=())

    async def body(user):
        await user.should_see("No cards to study")
        await user.should_see("Add some cards to this deck first.")

    run(body, "/study/Bio")


# Settings page -------------------------------------------------------------

def test_settings_page_shows_the_spaced_repetition_options():
    async def body(user):
        await user.should_see("Settings")
        await user.should_see("Spaced repetition")
        await user.should_see("Maximum interval (days)")
        await user.should_see("Save")

    run(body, "/settings")


def test_saving_valid_settings_stores_them():
    async def body(user):
        learning = inputs(user)[0]
        learning.set_value("2m 20m")
        click(user, "Save")
        await user.should_see("Settings saved")
        with engine.connect() as conn:
            saved = conn.execute(select(user_settings.c.learning_steps)).scalar_one()
        assert saved == "2m 20m"
        assert settings["learning_steps"] == "2m 20m"

    run(body, "/settings")


def test_saving_bad_learning_steps_shows_an_error_and_saves_nothing():
    async def body(user):
        inputs(user)[0].set_value("abc")
        click(user, "Save")
        await user.should_see("Bad step 'abc'")
        assert count(user_settings) == 0

    run(body, "/settings")


def test_saving_steps_in_the_wrong_order_shows_an_error():
    async def body(user):
        inputs(user)[0].set_value("10m 1m")
        click(user, "Save")
        await user.should_see("Steps must go from shortest to longest")
        assert count(user_settings) == 0

    run(body, "/settings")


def test_reset_to_defaults_restores_the_default_values():
    async def body(user):
        learning = inputs(user)[0]
        learning.set_value("2m 20m")
        click(user, "Reset to defaults")
        await user.should_see("Defaults restored")
        assert learning.value == "1m 10m"

    run(body, "/settings")


def test_saved_settings_are_loaded_when_the_page_opens():
    from app.fsrs_settings import clean_settings
    from app.settings_storage import save_user_settings

    with engine.begin() as conn:
        save_user_settings(conn, get_test_user_id(), clean_settings({"learning_steps": "3m 30m"}))

    async def body(user):
        assert inputs(user)[0].value == "3m 30m"

    run(body, "/settings")


# Friends page --------------------------------------------------------------

def test_friends_page_starts_with_no_friends_and_a_leaderboard():
    async def body(user):
        await user.should_see("Your friends")
        await user.should_see("No friends yet. Send a request above.")
        await user.should_see("Leaderboard")
        await user.should_see("(you)")

    run(body, "/friends")


def test_sending_a_friend_request_by_username():
    add_user("bob")

    async def body(user):
        user.find("Add a friend by username").type("bob")
        click(user, "Send request")
        await user.should_see("Friend request sent")
        assert count(friendships) == 1

    run(body, "/friends")


def test_friend_request_to_an_unknown_username_is_rejected():
    async def body(user):
        user.find("Add a friend by username").type("nobody")
        click(user, "Send request")
        await user.should_see("No user with that username exists")
        assert count(friendships) == 0

    run(body, "/friends")


def test_friend_request_to_yourself_is_rejected():
    async def body(user):
        user.find("Add a friend by username").type("local_persistence_test")
        click(user, "Send request")
        await user.should_see("You can't add yourself")
        assert count(friendships) == 0

    run(body, "/friends")


def test_friend_request_with_an_empty_username_is_rejected():
    async def body(user):
        click(user, "Send request")
        await user.should_see("Enter a username")

    run(body, "/friends")


def test_accepted_friends_are_listed_and_can_be_removed():
    from app.friend_storage import accept_request, send_request

    me = get_test_user_id()
    bob = add_user("bob")
    with engine.begin() as conn:
        send_request(conn, bob, "local_persistence_test")
        accept_request(conn, me, bob)

    async def body(user):
        await user.should_see("bob")
        click(user, "Remove")
        await user.should_see("No friends yet. Send a request above.")
        assert count(friendships) == 0

    run(body, "/friends")


def test_incoming_request_can_be_accepted():
    from app.friend_storage import send_request

    get_test_user_id()  # make sure the signed-in user exists before bob sends them a request
    bob = add_user("bob")
    with engine.begin() as conn:
        assert send_request(conn, bob, "local_persistence_test")[0]
    assert count(friendships) == 1

    async def body(user):
        click(user, "Friend requests")
        click(user, "Accept")
        await user.should_see("No friend requests")
        with engine.connect() as conn:
            status = conn.execute(select(friendships.c.status)).scalar_one()
        assert status == "accepted"

    run(body, "/friends")


def test_incoming_request_can_be_declined():
    from app.friend_storage import send_request

    get_test_user_id()  # make sure the signed-in user exists before bob sends them a request
    bob = add_user("bob")
    with engine.begin() as conn:
        assert send_request(conn, bob, "local_persistence_test")[0]
    assert count(friendships) == 1

    async def body(user):
        click(user, "Friend requests")
        click(user, "Decline")
        await user.should_see("No friend requests")
        assert count(friendships) == 0

    run(body, "/friends")


# Achievements page ---------------------------------------------------------

def test_achievements_page_starts_with_everything_locked():
    async def body(user):
        await user.should_see("Achievement Progress")
        await user.should_see("0 of 8 unlocked")
        await user.should_see("First Deck")
        await user.should_see("Locked")

    run(body, "/achievements")


def test_creating_a_deck_unlocks_the_first_deck_achievement():
    make_deck()

    async def body(user):
        await user.should_see("1 of 8 unlocked")
        await user.should_see("Unlocked")

    run(body, "/achievements")
