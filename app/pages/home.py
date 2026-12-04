
import re
from datetime import date
from html import escape
from urllib.parse import quote
from nicegui import ui

from app.components import nav_button, today_indicator
from app.colors import BLUE, BORDER, MUTED, NEGATIVE, TEXT
from app.deck_actions import create_deck_dialog, delete_deck_dialog, import_deck_dialog
from app.card_actions import add_card_dialog
from app.store import decks, progress, study_days
from app.streak import current_streak
from app.progress import today_progress
from app.db import engine
from app.deck_storage import restore_user_decks
from app.auth import log_out, require_login
from app.study_storage import restore_study_data
import app.pages.achievements

# Highlight matching letters in search results
def highlight_match(text, search_text):
    if not search_text:
        return escape(text)

    pattern = re.compile(re.escape(search_text), re.IGNORECASE)

    return pattern.sub(
        lambda match: (
            '<mark style="background-color: #fff2a8; font-weight: bold;">'
            + match.group()
            + '</mark>'
        ),
        escape(text),
    )


# Search flashcards
def search_cards(search_text):
    matching_cards = []

    if not search_text:
        return decks

    for deck_name, cards in decks.items():
        for card in cards:
            question = card["question"]
            answer = card["answer"]

            if (
                search_text.lower() in question.lower()
                or search_text.lower() in answer.lower()
            ):
                matching_cards.append({
                    "deck": deck_name,
                    "question": question,
                    "answer": answer,
                })

    return matching_cards


# Refresh dashboard and deck list together
def refresh_dashboard():
    study_dashboard.refresh()
    display_decks.refresh()


# Study Dashboard
@ui.refreshable
def study_dashboard():
    total_decks = len(decks)
    all_cards = [card for cards in decks.values() for card in cards]
    total_cards = len(all_cards)

    today = today_progress(all_cards)

    streak = current_streak(study_days, date.today())

    with ui.column().classes("w-full p-5 gap-4"):

        ui.label("Study Dashboard").classes(
            "text-2xl font-bold"
        )

        ui.label(
            "Keep track of your decks and study progress."
        ).classes(f"text-sm text-[{MUTED}]")

        with ui.grid(columns=2).classes("w-full gap-2"):

            # Total decks
            with ui.card().classes(
                f"w-full p-3 gap-1 rounded-xl border border-[{BORDER}] "
                "shadow-sm hover:shadow-md transition-shadow"
            ):
                ui.icon("folder", size="md").classes(
                    f"text-[{BLUE}]"
                )
                ui.label("Total Decks").classes(
                    f"text-sm text-[{MUTED}]"
                )
                ui.label(str(total_decks)).classes(
                    "text-2xl font-bold"
                )

            # Total flashcards
            with ui.card().classes(
                f"w-full p-3 gap-1 rounded-xl border border-[{BORDER}] "
                "shadow-sm hover:shadow-md transition-shadow"
            ):
                ui.icon("style", size="md").classes(
                    f"text-[{BLUE}]"
                )
                ui.label("Total Flashcards").classes(
                    f"text-sm text-[{MUTED}]"
                )
                ui.label(str(total_cards)).classes(
                    "text-2xl font-bold"
                )

            # Cards studied
            with ui.card().classes(
                f"w-full p-3 gap-1 rounded-xl border border-[{BORDER}] "
                "shadow-sm hover:shadow-md transition-shadow"
            ):
                ui.icon("check_circle", size="md").classes(
                    f"text-[{BLUE}]"
                )
                ui.label("Cards Studied").classes(
                    f"text-sm text-[{MUTED}]"
                )
                ui.label(str(today["done"])).classes(
                    "text-2xl font-bold"
                )

            # Daily study streak
            with ui.card().classes(
                f"w-full p-3 gap-1 rounded-xl border border-[{BORDER}] "
                "shadow-sm hover:shadow-md transition-shadow"
            ):
                ui.icon(
                    "local_fire_department", size="md"
                ).classes(f"text-[{BLUE}]")
                ui.label("Current Streak").classes(
                    f"text-sm text-[{MUTED}]"
                )
                ui.label(f"{streak} days").classes(
                    "text-2xl font-bold"
                )

        # Overall study progress
        ui.label("Overall Progress").classes(
            "text-lg font-semibold mt-2"
        )

        percentage = (
            round((today["done"] / today["total"]) * 100)
            if today["total"] > 0 else 0
        )

        ui.linear_progress(
            value=percentage / 100,
            show_value=False,
        ).props("rounded").classes("w-full")

        ui.label(
            f"{today['done']} of {today['total']} cards studied ({percentage}%)"
        ).classes(f"text-sm text-[{MUTED}]")


# Display all created decks
@ui.refreshable
def display_decks(search_text=""):
    with ui.column().classes(
        "w-full items-center p-8 gap-6"
    ):
        if not decks:
            ui.label("No decks yet").classes(
                "text-3xl font-extrabold"
            )
            ui.label(
                "Create a deck to start studying."
            ).classes(f"text-[{MUTED}]")

        else:
            query = (search_text or "").strip().lower()

            matching_card_decks = (
                {
                    card["deck"]
                    for card in search_cards(query)
                }
                if query else set()
            )

            filtered_decks = [
                name for name in decks
                if not query
                or query in name.lower()
                or name in matching_card_decks
            ]

            if not filtered_decks:
                ui.label(
                    "No matching decks or cards found"
                ).classes("text-3xl font-extrabold")
                ui.label(
                    "Try a different search term."
                ).classes(f"text-[{MUTED}]")

            for deck_name in filtered_decks:
                with ui.column().classes(
                    f"w-full p-5 gap-4 rounded-xl "
                    f"border border-[{BORDER}] "
                    "shadow-sm hover:shadow-md transition-shadow"
                ):
                    with ui.row().classes(
                        "w-full items-center justify-between no-wrap"
                    ):
                        ui.label(deck_name).classes(
                            "text-lg font-semibold gap-1"
                        )

                        # Delete just this deck (asks to confirm first)
                        ui.button(
                            icon="delete",
                            color="negative",
                            on_click=lambda name=deck_name: delete_deck_dialog(
                                refresh_dashboard, name
                            ),
                        ).props("flat round dense size=sm").tooltip("Delete deck")

                    ui.label(
                        f"{len(decks[deck_name])} flashcards"
                    ).classes(f"text-sm text-[{MUTED}]")

                    today_indicator(decks[deck_name])

                    with ui.row().classes("w-full gap-3 no-wrap"):

                        # Primary button: Start studying
                        ui.button(
                            "Study",
                            icon="play_arrow",
                            on_click=lambda name=deck_name: ui.navigate.to(
                                f"/study/{quote(name)}"
                            ),
                            color="primary",
                        ).props(
                            "rounded no-caps unelevated"
                        ).classes(
                            "flex-1 text-sm font-bold py-2 mt-1"
                        )

                        # Secondary button: View deck details
                        ui.button(
                            "View Details",
                            icon="visibility",
                            on_click=lambda name=deck_name: ui.navigate.to(
                                f"/deck_details/{quote(name)}"
                            ),
                            color="primary",
                        ).props(
                            "rounded no-caps outline"
                        ).classes(
                            "flex-1 text-sm font-bold py-2 mt-1"
                        )


# Left sidebar
def sidebar():
    with ui.column().classes(
        "w-52 sticky top-0 h-screen p-3 gap-1"
    ):
        ui.icon("style", size="lg").classes(
            f"text-[{BLUE}] m-3"
        )

        streak = current_streak(
            study_days, date.today()
        )

        if streak:
            ui.label(
                f"🔥 {streak} day streak"
            ).classes(
                f"text-sm font-semibold px-3 text-[{MUTED}]"
            )

        search = ui.input(
            placeholder="Search..."
        ).props(
            "outlined clearable"
        ).classes("w-full px-4 py-3")

        # One button that lets the user pick how to add a deck
        with nav_button("New deck", "add"):
            with ui.menu():
                ui.menu_item(
                    "Create deck",
                    lambda: create_deck_dialog(refresh_dashboard),
                )
                ui.menu_item(
                    "Import from file",
                    lambda: import_deck_dialog(refresh_dashboard),
                )

        nav_button("Settings", "settings").on(
            "click", lambda: ui.navigate.to("/settings")
        )

        nav_button("Friends", "group").on(
            "click", lambda: ui.navigate.to("/friends")
        )

        nav_button("Achievements", "emoji_events").on(
            "click",
            lambda: ui.navigate.to("/achievements"),
        )

        nav_button("Profile", "person").on(
            "click",
            lambda: ui.navigate.to("/profile"),
        )

        nav_button("Log out", "logout").on("click", log_out)

        @ui.refreshable
        def show_suggestions(search_text=""):
            if search_text:
                matching_decks = [
                    deck_name for deck_name in decks
                    if search_text.lower()
                    in deck_name.lower()
                ]

                matching_cards = search_cards(search_text)

                matching_decks.sort(
                    key=lambda name: (
                        not name.lower().startswith(
                            search_text.lower()
                        ),
                        name.lower(),
                    )
                )

                if matching_decks or matching_cards:
                    with ui.column().classes(
                        "w-full px-4 py-2 gap-1"
                    ):
                        for deck_name in matching_decks:
                            with ui.row().classes(
                                "w-full items-center gap-2 p-2 "
                                "cursor-pointer hover:bg-gray-100"
                            ).on(
                                "click",
                                lambda e, name=deck_name:
                                    search.set_value(name),
                            ):
                                ui.icon("search", size="sm")
                                ui.html(
                                    highlight_match(
                                        deck_name, search_text
                                    ),
                                    sanitize=False,
                                )

                        for card in matching_cards:
                            with ui.row().classes(
                                "w-full items-center gap-2 p-2 "
                                "cursor-pointer hover:bg-gray-100"
                            ).on(
                                "click",
                                lambda e, question=card["question"]:
                                    search.set_value(question),
                            ):
                                ui.icon(
                                    "description", size="sm"
                                )

                                with ui.column().classes("gap-0"):
                                    ui.html(
                                        highlight_match(
                                            card["question"],
                                            search_text,
                                        ),
                                        sanitize=False,
                                    )
                                    ui.label(
                                        f"Deck: {card['deck']}"
                                    ).classes(
                                        f"text-xs text-[{MUTED}]"
                                    )

        search.on_value_change(
            lambda e: (
                show_suggestions.refresh(e.value or ""),
                display_decks.refresh(e.value or ""),
            )
        )

        show_suggestions()


# Main column
def main_column():
    with ui.column().classes(
        f"w-full max-w-xl min-h-screen gap-0 "
        f"border-x border-[{BORDER}]"
    ):
        study_dashboard()

        ui.separator()

        ui.label("My Decks").classes(
            f"w-full text-xl font-bold p-4 "
            f"border-b border-[{BORDER}]"
        )

        display_decks()


# Home page
@ui.page("/")
def home():
    user_id = require_login()
    if user_id is None:
        return
    try:
        with engine.connect() as conn:
            restore_user_decks(conn, user_id, decks)
            restore_study_data(conn, user_id, progress, study_days)
    except Exception as e:
        print("Database loading error:", repr(e))
        ui.notify("Could not load saved decks", color="negative")

    ui.colors(primary=BLUE, negative=NEGATIVE)
    ui.query("body").classes(
        f"bg-white text-[{TEXT}]"
    )

    ui.query(".nicegui-content").classes("p-0")

    with ui.row().classes(
        "w-full justify-center no-wrap gap-0"
    ):
        sidebar()
        main_column()
