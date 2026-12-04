
from nicegui import ui

from app.achievements import calculate_user_achievements
from app.auth import log_out, require_login
from app.colors import BLUE, BORDER, MUTED, NEGATIVE, TEXT
from app.components import nav_button
from app.db import engine
from app.deck_storage import restore_user_decks
from app.study_storage import restore_study_data


def achievement_card(achievement):
    unlocked = achievement["unlocked"]

    icon_color = (
        f"text-[{BLUE}]"
        if unlocked
        else "text-gray-400"
    )

    icon_background = (
        "bg-blue-50"
        if unlocked
        else "bg-gray-100"
    )

    with ui.card().classes(
        f"w-full p-4 gap-2 rounded-xl "
        f"border border-[{BORDER}] "
        "shadow-sm hover:shadow-md "
        "transition-shadow items-center"
    ):
        with ui.element("div").classes(
            f"w-16 h-16 rounded-full "
            f"{icon_background} flex "
            "items-center justify-center"
        ):
            ui.icon(
                achievement["icon"],
                size="36px",
            ).classes(icon_color)

        ui.label(
            achievement["name"]
        ).classes(
            "text-lg font-bold text-center"
        )

        ui.label(
            achievement["description"]
        ).classes(
            f"text-sm text-[{MUTED}] text-center"
        )

        if unlocked:
            with ui.row().classes(
                "items-center gap-1"
            ):
                ui.icon(
                    "check_circle",
                    size="sm",
                ).classes("text-green-600")

                ui.label("Unlocked").classes(
                    "text-green-600 text-sm font-semibold"
                )

        else:
            with ui.row().classes(
                "items-center gap-1"
            ):
                ui.icon(
                    "lock",
                    size="sm",
                ).classes("text-gray-400")

                ui.label("Locked").classes(
                    "text-gray-500 text-sm"
                )

        ui.linear_progress(
            value=achievement["progress"],
            show_value=False,
        ).props("rounded").classes("w-full")

        ui.label(
            f"{achievement['current']} "
            f"/ {achievement['target']}"
        ).classes(
            f"text-xs text-[{MUTED}]"
        )


def achievement_summary(achievements):
    total = len(achievements)

    unlocked = sum(
        achievement["unlocked"]
        for achievement in achievements
    )

    percentage = round(
        unlocked / total * 100
    ) if total else 0

    with ui.card().classes(
        f"w-full p-5 rounded-xl gap-3 "
        f"border border-[{BORDER}] shadow-sm"
    ):
        with ui.row().classes(
            "w-full items-center justify-between"
        ):
            with ui.row().classes(
                "items-center gap-2"
            ):
                ui.icon(
                    "emoji_events",
                    size="md",
                ).classes(f"text-[{BLUE}]")

                ui.label(
                    "Achievement Progress"
                ).classes(
                    "text-lg font-semibold"
                )

            ui.label(
                f"{unlocked} of {total} unlocked"
            ).classes(
                f"text-sm font-semibold text-[{BLUE}]"
            )

        ui.linear_progress(
            value=unlocked / total if total else 0,
            show_value=False,
        ).props("rounded").classes("w-full")

        ui.label(
            f"{percentage}% completed"
        ).classes(
            f"text-sm text-[{MUTED}]"
        )


def achievements_sidebar():
    with ui.column().classes(
        "w-52 sticky top-0 h-screen p-3 gap-1"
    ):
        ui.icon("style", size="lg").classes(
            f"text-[{BLUE}] m-3"
        )

        nav_button("Decks", "home").on(
            "click",
            lambda: ui.navigate.to("/"),
        )

        nav_button("Settings", "settings").on(
            "click",
            lambda: ui.navigate.to("/settings"),
        )

        nav_button("Friends", "group").on(
            "click",
            lambda: ui.navigate.to("/friends"),
        )

        nav_button(
            "Achievements",
            "emoji_events",
        ).classes(
            "bg-blue-50"
        ).on(
            "click",
            lambda: ui.navigate.to("/achievements"),
        )

        nav_button("Profile", "person").on(
            "click",
            lambda: ui.navigate.to("/profile"),
        )

        nav_button("Log out", "logout").on(
            "click",
            log_out,
        )


@ui.page("/achievements")
def achievements_page():
    user_id = require_login()

    if user_id is None:
        return

    user_decks = {}
    user_progress = {}
    user_study_days = set()

    ui.colors(
        primary=BLUE,
        negative=NEGATIVE,
    )

    ui.query("body").classes(
        f"bg-white text-[{TEXT}]"
    )

    ui.query(".nicegui-content").classes("p-0")

    try:
        with engine.connect() as conn:
            restore_user_decks(
                conn,
                user_id,
                user_decks,
            )

            restore_study_data(
                conn,
                user_id,
                user_progress,
                user_study_days,
            )

    except Exception as e:
        print("Achievement loading error:", repr(e))

        ui.notify(
            "Could not load achievements",
            color="negative",
        )

        ui.button(
            "Return to dashboard",
            on_click=lambda: ui.navigate.to("/"),
        )

        return

    achievements = calculate_user_achievements(
        user_decks,
        user_study_days,
    )

    with ui.row().classes(
        "w-full justify-center no-wrap gap-0"
    ):
        achievements_sidebar()

        with ui.column().classes(
            f"w-full max-w-xl min-h-screen "
            f"gap-0 border-x border-[{BORDER}]"
        ):
            ui.label("Achievements").classes(
                f"w-full text-xl font-bold p-4 "
                f"border-b border-[{BORDER}]"
            )

            with ui.column().classes(
                "w-full p-5 gap-4"
            ):
                ui.label(
                    "Celebrate your progress!"
                ).classes(
                    "text-2xl font-bold"
                )

                ui.label(
                    "Unlock achievements by studying "
                    "consistently and reaching milestones."
                ).classes(
                    f"text-sm text-[{MUTED}]"
                )

                achievement_summary(achievements)

                ui.label(
                    "Your Badges"
                ).classes(
                    "text-lg font-semibold mt-2"
                )

                with ui.element("div").classes(
                    "grid grid-cols-1 sm:grid-cols-2 "
                    "w-full gap-3"
                ):
                    for achievement in achievements:
                        achievement_card(achievement)
