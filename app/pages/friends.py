from nicegui import ui

from app.auth import log_out, require_login
from app.colors import BLUE, BORDER, NEGATIVE, TEXT
from app.components import nav_button
from app.db import engine
from app.friend_storage import send_request


# Box to send a friend request by username
def add_friend_form():
    username = ui.input("Add a friend by username").classes("w-full")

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
    ui.button("Send request", on_click=add_friend).props("rounded no-caps unelevated")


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
                add_friend_form()
