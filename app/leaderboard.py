from sqlalchemy import func, select

from app.db import cards, decks, review_logs, users
from app.friend_storage import list_friends, study_days_for
from app.streak import current_streak


# Cards reviewed by each user id: {user_id: count}
def cards_studied_for(conn, user_ids):
    counts = {user_id: 0 for user_id in user_ids}
    if not counts:
        return counts
    rows = conn.execute(
        select(decks.c.user_id, func.count(review_logs.c.id))
        .join(cards, cards.c.id == review_logs.c.card_id)
        .join(decks, decks.c.id == cards.c.deck_id)
        .where(decks.c.user_id.in_(list(counts)))
        .group_by(decks.c.user_id)
    ).all()
    for user_id, count in rows:
        counts[user_id] = count
    return counts


# The user and their friends, ranked by streak, then cards studied
def leaderboard(conn, user_id, today):
    me = conn.execute(
        select(users.c.id, users.c.username, users.c.display_name).where(users.c.id == user_id)
    ).one()
    people = [{"id": me.id, "username": me.username, "name": me.display_name}]
    people += list_friends(conn, user_id)

    ids = [p["id"] for p in people]
    days = study_days_for(conn, ids)
    studied = cards_studied_for(conn, ids)

    for p in people:
        p["streak"] = current_streak(days[p["id"]], today)
        p["cards"] = studied[p["id"]]
        p["is_me"] = p["id"] == user_id

    people.sort(key=lambda p: (-p["streak"], -p["cards"], p["username"]))
    for rank, p in enumerate(people, start=1):
        p["rank"] = rank
    return people
