"""Self-service account details for the authenticated customer or operator."""

import re
from urllib.parse import unquote

from src.config import get_settings
from src.gsm.auth import GsmError, public_user


def read_profile(db, user):
    confirmed = None
    if user["role"] == "CUSTOMER":
        confirmed = db.execute(
            "SELECT count(*) AS total FROM bookings WHERE customer_id=%s AND status='CONFIRMED'", (user["id"],)
        ).fetchone()["total"]
    return {
        "user": public_user(user),
        "email": user["email_otp_address"] or user["email"],
        "booked_trip_count": confirmed,
    }


def _check_avatar(url):
    cloud = re.escape(get_settings().vite_cloudinary_cloud_name)
    # Persist only direct, versioned raster assets delivered by this project's image cloud.
    match = re.fullmatch(
        rf"https://res\.cloudinary\.com/{cloud}/image/upload/v[0-9]+/([^?#\\]+\.(?:jpe?g|png|webp))", url,
        flags=re.ASCII,
    )
    if match:
        path = unquote(match.group(1))
        if all(part not in {"", ".", ".."} for part in path.split("/")) and "\\" not in path and path.isprintable():
            return
    raise GsmError(422, "VALIDATION_ERROR", "Choose an uploaded profile image.", "CLARIFY")


def update_profile(db, actor, body):
    name = body.get("display_name")
    if name is not None:
        name = name.strip()
        if not name or not name.isprintable():
            raise GsmError(422, "VALIDATION_ERROR", "Enter a display name.", "CLARIFY")
    avatar = body.get("avatar_url")
    if avatar is not None:
        _check_avatar(avatar)
    user = db.execute(
        """UPDATE users SET display_name=COALESCE(%s,display_name), avatar_url=COALESCE(%s,avatar_url),
                  updated_at=now() WHERE id=%s RETURNING *""",
        (name, avatar, actor["id"]),
    ).fetchone()
    return read_profile(db, user)
