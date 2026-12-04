from datetime import date

from nicegui import ui

from app.colors import BLUE, BORDER, MUTED, NEGATIVE, TEXT
from app.components import nav_button, progress_indicator
from app.db import engine
from app.deck_storage import restore_user_decks
from app.auth import change_password, current_user_id, delete_account, log_out, require_login
from app.profile import MAX_NAME_LENGTH, clean_display_name, initials, profile_stats
from app.profile_storage import restore_user_profile, save_display_name
from app.store import decks, profile, progress, study_days
from app.study_storage import restore_study_data
from app.streak import current_streak, longest_streak


#Stat box(# on top, small label under)
def stat_tile(value, label):
    with ui.column().classes(f"flex-1 items-center gap-0 p-3 border border-[{BORDER}] rounded-xl"):
        ui.label(str(value)).classes("text-2xl font-extrabold")
        ui.label(label).classes(f"text-xs text-[{MUTED}]")


# Avatar, name and join date
@ui.refreshable
def profile_header():
    with ui.row().classes("w-full items-center gap-4 p-4"):
        with ui.element("div").classes(
            f"w-16 h-16 rounded-full bg-[{BLUE}] text-white flex items-center justify-center"
        ):
            ui.label(initials(profile["name"])).classes("text-2xl font-bold")

        with ui.column().classes("gap-0"):
            ui.label(profile["name"] or "No name yet").classes("text-xl font-bold")
            if profile["joined"]:
                ui.label(f"Joined {profile['joined']:%B %d, %Y}").classes(f"text-sm text-[{MUTED}]")
            else:
                ui.label("Set a display name to create your profile").classes(f"text-sm text-[{MUTED}]")


# Edit the display name
def edit_name_section():
    with ui.row().classes("w-full items-center gap-2 px-4 no-wrap"):
        name = ui.input("Display name", value=profile["name"]).props(
            f"outlined dense maxlength={MAX_NAME_LENGTH}"
        ).classes("flex-1")

        def save_name():
            cleaned = clean_display_name(name.value)
            if cleaned is None:
                ui.notify(f"Name must be 1 to {MAX_NAME_LENGTH} characters", color="negative")
                return

            user_id = current_user_id()
            if user_id is None:
                ui.navigate.to("/login")
                return

            try:
                with engine.begin() as conn:
                    save_display_name(conn, user_id, cleaned)
            except Exception as e:
                print("Database error:", repr(e))
                ui.notify("Could not save profile", color="negative")
                return

            profile["name"] = cleaned

            ui.notify("Profile saved!", color="positive")
            profile_header.refresh()

        ui.button("Save", on_click=save_name).props("rounded no-caps unelevated")

# Change password box
def change_password_section():
    ui.label("Change password").classes(f"w-full text-lg font-bold px-4 pt-6 pb-2 border-t border-[{BORDER}] mt-4")
    with ui.column().classes("w-full gap-2 px-4"):
        current = ui.input("Current password", password=True).props("outlined dense").classes("w-full")
        new = ui.input("New password", password=True).props("outlined dense").classes("w-full")

        def save_password():
            user_id = current_user_id()
            if user_id is None:
                ui.navigate.to("/login")
                return

            error = change_password(user_id, current.value, new.value)
            if error:
                ui.notify(error, color="negative")
                return

            current.value = ""
            new.value = ""
            ui.notify("Password changed!", color="positive")

        ui.button("Change password", on_click=save_password).props("rounded no-caps unelevated")
# Delete account box
def delete_account_section():
    ui.label("Delete account").classes(f"w-full text-lg font-bold px-4 pt-6 pb-2 border-t border-[{BORDER}] mt-4")
    with ui.column().classes("w-full gap-2 px-4"):
        ui.label("This deletes your profile, decks and cards for good.").classes(f"text-sm text-[{MUTED}]")
        password = ui.input("Password to confirm", password=True).props("outlined dense").classes("w-full")

        with ui.dialog() as confirm, ui.card():
            ui.label("Delete your account? This can't be undone.")
            with ui.row():
                ui.button("Cancel", on_click=confirm.close).props("flat no-caps")
                ui.button("Yes, delete it", color="negative", on_click=lambda: really_delete()).props("no-caps unelevated")

        def really_delete():
            confirm.close()
            user_id = current_user_id()
            if user_id is None:
                ui.navigate.to("/login")
                return

            error = delete_account(user_id, password.value)
            if error:
                ui.notify(error, color="negative")
                return

            log_out()

        ui.button("Delete account", color="negative", on_click=confirm.open).props("rounded no-caps unelevated")
# calculate and return seen cards and amount of cards 
def deck_progress(cards):
    seen = sum(1 for c in cards if c.get("fsrs"))
    return seen, len(cards)

# Study totals plus progress for each deck
def stats_section():
    stats = profile_stats(decks, progress)

    ui.label("Study stats").classes(f"w-full text-lg font-bold px-4 pt-6 pb-2 border-t border-[{BORDER}] mt-4")
    with ui.row().classes("w-full gap-2 px-4 no-wrap"):
        stat_tile(stats["decks"], "Decks")
        stat_tile(stats["cards"], "Cards")
        stat_tile(stats["cards_reached"], "Cards reached")
        stat_tile(stats["decks_finished"], "Decks finished")

    with ui.row().classes("w-full gap-2 px-4 pt-2 no-wrap"):
        stat_tile(current_streak(study_days, date.today()), "Current streak (days)")
        stat_tile(longest_streak(study_days), "Best streak (days)")

    ui.label("Deck progress").classes("w-full text-lg font-bold px-4 pt-6 pb-2")
    with ui.column().classes("w-full px-4 gap-3"):
        if not decks:
            ui.label("No decks yet. Create one to start tracking progress.").classes(f"text-[{MUTED}]")
        for deck_name, cards in decks.items():
            with ui.column().classes("w-full gap-1"):
                ui.label(deck_name).classes("font-semibold")
                progress_indicator(deck_progress(cards)[0],deck_progress(cards)[1])


# Profile page. Same layout as home(sudebar and main col)
@ui.page("/profile")
def profile_page():
    user_id = require_login()
    if user_id is None:
        return
    # Decks load here too
    try:
        with engine.connect() as conn:
            restore_user_profile(conn, user_id, profile)
            restore_user_decks(conn, user_id, decks)
            restore_study_data(conn, user_id, progress, study_days)
    except Exception as e:
        print("Database loading error:", repr(e))
        ui.notify("Could not load saved profile", color="negative")

    ui.colors(primary=BLUE, negative=NEGATIVE)

    ui.query("body").classes(f"bg-white text-[{TEXT}]")
    ui.query(".nicegui-content").classes("p-0")

    with ui.row().classes("w-full justify-center no-wrap gap-0"):
        with ui.column().classes("w-52 sticky top-0 h-screen p-3 gap-1"):
            ui.icon("style", size="lg").classes(f"text-[{BLUE}] m-3")
            nav_button("Decks", "home").on("click", lambda: ui.navigate.to("/"))
            nav_button("Friends", "group").on("click", lambda: ui.navigate.to("/friends"))
            nav_button("Achievements", "emoji_events").on(
                "click", lambda: ui.navigate.to("/achievements")
            )
            nav_button("Log out", "logout").on("click", log_out)

        with ui.column().classes(f"w-full max-w-xl min-h-screen gap-0 border-x border-[{BORDER}] pb-8"):
            ui.label("Profile").classes(f"w-full text-xl font-bold p-4 border-b border-[{BORDER}]")
            profile_header()
            edit_name_section()
            stats_section()
            # Collapsed by default so the long forms don't crowd the page
            with ui.expansion("Account settings", icon="manage_accounts").props(
                'header-class="text-lg font-bold px-4"'
            ).classes(f"w-full border-t border-[{BORDER}] mt-4"):
                change_password_section()
                delete_account_section()
