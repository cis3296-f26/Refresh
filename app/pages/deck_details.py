from urllib.parse import unquote

from nicegui import ui

from app.auth import current_user_id, require_login
from app.card_actions import add_card_dialog, delete_card_dialog, edit_card_dialog
from app.clustering import ClusterNode, cluster_cards
from app.colors import BLUE, BORDER, MUTED, NEGATIVE, TEXT
from app.components import nav_button, progress_indicator
from app.db import engine
from app.deck_actions import delete_deck_dialog
from app.deck_storage import update_saved_deck
from app.store import decks


@ui.page("/deck_details/{deck_name}")
def card_details(deck_name: str):
    deck_name = unquote(deck_name)
    if require_login() is None:
        return

    ui.colors(primary=BLUE, negative=NEGATIVE)
    ui.query("body").classes(f"bg-white text-[{TEXT}]")
    ui.query(".nicegui-content").classes("p-0")

    with ui.row().classes("w-full justify-center no-wrap gap-0"):
        sidebar()
        with ui.column().classes(f"w-full max-w-4xl min-h-screen gap-0 border-x border-[{BORDER}]"):
            search = ui.input("Search cards...", placeholder="Type to search...").classes("w-full px-8 pt-6")
            search.on_value_change(lambda e: display_cards.refresh(deck_name, e.value or ""))
            display_cards(deck_name)


# Left sidebar: logo and action buttons
def sidebar():
    with ui.column().classes("w-52 sticky top-0 h-screen p-3 gap-1"):
        ui.icon("style", size="lg").classes(f"text-[{BLUE}] m-3")
        nav_button("Home", "home").on("click", lambda: ui.navigate.to("/"))


def _render_card(deck_name: str, cards: list[dict], card_idx: int):
    card = cards[card_idx]
    with ui.card().classes(f"w-full p-4 gap-2 rounded-xl border border-[{BORDER}]"):
        with ui.column().classes("w-full items-start justify-between no-wrap gap-4"):
            with ui.column().classes("gap-1 flex-1"):
                ui.label(card["question"]).classes("text-md font-large")
                ui.label(card["answer"]).classes("text-sm text-gray-500")
            with ui.row().classes("gap-1 shrink-0 justify-end"):
                edit_button = ui.button(
                    icon="edit",
                    on_click=lambda idx=card_idx: edit_card_dialog(
                        deck_name, idx, display_cards.refresh
                    ),
                ).props("flat round dense size=sm").classes(
                    "text-blue-500 hover:bg-blue-50"
                )
                edit_button.tooltip("Edit Card")

                delete_button = ui.button(
                    icon="delete",
                    color="negative",
                    on_click=lambda idx=card_idx: delete_card_dialog(
                        deck_name, idx, display_cards.refresh
                    ),
                ).props("flat round dense size=sm").classes(
                    "hover:bg-red-50"
                )
                delete_button.tooltip("Delete Card")

def _render_flat_grid(
    deck_name: str,
    cards: list[dict],
    visible_indices: list[int],
    query: str,
):
    with ui.grid(columns=3).classes("w-full items-start justify-center p-4 gap-4") as grid:
        if not query:
            grid.make_sortable(
                on_end=lambda e, idxs=visible_indices: reorder_cards(
                    deck_name, e, idxs
                )
            )
        for idx in visible_indices:
            _render_card(deck_name, cards, idx)


def _render_cluster(
    deck_name: str,
    cards: list[dict],
    node: ClusterNode,
    id_to_index: dict[int, int],
    matching_indices: set[int],
    query: str,
):
    visible_indices = [
        id_to_index[cid]
        for cid in node.card_ids
        if cid in id_to_index and id_to_index[cid] in matching_indices
    ]
    if not visible_indices:
        return

    header = f"{node.name} ({len(visible_indices)})"
    with ui.expansion(header, value=True).classes(
        f"w-full rounded-xl border border-[{BORDER}]"
    ):
        if node.children:
            with ui.column().classes("w-full p-4 gap-4"):
                for child in node.children:
                    _render_cluster(
                        deck_name, cards, child, id_to_index, matching_indices, query
                    )
        else:
            _render_flat_grid(deck_name, cards, visible_indices, query)

@ui.refreshable
def display_cards(deck_name: str, search_text: str = ""):
    ui.label(f"Cards in {deck_name}").classes(
        f"w-full text-xl font-bold p-4 border-b border-[{BORDER}]"
    )
    cards = decks.get(deck_name, [])
    query = (search_text or "").strip().lower()

    matching_indices = {
        i
        for i, card in enumerate(cards)
        if not query
        or query in card["question"].lower()
        or query in card["answer"].lower()
    }

    with ui.column().classes("w-full p-8 gap-6"):
        if not cards:
            with ui.column().classes("w-full items-center p-8 gap-6"):
                ui.label("No cards yet").classes("text-3xl font-extrabold")
                ui.label("Create a card to start studying.").classes(f"text-[{MUTED}]")
        elif not matching_indices:
            with ui.column().classes("w-full items-center p-8 gap-2"):
                ui.label("No matching cards").classes("text-xl font-bold")
                ui.label("Try a different search term.").classes(f"text-[{MUTED}]")
        else:
            id_to_index = {card.get("id", i): i for i, card in enumerate(cards)}
            try:
                nodes = cluster_cards(cards)
            except ValueError:
                nodes = []
            if nodes:
                for node in nodes:
                    _render_cluster(
                        deck_name, cards, node, id_to_index, matching_indices, query
                    )
            else:
                visible_indices = [i for i in range(len(cards)) if i in matching_indices]
                _render_flat_grid(deck_name, cards, visible_indices, query)

        ui.button(
            "Add Card",
            icon="add",
            on_click=lambda: add_card_dialog(deck_name, cards, display_cards.refresh),
        ).props("rounded no-caps unelevated").classes(
            "w-full mt-3 text-sm font-bold py-2"
        )

        # The deck is gone after deleting it, so go back to the dashboard
        ui.button(
            "Delete deck",
            icon="delete",
            color="negative",
            on_click=lambda: delete_deck_dialog(lambda: ui.navigate.to("/"), deck_name),
        ).props("rounded no-caps flat").classes("w-full text-sm font-bold py-2")


def reorder_cards(deck_name: str, event, category_indices: list[int]):
    cards = decks.get(deck_name, [])

    if not (
        0 <= event.old_index < len(category_indices)
        and 0 <= event.new_index < len(category_indices)
    ):
        return

    global_old = category_indices[event.old_index]
    global_new = category_indices[event.new_index]

    updated_cards = cards.copy()
    card = updated_cards.pop(global_old)
    updated_cards.insert(global_new, card)

    user_id = current_user_id()
    if user_id is None:
        ui.navigate.to("/login")
        return

    try:
        with engine.begin() as conn:
            update_saved_deck(
                conn,
                user_id,
                deck_name,
                updated_cards,
            )
    except Exception as e:
        print("Database reorder error:", repr(e))
        ui.notify("Could not save card order", color="negative")
        display_cards.refresh(deck_name)
        return

    cards[:] = updated_cards

    ui.notify("Cards reordered successfully!", color="positive")
    display_cards.refresh(deck_name)