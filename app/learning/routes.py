import json

from flask import abort, flash, redirect, render_template, url_for
from flask_login import current_user, login_required

from .. import db
from ..models import LessonProgress, Topic
from ..progress import quiz_unlocked, topic_statuses
from . import bp


@bp.route("/")
@login_required
def index():
    rows = topic_statuses(current_user.id)
    return render_template("learning/index.html", rows=rows,
                           done=sum(r["done"] for r in rows),
                           unlocked=quiz_unlocked(current_user.id))


@bp.route("/<slug>")
@login_required
def lesson(slug):
    rows = topic_statuses(current_user.id)
    idx = next((i for i, r in enumerate(rows) if r["topic"].slug == slug), None)
    if idx is None or rows[idx]["lesson"] is None:
        abort(404)
    row = rows[idx]
    return render_template("learning/lesson.html", row=row, rows=rows, idx=idx,
                           sections=json.loads(row["lesson"].body_html),
                           prev=rows[idx - 1] if idx > 0 else None,
                           nxt=rows[idx + 1] if idx + 1 < len(rows) else None)


@bp.route("/<slug>/complete", methods=["POST"])
@login_required
def complete(slug):
    topic = Topic.query.filter_by(slug=slug).first_or_404()
    lesson = topic.lessons[0] if topic.lessons else abort(404)
    if not LessonProgress.query.filter_by(user_id=current_user.id, lesson_id=lesson.id).first():
        db.session.add(LessonProgress(user_id=current_user.id, lesson_id=lesson.id))
        db.session.commit()
    rows = topic_statuses(current_user.id)
    if all(r["done"] for r in rows):
        flash("All four lessons done. The basic quiz is now unlocked!", "success")
        return redirect(url_for("quiz.start"))
    flash(f"{topic.name} marked as complete.", "success")
    nxt = next((r for r in rows if not r["done"]), None)
    return redirect(url_for("learning.lesson", slug=nxt["topic"].slug) if nxt
                    else url_for("learning.index"))
