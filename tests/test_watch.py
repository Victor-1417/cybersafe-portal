from datetime import datetime, timedelta

from app.models import WatchProgress
from app.topics.watch import apply_update, clean, merge_intervals, reset_for_rewatch, total


def test_merge_overlapping_and_touching():
    assert merge_intervals([[10, 20], [0, 5], [15, 30], [30.3, 40]]) == [[0, 5], [10, 40]]
    assert total(merge_intervals([[0, 10], [0, 10]])) == 10


def test_clean_rejects_bad_input_and_clamps():
    assert clean("nope", 100) == []
    assert clean([[5, 2], ["x", 3], [1], [-10, 20], [90, 500], [float("nan"), 3]], 100) == [[0, 20], [90, 100]]


def _wp(seconds_ago):
    return WatchProgress(user_id=1, video_id=1, track="core", cycle_no=1, intervals=[],
                         watched_s=0, pct=0, total_watched_s=0,
                         last_update=datetime.utcnow() - timedelta(seconds=seconds_ago))


def test_normal_viewing_counts():
    wp = _wp(60)
    apply_update(wp, [[0, 50]], 100, 0.85)
    assert wp.pct == 0.5 and wp.reached_at is None


def test_forged_full_watch_is_capped_by_clock():
    wp = _wp(0)  # page just opened, claims the whole video was watched
    apply_update(wp, [[0, 100]], 100, 0.85)
    assert wp.watched_s <= 7 and wp.pct < 0.1


def test_threshold_reached_and_reset():
    wp = _wp(120)
    apply_update(wp, [[0, 90]], 100, 0.85)
    assert wp.pct == 0.9 and wp.reached_at is not None
    reset_for_rewatch(wp)
    assert wp.pct == 0 and wp.intervals == [] and wp.cycle_no == 2 and wp.reached_at is None
    assert wp.total_watched_s == 90  # analytics keep the history


def test_rewatching_same_part_does_not_add():
    wp = _wp(300)
    apply_update(wp, [[0, 40]], 100, 0.85)
    apply_update(wp, [[0, 40], [10, 30]], 100, 0.85)
    assert wp.watched_s == 40
