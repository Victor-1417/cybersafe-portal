"""Server-side watch tracking.

The browser reports the intervals of the video that were actually played (seeking does not
create an interval). The server merges them with what it already has, clamps them to the real
video length, and rejects implausible jumps (more new viewing than wall-clock time allows).
"""
from datetime import datetime

# Allow up to 2x playback plus some slack for network delay between reports.
SPEED_ALLOWANCE = 2.2
SLACK_S = 6.0


def merge_intervals(intervals):
    """Sort and merge overlapping or touching [start, end] intervals."""
    items = sorted([a, b] for a, b in intervals if b > a)
    merged = []
    for a, b in items:
        if merged and a <= merged[-1][1] + 0.5:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return merged


def total(intervals):
    return sum(b - a for a, b in intervals)


def clean(raw, duration):
    """Validate client intervals: pairs of numbers, clamped to [0, duration]."""
    out = []
    if not isinstance(raw, list):
        return out
    for item in raw[:200]:
        if not isinstance(item, (list, tuple)) or len(item) != 2:
            continue
        try:
            a, b = float(item[0]), float(item[1])
        except (TypeError, ValueError):
            continue
        if a != a or b != b:  # NaN
            continue
        a, b = max(0.0, min(a, duration)), max(0.0, min(b, duration))
        if b > a:
            out.append([round(a, 2), round(b, 2)])
    return out


def apply_update(wp, raw, duration, threshold, now=None):
    """Merge new intervals into WatchProgress `wp`. Returns the seconds of new viewing accepted."""
    now = now or datetime.utcnow()
    new = clean(raw, duration)
    current = merge_intervals(wp.intervals or [])
    before = total(current)
    elapsed = max(0.0, (now - (wp.last_update or now)).total_seconds())
    budget = elapsed * SPEED_ALLOWANCE + SLACK_S

    for a, b in sorted(new):
        trial = merge_intervals(current + [[a, b]])
        gain = total(trial) - total(current)
        if gain <= budget:
            current, budget = trial, budget - gain
        else:
            if budget > 0.5:
                current = merge_intervals(current + [[a, a + budget]])
            break

    watched = min(total(current), duration)
    gained = max(0.0, watched - before)
    wp.intervals = [[round(a, 2), round(b, 2)] for a, b in current]
    wp.watched_s = round(watched, 2)
    wp.pct = round(watched / duration, 4) if duration else 0.0
    wp.total_watched_s = round((wp.total_watched_s or 0) + gained, 2)
    wp.last_update = now
    if wp.pct >= threshold and wp.reached_at is None:
        wp.reached_at = now
    return gained


def reset_for_rewatch(wp):
    """After a failed quiz the learner must watch 85% again in a new cycle."""
    wp.cycle_no = (wp.cycle_no or 1) + 1
    wp.intervals = []
    wp.watched_s = 0.0
    wp.pct = 0.0
    wp.reached_at = None
    wp.last_update = datetime.utcnow()
