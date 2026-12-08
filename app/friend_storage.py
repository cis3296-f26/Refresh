from datetime import datetime

from sqlalchemy import and_, delete, insert, or_, select, update

from app.db import friendships, study_days, users


# Shown whether or not the username exists, so nobody can use this to find usernames
REQUEST_SENT = "Friend request sent"


# The row between two users, in either direction, or None
def _find_row(conn, a, b):
    return conn.execute(
        select(friendships).where(
            or_(
                and_(friendships.c.requester_id == a, friendships.c.addressee_id == b),
                and_(friendships.c.requester_id == b, friendships.c.addressee_id == a),
            )
        )
    ).one_or_none()


# Send a friend request by username. Returns (ok, message).
def send_request(conn, user_id, username):
    # Usernames are stored in lowercase at signup, so match the same way here
    username = (username or "").strip().lower()
    if not username:
        return False, "Enter a username"

    other_id = conn.execute(
        select(users.c.id).where(users.c.username == username)
    ).scalar_one_or_none()

    if other_id is None:
        return False, "No user with that username exists"
    if other_id == user_id:
        return False, "You can't add yourself"

    row = _find_row(conn, user_id, other_id)
    if row is None:
        conn.execute(
            insert(friendships).values(
                requester_id=user_id,
                addressee_id=other_id,
                status="pending",
                created=datetime.now(),
            )
        )
        return True, REQUEST_SENT

    if row.status == "accepted":
        return False, "You are already friends"
    if row.requester_id == user_id:
        return False, "You already sent a request to this user"

    # They already asked us, so asking back just accepts it
    accept_request(conn, user_id, other_id)
    return True, "You are now friends"


# Accept a pending request that `requester_id` sent to `user_id`
def accept_request(conn, user_id, requester_id):
    result = conn.execute(
        update(friendships)
        .where(
            friendships.c.requester_id == requester_id,
            friendships.c.addressee_id == user_id,
            friendships.c.status == "pending",
        )
        .values(status="accepted")
    )
    return result.rowcount > 0


# Decline a request, cancel one you sent, or unfriend. Works in either direction.
def remove_friendship(conn, user_id, other_id):
    conn.execute(
        delete(friendships).where(
            or_(
                and_(friendships.c.requester_id == user_id, friendships.c.addressee_id == other_id),
                and_(friendships.c.requester_id == other_id, friendships.c.addressee_id == user_id),
            )
        )
    )


# Accepted friends: [{"id", "username", "name"}, ...] sorted by username
def list_friends(conn, user_id):
    rows = conn.execute(
        select(users.c.id, users.c.username, users.c.display_name)
        .join(
            friendships,
            or_(
                and_(friendships.c.requester_id == user_id, friendships.c.addressee_id == users.c.id),
                and_(friendships.c.addressee_id == user_id, friendships.c.requester_id == users.c.id),
            ),
        )
        .where(friendships.c.status == "accepted")
        .order_by(users.c.username)
    ).all()
    return [{"id": r.id, "username": r.username, "name": r.display_name} for r in rows]


# People who asked to be friends with `user_id` and are waiting for an answer
def list_incoming(conn, user_id):
    rows = conn.execute(
        select(users.c.id, users.c.username, users.c.display_name)
        .join(friendships, friendships.c.requester_id == users.c.id)
        .where(
            friendships.c.addressee_id == user_id,
            friendships.c.status == "pending",
        )
        .order_by(users.c.username)
    ).all()
    return [{"id": r.id, "username": r.username, "name": r.display_name} for r in rows]


# Days studied for each user id: {user_id: {date, ...}}
def study_days_for(conn, user_ids):
    days = {user_id: set() for user_id in user_ids}
    if not days:
        return days
    rows = conn.execute(
        select(study_days.c.user_id, study_days.c.day).where(
            study_days.c.user_id.in_(list(days))
        )
    ).all()
    for row in rows:
        days[row.user_id].add(row.day)
    return days
