from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from .. import db
from ..models import QuizAttempt
from ..progress import quiz_unlocked, submitted_attempts, topic_statuses
from . import bp
from .analysis import analyse_attempt, history_summary
from .scoring import create_attempt, grade_attempt, open_attempt, questions_for


def _own_attempt(attempt_id):
    attempt = db.session.get(QuizAttempt, attempt_id)
    if attempt is None or attempt.user_id != current_user.id or attempt.stage != "basic":
        abort(404)
    return attempt


@bp.route("/")
@login_required
def start():
    rows = topic_statuses(current_user.id)
    return render_template("quiz/start.html", rows=rows,
                           unlocked=quiz_unlocked(current_user.id),
                           in_progress=open_attempt(current_user.id),
                           attempts=submitted_attempts(current_user.id))


@bp.route("/begin", methods=["POST"])
@login_required
def begin():
    if not quiz_unlocked(current_user.id):
        flash("Finish all four lessons to unlock the quiz.", "info")
        return redirect(url_for("quiz.start"))
    attempt = open_attempt(current_user.id) or create_attempt(current_user.id)
    return redirect(url_for("quiz.take", attempt_id=attempt.id))


@bp.route("/attempt/<int:attempt_id>", methods=["GET", "POST"])
@login_required
def take(attempt_id):
    attempt = _own_attempt(attempt_id)
    if attempt.submitted_at:
        return redirect(url_for("quiz.result", attempt_id=attempt.id))
    if request.method == "POST":
        grade_attempt(attempt, request.form)
        from ..intelligence.recommender import generate
        generate(attempt)
        return redirect(url_for("quiz.result", attempt_id=attempt.id))
    return render_template("quiz/take.html", attempt=attempt, questions=questions_for(attempt))


@bp.route("/result/<int:attempt_id>")
@login_required
def result(attempt_id):
    attempt = _own_attempt(attempt_id)
    if not attempt.submitted_at:
        return redirect(url_for("quiz.take", attempt_id=attempt.id))
    attempts = submitted_attempts(current_user.id)
    number = next(i for i, a in enumerate(attempts, start=1) if a.id == attempt.id)
    previous = analyse_attempt(attempts[number - 2]) if number > 1 else None
    return render_template("quiz/result.html", a=analyse_attempt(attempt),
                           number=number, previous=previous)


@bp.route("/history")
@login_required
def history():
    return render_template("quiz/history.html",
                           h=history_summary(submitted_attempts(current_user.id)))
