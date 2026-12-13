"""Rate limits and login locks stored in the database.

hit(key, limit, window, lock) counts one event. When `limit` events happen inside `window`
seconds the key is locked for `lock` seconds; with escalate=True every further lock doubles
(up to one hour). wait(key) says how many seconds a key is still locked for.
"""
from datetime import datetime, timedelta

from flask import request
from sqlalchemy.exc import IntegrityError

from . import db
from .models import Throttle

MAX_LOCK = 3600


def client_ip():
    return request.remote_addr or "unknown"


def _row(key):
    row = Throttle.query.filter_by(key=key).first()
    if row is None:
        row = Throttle(key=key, count=0, window_start=datetime.utcnow(), strikes=0)
        db.session.add(row)
        try:
            db.session.flush()
        except IntegrityError:          # another request created it at the same moment
            db.session.rollback()
            row = Throttle.query.filter_by(key=key).one()
    return row


def wait(key, now=None):
    now = now or datetime.utcnow()
    row = Throttle.query.filter_by(key=key).first()
    if row and row.locked_until and row.locked_until > now:
        return int((row.locked_until - now).total_seconds()) + 1
    return 0


def hit(key, limit, window, lock, escalate=False, now=None):
    """Count one event; return the lock time in seconds if this event reached the limit."""
    now = now or datetime.utcnow()
    row = _row(key)
    if (now - row.window_start).total_seconds() > window:
        row.count, row.window_start = 0, now
        if escalate and row.strikes and (now - row.updated_at).total_seconds() > 86400:
            row.strikes = 0             # a quiet day forgives earlier locks
    row.count += 1
    row.updated_at = now
    locked = 0
    if row.count >= limit:
        locked = min(MAX_LOCK, lock * (2 ** row.strikes)) if escalate else lock
        row.locked_until = now + timedelta(seconds=locked)
        row.count, row.window_start = 0, now
        if escalate:
            row.strikes += 1
    db.session.commit()
    return locked


def allow(key, limit, window, now=None):
    """For counted actions (emails): True if this event is within the limit, and count it."""
    if wait(key, now):
        return False
    hit(key, limit, window, window, now=now)
    return True


def clear(key):
    Throttle.query.filter_by(key=key).delete()
    db.session.commit()


def cleanup(older_than_days=2):
    cutoff = datetime.utcnow() - timedelta(days=older_than_days)
    n = Throttle.query.filter(Throttle.updated_at < cutoff).delete()
    db.session.commit()
    return n
