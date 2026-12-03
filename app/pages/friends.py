from datetime import date

from nicegui import ui

from app.auth import log_out, require_login
from app.colors import BLUE, BORDER, MUTED, NEGATIVE, TEXT
from app.components import nav_button
from app.db import engine
from app.friend_storage import (
    accept_request,
    list_friends,
    list_incoming,
    remove_friendship,
    send_request,
)
from app.leaderboard import leaderboard


# Box to send a friend request by username
def add_friend_form():
    with ui.row().classes("w-full items-center no-wrap gap-2"):
        username = ui.input("Add a friend by username").props("outlined dense").classes("flex-grow")
        send_button = ui.button("Send request", on_click=lambda: add_friend()).props(
            "rounded no-caps unelevated"
        )

    def add_friend():
        user_id = require_login()
        if user_id is None:
            return

        try:
            with engine.begin() as conn:
                ok, message = send_request(conn, user_id, username.value)
        except Exception as e:
            print("Database friend request error:", repr(e))
            ui.notify("Could not send friend request", color="negative")
            return

        ui.notify(message, color="positive" if ok else "negative")
        if ok:
            username.value = ""

    username.on("keydown.enter", add_friend)


# The user's accepted friends, each with a Remove button. Returns the refreshable list.
def friends_list(user_id):
    def remove(other_id):
        if require_login() is None:
            return
        try:
            with engine.begin() as conn:
                remove_friendship(conn, user_id, other_id)
        except Exception as e:
            print("Database friend remove error:", repr(e))
            ui.notify("Could not remove friend", color="negative")
            return
        friend_rows.refresh()

    ui.label("Your friends").classes("w-full text-lg font-bold")

    @ui.refreshable
    def friend_rows():
        try:
            with engine.connect() as conn:
                friends = list_friends(conn, user_id)
        except Exception as e:
            print("Database loading error:", repr(e))
            ui.notify("Could not load friends", color="negative")
            return

        if not friends:
            ui.label("No friends yet. Send a request above.").classes(
                f"text-sm text-[{MUTED}]"
            )
        for person in friends:
            with ui.row().classes("w-full items-center justify-between"):
                with ui.column().classes("gap-0"):
                    ui.label(person["name"] or person["username"]).classes("font-semibold")
                    if person["name"]:
                        ui.label(f"@{person['username']}").classes(
                            f"text-xs text-[{MUTED}]"
                        )
                ui.button(
                    "Remove", on_click=lambda p=person: remove(p["id"])
                ).props("rounded no-caps flat dense").classes(f"text-[{NEGATIVE}]")

    friend_rows()
    return friend_rows


# Ranks friends by streak, then cards studied.
def leaderboard_list(user_id):
    ui.label("Leaderboard").classes("w-full text-lg font-bold")
    ui.label("Ranked by study streak, then cards studied").classes(f"text-xs text-[{MUTED}]")

    @ui.refreshable
    def board_rows():
        try:
            with engine.connect() as conn:
                board = leaderboard(conn, user_id, date.today())
        except Exception as e:
            print("Database loading error:", repr(e))
            ui.notify("Could not load leaderboard", color="negative")
            return

        for person in board:
            highlight = "bg-[#eef4ff]" if person["is_me"] else ""
            with ui.row().classes(f"w-full items-center no-wrap gap-3 rounded-lg px-2 py-1 {highlight}"):
                ui.label(f"#{person['rank']}").classes("w-8 font-bold")
                name = person["name"] or person["username"]
                ui.label(f"{name} (you)" if person["is_me"] else name).classes("font-semibold grow")
                ui.label(f"{person['streak']} day streak").classes(f"text-sm text-[{MUTED}]")
                ui.label(f"{person['cards']} cards").classes(f"text-sm text-[{MUTED}] w-20 text-right")

    board_rows()
    return board_rows


# Button with a count badge that opens the list of pending friend requests.
# `on_change` runs after a request is answered, so the friends list can update.
def friend_requests(user_id, on_change):
    def load_requests():
        try:
            with engine.connect() as conn:
                return list_incoming(conn, user_id)
        except Exception as e:
            print("Database loading error:", repr(e))
            ui.notify("Could not load friend requests", color="negative")
            return []

    def answer(requester_id, accept):
        if require_login() is None:
            return
        try:
            with engine.begin() as conn:
                if accept:
                    accept_request(conn, user_id, requester_id)
                else:
                    remove_friendship(conn, user_id, requester_id)
        except Exception as e:
            print("Database friend request error:", repr(e))
            ui.notify("Could not answer friend request", color="negative")
            return
        request_list.refresh()
        request_button.refresh()
        on_change()

    with ui.dialog() as dialog, ui.card().classes("w-96 gap-2"):
        ui.label("Friend requests").classes("text-lg font-bold")

        @ui.refreshable
        def request_list():
            requests = load_requests()
            if not requests:
                ui.label("No friend requests").classes(f"text-sm text-[{MUTED}]")
            for person in requests:
                with ui.row().classes("w-full items-center justify-between"):
                    ui.label(person["name"] or person["username"]).classes("font-semibold")
                    with ui.row().classes("gap-1"):
                        ui.button(
                            "Accept", on_click=lambda p=person: answer(p["id"], True)
                        ).props("rounded no-caps unelevated dense")
                        ui.button(
                            "Decline", on_click=lambda p=person: answer(p["id"], False)
                        ).props("rounded no-caps flat dense")

        request_list()
        ui.button("Close", on_click=dialog.close).props("flat no-caps")

    def open_requests():
        request_list.refresh()
        dialog.open()

    @ui.refreshable
    def request_button():
        count = len(load_requests())
        button = ui.button(
            "Friend requests", icon="notifications", on_click=open_requests
        ).props("rounded no-caps flat dense align=left").classes("px-2")
        # Only show the number when there is at least one request
        if count:
            with button:
                ui.badge(str(count), color="red").props("floating")

    request_button()


@ui.page("/friends")
def friends_page():
    user_id = require_login()
    if user_id is None:
        return

    ui.colors(primary=BLUE, negative=NEGATIVE)
    ui.query("body").classes(f"bg-white text-[{TEXT}]")
    ui.query(".nicegui-content").classes("p-0")

    with ui.row().classes("w-full justify-center no-wrap gap-0"):
        with ui.column().classes("w-52 sticky top-0 h-screen p-3 gap-1"):
            ui.icon("style", size="lg").classes(f"text-[{BLUE}] m-3")
            nav_button("Decks", "home").on("click", lambda: ui.navigate.to("/"))
            nav_button("Profile", "person").on("click", lambda: ui.navigate.to("/profile"))
            nav_button("Log out", "logout").on("click", log_out)

        with ui.column().classes(
            f"w-full max-w-xl min-h-screen gap-0 border-x border-[{BORDER}] pb-8"
        ):
            ui.label("Friends").classes(
                f"w-full text-xl font-bold p-4 border-b border-[{BORDER}]"
            )
            with ui.column().classes("w-full p-4 gap-2"):
                friend_requests(user_id, lambda: (friend_rows.refresh(), board_rows.refresh()))
                ui.separator().classes("my-2")
                board_rows = leaderboard_list(user_id)
                ui.separator().classes("my-2")
                add_friend_form()
                ui.separator().classes("my-2")
                friend_rows = friends_list(user_id)
