"""The learner journey: which stage is unlocked, and the pass state of each topic.

Core track: basic lessons -> basic quiz -> recommendations -> basic topic videos (video >= 85% +
quiz > 60%) -> advanced topics (same rule) -> simulation (> 60%) -> certificate.
Renewal track (f"r{renewal.id}"): renewal topics -> renewal simulation -> renewed certificate.
"""
from datetime import datetime

from flask import current_app, url_for

from . import db
from .models import (Certificate, QuizAttempt, Renewal, SimulationAttempt, Topic,
                     TopicProgress, WatchProgress)
from .progress import quiz_unlocked, submitted_attempts, topic_statuses

CORE = "core"


def topics(level):
    return Topic.query.filter_by(level=level).order_by(Topic.order).all()


def active_renewal(user_id):
    return (Renewal.query.filter_by(user_id=user_id, completed_at=None)
            .order_by(Renewal.started_at.desc()).first())


def track_for(user_id, topic):
    """Renewal topics belong to the learner's open renewal; everything else is the core track."""
    if topic.level == "renewal":
        r = active_renewal(user_id)
        return r.track if r else None
    return CORE


def topic_progress(user_id, topic_id, track):
    return TopicProgress.query.filter_by(user_id=user_id, topic_id=topic_id, track=track).first()


def watch_progress(user_id, video_id, track, create=False):
    wp = WatchProgress.query.filter_by(user_id=user_id, video_id=video_id, track=track).first()
    if wp is None and create:
        wp = WatchProgress(user_id=user_id, video_id=video_id, track=track, intervals=[],
                           last_update=datetime.utcnow())
        db.session.add(wp)
        db.session.flush()
    return wp


def is_passed(user_id, topic, track):
    tp = topic_progress(user_id, topic.id, track)
    return bool(tp and tp.passed_at)


def topic_state(user_id, topic, track):
    """Everything a topic card or page needs."""
    video = topic.video
    wp = watch_progress(user_id, video.id, track) if video else None
    tp = topic_progress(user_id, topic.id, track)
    threshold = current_app.config["WATCH_THRESHOLD"]
    pct = wp.pct if wp else 0.0
    passed = bool(tp and tp.passed_at)
    if passed:
        status, css = "Passed", "g"
    elif wp and wp.pct >= threshold:
        status, css = "Quiz unlocked", "y"
    elif wp and wp.watched_s > 0:
        status, css = "Watching", "y"
    else:
        status, css = "Not started", ""
    return {"topic": topic, "video": video, "wp": wp, "tp": tp, "pct": pct,
            "unlocked": passed or pct >= threshold, "passed": passed,
            "attempts": tp.attempts if tp else 0, "best": tp.best_score if tp else None,
            "cycle": wp.cycle_no if wp else 1, "status": status, "css": css}


# ------------------------------------------------------------------ stage gates (core track)
def basic_quiz_done(user_id):
    return bool(submitted_attempts(user_id))


def videos_unlocked(user_id):
    return basic_quiz_done(user_id)


def all_passed(user_id, level, track=CORE):
    ts = topics(level)
    return bool(ts) and all(is_passed(user_id, t, track) for t in ts)


def advanced_unlocked(user_id):
    return videos_unlocked(user_id) and all_passed(user_id, "basic")


def simulation_unlocked(user_id):
    return advanced_unlocked(user_id) and all_passed(user_id, "advanced")


def topic_accessible(user_id, topic):
    if topic.level == "basic":
        return videos_unlocked(user_id)
    if topic.level == "advanced":
        return advanced_unlocked(user_id)
    if topic.level == "renewal":
        return active_renewal(user_id) is not None
    return False


def first_certificate(user_id):
    return (Certificate.query.filter_by(user_id=user_id, kind="initial")
            .order_by(Certificate.issue_date).first())


def latest_certificate(user_id):
    return (Certificate.query.filter_by(user_id=user_id)
            .order_by(Certificate.issue_date.desc(), Certificate.id.desc()).first())


def journey(user_id):
    """Ordered steps for the dashboard stepper: label, detail, url, state (done/current/locked)."""
    rows = topic_statuses(user_id)
    lessons_done = sum(r["done"] for r in rows)
    basic = topics("basic")
    adv = topics("advanced")
    basic_passed = sum(is_passed(user_id, t, CORE) for t in basic)
    adv_passed = sum(is_passed(user_id, t, CORE) for t in adv)
    cert = first_certificate(user_id)
    sims = SimulationAttempt.query.filter_by(user_id=user_id, track=CORE).filter(
        SimulationAttempt.submitted_at.isnot(None)).count()

    steps = [
        {"key": "lessons", "label": "Basic Learning", "detail": f"{lessons_done} of {len(rows)} lessons",
         "url": url_for("learning.index"), "done": rows and lessons_done == len(rows), "open": True},
        {"key": "quiz", "label": "Basic Quiz", "detail": "Taken" if basic_quiz_done(user_id) else "20 questions",
         "url": url_for("quiz.start"), "done": basic_quiz_done(user_id), "open": quiz_unlocked(user_id)},
        {"key": "ai", "label": "AI Recommended", "detail": "Weak topics first",
         "url": url_for("recommend.index"), "done": basic_quiz_done(user_id), "open": basic_quiz_done(user_id)},
        {"key": "videos", "label": "Topic Videos", "detail": f"{basic_passed} of {len(basic)} passed",
         "url": url_for("topics.index"), "done": basic and basic_passed == len(basic),
         "open": videos_unlocked(user_id)},
        {"key": "advanced", "label": "Advanced Topics", "detail": f"{adv_passed} of {len(adv)} passed",
         "url": url_for("topics.index", _anchor="advanced"), "done": adv and adv_passed == len(adv),
         "open": advanced_unlocked(user_id)},
        {"key": "sim", "label": "Scam Simulation", "detail": "Passed" if cert else (f"{sims} tries" if sims else "5 scenarios"),
         "url": url_for("simulation.index"), "done": cert is not None, "open": simulation_unlocked(user_id)},
        {"key": "cert", "label": "Certificate", "detail": cert.code if cert else "Valid 6 months",
         "url": url_for("certs.index"), "done": cert is not None, "open": cert is not None},
    ]
    current_found = False
    for s in steps:
        if s["done"]:
            s["state"] = "done"
        elif s["open"] and not current_found:
            s["state"] = "current"
            current_found = True
        elif s["open"]:
            s["state"] = "open"
        else:
            s["state"] = "locked"
    return steps
