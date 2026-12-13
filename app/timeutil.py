"""The portal's own clock. Servers (Render) run on UTC, but certificate dates and the
daily reminder time follow the portal's time zone (India by default)."""
from datetime import date, datetime
from zoneinfo import ZoneInfo

from flask import current_app, has_app_context

DEFAULT_TZ = "Asia/Kolkata"


def tz(name=None):
    if name is None and has_app_context():
        name = current_app.config.get("TIMEZONE")
    return ZoneInfo(name or DEFAULT_TZ)


def local_now():
    return datetime.now(tz())


def local_today():
    return local_now().date()
