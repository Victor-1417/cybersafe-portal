import json
from datetime import datetime

from flask import abort, current_app, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from .. import db
from ..intelligence.recommender import latest as latest_recommendations
from ..journey import (CORE, active_renewal, advanced_unlocked, is_passed, simulation_unlocked,
                       topic_accessible, topic_progress, topic_state, topics, track_for,
                       videos_unlocked, watch_progress)
from ..models import QuizAttempt, Topic, TopicProgress, Video
from ..quiz.analysis import analyse_attempt
from ..quiz.scoring import create_topic_attempt, grade_attempt, open_topic_attempt, questions_for
from . import bp
from .watch import apply_update, reset_for_rewatch


def _topic_or_404(slug):
    topic = Topic.query.filter_by(slug=slug).first()
    if topic is None or topic.level not in ("basic", "advanced", "renewal"):
        abort(404)
    return topic


def _gate(topic):
    """Redirect target if the learner may not open this topic yet, else None."""
    if topic_accessible(current_user.id, topic):
        return None
    if topic.level == "basic":
        flash("Take the basic quiz first. Your result decides which video to watch first.", "info")
        return url_for("quiz.start")
    if topic.level == "advanced":
        flash("Pass all four basic topic videos to unlock the advanced topics.", "info")
        return url_for("topics.index")
    flash("Renewal topics open when you start renewing your certificate.", "info")
    return url_for("renewal.index")


@bp.route("/")
@login_required
def index():
    uid = current_user.id
    recs = {r.topic_id: r for r in latest_recommendations(uid)}
    basic = [topic_state(uid, t, CORE) for t in topics("basic")]
    # Recommended order: weakest topics first (Decision Tree output)
    order = {tid: i for i, tid in enumerate(recs)}
    basic.sort(key=lambda s: order.get(s["topic"].id, 99))
    advanced = [topic_state(uid, t, CORE) for t in topics("advanced")]
    return render_template("topics/index.html", basic=basic, advanced=advanced, recs=recs,
                           unlocked=videos_unlocked(uid), adv_unlocked=advanced_unlocked(uid),
                           sim_unlocked=simulation_unlocked(uid))


@bp.route("/<slug>")
@login_required
def topic(slug):
    t = _topic_or_404(slug)
    target = _gate(t)
    if target:
        return redirect(target)
    track = track_for(current_user.id, t)
    video = t.video
    if video is not None:
        wp = watch_progress(current_user.id, video.id, track, create=True)
        wp.last_update = datetime.utcnow()  # start of this viewing session (for the plausibility check)
        db.session.commit()
    state = topic_state(current_user.id, t, track)
    attempts = (QuizAttempt.query.filter_by(user_id=current_user.id, topic_id=t.id, track=track)
                .filter(QuizAttempt.submitted_at.isnot(None))
                .order_by(QuizAttempt.submitted_at.desc()).all())
    lesson = t.lessons[0] if t.lessons else None
    siblings = topics(t.level)
    idx = siblings.index(t)
    nxt = siblings[idx + 1] if idx + 1 < len(siblings) else None
    return render_template("topics/topic.html", t=t, s=state, track=track, attempts=attempts,
                           lesson=lesson, sections=json.loads(lesson.body_html) if lesson else [],
                           nxt=nxt, threshold=current_app.config["WATCH_THRESHOLD"],
                           pass_above=current_app.config["TOPIC_PASS_ABOVE"],
                           max_rate=current_app.config["MAX_PLAYBACK_RATE"],
                           in_progress=open_topic_attempt(current_user.id, t.id, track))


@bp.route("/api/watch/<int:video_id>", methods=["POST"])
@login_required
def api_watch(video_id):
    video = db.session.get(Video, video_id)
    if video is None:
        return jsonify(error="not found"), 404
    if not topic_accessible(current_user.id, video.topic):
        return jsonify(error="locked"), 403
    track = track_for(current_user.id, video.topic)
    data = request.get_json(silent=True) or {}
    wp = watch_progress(current_user.id, video.id, track, create=True)
    threshold = current_app.config["WATCH_THRESHOLD"]
    apply_update(wp, data.get("intervals"), video.duration_s, threshold)
    db.session.commit()
    passed = is_passed(current_user.id, video.topic, track)
    return jsonify(pct=wp.pct, watched=wp.watched_s, duration=video.duration_s,
                   intervals=wp.intervals, unlocked=passed or wp.pct >= threshold,
                   cycle=wp.cycle_no)


@bp.route("/<slug>/quiz", methods=["POST"])
@login_required
def begin_quiz(slug):
    t = _topic_or_404(slug)
    target = _gate(t)
    if target:
        return redirect(target)
    track = track_for(current_user.id, t)
    state = topic_state(current_user.id, t, track)
    if state["passed"]:
        flash(f"You have already passed {t.name}.", "info")
        return redirect(url_for("topics.topic", slug=slug))
    if not state["unlocked"]:
        pct = round(current_app.config["WATCH_THRESHOLD"] * 100)
        flash(f"Watch at least {pct}% of the video to unlock this quiz.", "info")
        return redirect(url_for("topics.topic", slug=slug))
    attempt = open_topic_attempt(current_user.id, t.id, track) or \
        create_topic_attempt(current_user.id, t, track)
    return redirect(url_for("topics.take", attempt_id=attempt.id))


def _own_topic_attempt(attempt_id):
    a = db.session.get(QuizAttempt, attempt_id)
    if a is None or a.user_id != current_user.id or a.topic_id is None:
        abort(404)
    return a


def record_result(attempt):
    """Update TopicProgress; a fail (score not above the pass mark) resets the watch progress."""
    tp = topic_progress(attempt.user_id, attempt.topic_id, attempt.track)
    if tp is None:
        tp = TopicProgress(user_id=attempt.user_id, topic_id=attempt.topic_id, track=attempt.track,
                           attempts=0)
        db.session.add(tp)
    tp.attempts = (tp.attempts or 0) + 1
    tp.best_score = max(tp.best_score or 0, attempt.score_pct)
    passed = attempt.score_pct > current_app.config["TOPIC_PASS_ABOVE"]
    if passed:
        if tp.passed_at is None:
            tp.passed_at = datetime.utcnow()
        tp.passed_score = max(tp.passed_score or 0, attempt.score_pct)
    elif tp.passed_at is None:
        topic = db.session.get(Topic, attempt.topic_id)
        if topic.video is not None:
            wp = watch_progress(attempt.user_id, topic.video.id, attempt.track, create=True)
            reset_for_rewatch(wp)
    db.session.commit()
    return passed


@bp.route("/quiz/<int:attempt_id>", methods=["GET", "POST"])
@login_required
def take(attempt_id):
    a = _own_topic_attempt(attempt_id)
    if a.submitted_at:
        return redirect(url_for("topics.result", attempt_id=a.id))
    topic = db.session.get(Topic, a.topic_id)
    if request.method == "POST":
        grade_attempt(a, request.form)
        record_result(a)
        return redirect(url_for("topics.result", attempt_id=a.id))
    return render_template("quiz/take.html", attempt=a, questions=questions_for(a),
                           quiz_title=f"{topic.name} quiz",
                           quiz_note=f"Score above {current_app.config['TOPIC_PASS_ABOVE']}% to pass.")


@bp.route("/quiz/<int:attempt_id>/result")
@login_required
def result(attempt_id):
    a = _own_topic_attempt(attempt_id)
    if not a.submitted_at:
        return redirect(url_for("topics.take", attempt_id=a.id))
    topic = db.session.get(Topic, a.topic_id)
    passed = a.score_pct > current_app.config["TOPIC_PASS_ABOVE"]
    siblings = topics(topic.level)
    track = a.track
    next_topic = next((t for t in siblings if not is_passed(current_user.id, t, track)), None)
    return render_template("topics/result.html", a=a, an=analyse_attempt(a), topic=topic,
                           passed=passed, next_topic=next_topic,
                           sim_ready=(simulation_unlocked(current_user.id) if track == CORE
                                      else active_renewal(current_user.id) is not None),
                           pass_above=current_app.config["TOPIC_PASS_ABOVE"],
                           threshold=current_app.config["WATCH_THRESHOLD"])
