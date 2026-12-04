
from app.streak import longest_streak


ACHIEVEMENTS = [
    ("first_deck", "First Deck",
     "Have at least one flashcard deck",
     "create_new_folder", "decks", 1),

    ("deck_collector", "Deck Collector",
     "Have 5 flashcard decks",
     "collections_bookmark", "decks", 5),

    ("first_steps", "First Steps",
     "Review your first flashcard",
     "school", "studied", 1),

    ("brain_boost", "Brain Boost",
     "Review 50 different flashcards",
     "psychology", "studied", 50),

    ("memory_master", "Memory Master",
     "Review 100 different flashcards",
     "emoji_events", "studied", 100),

    ("on_a_roll", "On a Roll",
     "Reach a 3-day study streak",
     "local_fire_department", "streak", 3),

    ("dedicated_learner", "Dedicated Learner",
     "Reach a 7-day study streak",
     "bolt", "streak", 7),

    ("unstoppable", "Unstoppable",
     "Reach a 30-day study streak",
     "military_tech", "streak", 30),
]


def get_achievements(total_decks, total_studied, best_streak):
    stats = {
        "decks": total_decks,
        "studied": total_studied,
        "streak": best_streak,
    }

    results = []

    for achievement in ACHIEVEMENTS:
        badge_id, name, description, icon, metric, target = achievement

        current = max(0, stats[metric])

        results.append({
            "id": badge_id,
            "name": name,
            "description": description,
            "icon": icon,
            "metric": metric,
            "target": target,
            "current": min(current, target),
            "progress": min(current / target, 1.0),
            "unlocked": current >= target,
        })

    return results


def calculate_user_achievements(decks, study_days):
    total_decks = len(decks)

    total_studied = sum(
        1
        for cards in decks.values()
        for card in cards
        if isinstance(card.get("fsrs"), dict)
        and card["fsrs"].get("last_review")
    )

    best_streak = longest_streak(study_days)

    return get_achievements(
        total_decks,
        total_studied,
        best_streak,
    )
