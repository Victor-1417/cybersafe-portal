import os
import time
from datetime import date
from functools import wraps

from flask import abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import case, func

from .. import db
from ..certs import STATUS_CSS, days_left, shift_dates, status
from ..intelligence.classifier import model_info
from ..journey import CORE, is_passed, topic_state, topics
from ..models import (Certificate, EmailLog, LessonProgress, Question, QuizAnswer, QuizAttempt,
                      SimulationAttempt, SimulationScenario, Topic, User, Video)
from ..progress import submitted_attempts
from ..reminders import counts as cert_counts
from ..reminders import run as run_reminders
from ..timeutil import local_today
from . import bp

LETTERS = "abcd"


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*a, **kw):
        if not current_user.is_admin:
            abort(403)
        return view(*a, **kw)
    return wrapped


def _next(default):
    """Only allow redirects back to a path on this site."""
    nxt = request.form.get("next") or ""
    return nxt if nxt.startswith("/") and not nxt.startswith("//") else default


@bp.errorhandler(403)
def forbidden(e):
    return render_template("errors/error.html", code=403, title="Admins only",
                           message="You don't have access to this page."), 403


# ------------------------------------------------------------------ overview
@bp.route("/")
@admin_required
def index():
    learners = User.query.filter(User.role != "admin").count()
    basic = QuizAttempt.query.filter_by(stage="basic").filter(QuizAttempt.submitted_at.isnot(None))
    avg_basic = db.session.query(func.avg(QuizAttempt.score_pct)).filter(
        QuizAttempt.stage == "basic", QuizAttempt.submitted_at.isnot(None)).scalar()
    avg_basic = float(avg_basic) if avg_basic is not None else None   # Decimal on PostgreSQL
    sims = SimulationAttempt.query.filter(SimulationAttempt.submitted_at.isnot(None))
    pass_sim = sims.filter(SimulationAttempt.score_pct > current_app.config["SIM_PASS_ABOVE"]).count()
    # weakest topics across all basic attempts
    topic_rows = []
    for t in topics("basic") + topics("advanced"):
        q = (db.session.query(func.count(QuizAnswer.id), func.sum(case((QuizAnswer.is_correct, 1), else_=0)))  # PostgreSQL can't SUM booleans
             .join(Question, Question.id == QuizAnswer.question_id).filter(Question.topic_id == t.id))
        n, c = q.one()
        topic_rows.append({"t": t, "n": n or 0, "pct": round((c or 0) / n * 100) if n else None})
    return render_template("admin/index.html", learners=learners, basic_count=basic.count(),
                           avg_basic=avg_basic, sim_count=sims.count(), pass_sim=pass_sim,
                           cert_counts=cert_counts(), topic_rows=topic_rows,
                           emails=EmailLog.query.order_by(EmailLog.created_at.desc()).limit(5).all(),
                           info=model_info())


@bp.route("/run-renewal-check", methods=["POST"])
@admin_required
def run_check():
    r = run_reminders()
    flash(f"Renewal check done: {r['sent']} sent, {r['skipped']} skipped, {r['failed']} failed.", "success")
    return redirect(_next(url_for("admin.index")))


@bp.route("/retrain", methods=["POST"])
@admin_required
def retrain():
    from ml.train_model import train
    root = os.path.join(current_app.root_path, "..")
    cfg = current_app.config
    path = lambda p: p if os.path.isabs(p) else os.path.join(root, p)  # noqa: E731
    info = train(model_path=path(cfg["MODEL_PATH"]), info_path=path(cfg["MODEL_INFO_PATH"]))
    flash(f"Model retrained. Held-out accuracy {info['accuracy']:.1%}.", "success")
    return redirect(url_for("admin.model"))


@bp.route("/model")
@admin_required
def model():
    return render_template("admin/model.html", info=model_info())


# ------------------------------------------------------------------ learners
def _learner_summary(u):
    basic = submitted_attempts(u.id)
    all_topics = topics("basic") + topics("advanced")
    cert = (Certificate.query.filter_by(user_id=u.id)
            .order_by(Certificate.issue_date.desc(), Certificate.id.desc()).first())
    return {"u": u, "lessons": LessonProgress.query.filter_by(user_id=u.id).count(),
            "basic_best": max((a.score_pct for a in basic), default=None), "basic_n": len(basic),
            "passed": sum(is_passed(u.id, t, CORE) for t in all_topics), "of": len(all_topics),
            "cert": cert, "status": status(cert) if cert else None}


@bp.route("/learners")
@admin_required
def learners():
    users = User.query.filter(User.role != "admin").order_by(User.created_at.desc()).all()
    return render_template("admin/learners.html", rows=[_learner_summary(u) for u in users],
                           css=STATUS_CSS)


@bp.route("/learners/<int:user_id>")
@admin_required
def learner(user_id):
    u = db.session.get(User, user_id) or abort(404)
    states = [topic_state(u.id, t, CORE) for t in topics("basic") + topics("advanced")]
    certs = Certificate.query.filter_by(user_id=u.id).order_by(Certificate.issue_date.desc()).all()
    return render_template("admin/learner.html", s=_learner_summary(u), states=states,
                           basic=submitted_attempts(u.id), certs=certs, status=status,
                           css=STATUS_CSS,
                           sims=SimulationAttempt.query.filter_by(user_id=u.id).filter(
                               SimulationAttempt.submitted_at.isnot(None)).all())


# ------------------------------------------------------------------ questions
@bp.route("/questions")
@admin_required
def questions():
    slug = request.args.get("topic")
    q = Question.query.join(Topic)
    if slug:
        q = q.filter(Topic.slug == slug)
    return render_template("admin/questions.html", rows=q.order_by(Topic.order, Question.id).all(),
                           all_topics=Topic.query.order_by(Topic.order).all(), slug=slug)


def _question_from_form(row):
    f = request.form
    errors = []
    topic = db.session.get(Topic, f.get("topic_id", type=int) or 0)
    if topic is None:
        errors.append("Choose a topic.")
    text = (f.get("text") or "").strip()
    opts = [(f.get(f"option_{l}") or "").strip() for l in LETTERS]
    if len(text) < 10:
        errors.append("The question needs at least 10 characters.")
    if not all(opts):
        errors.append("Fill in all four options.")
    if f.get("correct") not in tuple(LETTERS):
        errors.append("Choose the correct option.")
    if len((f.get("explanation") or "").strip()) < 5:
        errors.append("Add a short explanation.")
    if errors:
        return errors
    row.topic_id, row.level, row.text = topic.id, topic.level, text
    row.option_a, row.option_b, row.option_c, row.option_d = opts
    row.correct, row.explanation = f["correct"], f["explanation"].strip()
    return []


@bp.route("/questions/new", methods=["GET", "POST"])
@bp.route("/questions/<int:qid>/edit", methods=["GET", "POST"])
@admin_required
def question_edit(qid=None):
    row = (db.session.get(Question, qid) or abort(404)) if qid else Question()
    errors = []
    if request.method == "POST":
        errors = _question_from_form(row)
        if not errors:
            if qid is None:
                db.session.add(row)
            db.session.commit()
            flash("Question saved.", "success")
            from ..fairness import length_warning
            tip = length_warning([row.option_a, row.option_b, row.option_c, row.option_d], row.correct)
            if tip:
                flash(tip, "info")
            return redirect(url_for("admin.questions", topic=row.topic.slug))
    return render_template("admin/question_form.html", q=row, errors=errors,
                           all_topics=Topic.query.order_by(Topic.order).all())


@bp.route("/questions/<int:qid>/delete", methods=["POST"])
@admin_required
def question_delete(qid):
    row = db.session.get(Question, qid) or abort(404)
    if QuizAnswer.query.filter_by(question_id=qid).first():
        flash("This question appears in past attempts, so it can't be deleted. Edit it instead.", "error")
    else:
        db.session.delete(row)
        db.session.commit()
        flash("Question deleted.", "success")
    return redirect(url_for("admin.questions"))


# ------------------------------------------------------------------ simulation scenarios
CHANNELS = ["sms", "email", "call", "chat", "web"]


@bp.route("/scenarios")
@admin_required
def scenarios():
    rows = SimulationScenario.query.order_by(SimulationScenario.track, SimulationScenario.id).all()
    return render_template("admin/scenarios.html", rows=rows)


@bp.route("/scenarios/new", methods=["GET", "POST"])
@bp.route("/scenarios/<int:sid>/edit", methods=["GET", "POST"])
@admin_required
def scenario_edit(sid=None):
    row = (db.session.get(SimulationScenario, sid) or abort(404)) if sid else SimulationScenario()
    errors = []
    if request.method == "POST":
        f = request.form
        opts = [(f.get(f"option_{l}") or "").strip() for l in LETTERS]
        slug = (f.get("slug") or "").strip().lower()
        if not slug or not slug.replace("-", "").isalnum():
            errors.append("Slug: letters, numbers and dashes only.")
        elif SimulationScenario.query.filter(SimulationScenario.slug == slug,
                                             SimulationScenario.id != (sid or 0)).first():
            errors.append("That slug is already used.")
        if f.get("track") not in ("core", "renewal"):
            errors.append("Choose a track.")
        if f.get("channel") not in CHANNELS:
            errors.append("Choose a channel.")
        for name in ("sender", "message", "explanation"):
            if not (f.get(name) or "").strip():
                errors.append(f"Fill in the {name}.")
        if not all(opts):
            errors.append("Fill in all four options.")
        if f.get("correct") not in tuple(LETTERS):
            errors.append("Choose the safest option.")
        if not errors:
            row.slug, row.track, row.channel = slug, f["track"], f["channel"]
            row.sender, row.message = f["sender"].strip(), f["message"].strip()
            row.question = (f.get("question") or "").strip() or "What would you do?"
            row.options, row.correct = opts, f["correct"]
            row.explanation = f["explanation"].strip()
            row.flags = [x.strip() for x in (f.get("flags") or "").splitlines() if x.strip()]
            if sid is None:
                db.session.add(row)
            db.session.commit()
            flash("Scenario saved.", "success")
            from ..fairness import length_warning
            tip = length_warning(row.options, row.correct)
            if tip:
                flash(tip, "info")
            return redirect(url_for("admin.scenarios"))
    return render_template("admin/scenario_form.html", s=row, errors=errors, channels=CHANNELS)


@bp.route("/scenarios/<int:sid>/delete", methods=["POST"])
@admin_required
def scenario_delete(sid):
    row = db.session.get(SimulationScenario, sid) or abort(404)
    track = row.track
    if SimulationScenario.query.filter_by(track=track).count() <= current_app.config["SIM_QUESTIONS"]:
        flash(f"Keep at least {current_app.config['SIM_QUESTIONS']} {track} scenarios.", "error")
    else:
        db.session.delete(row)
        db.session.commit()
        flash("Scenario deleted.", "success")
    return redirect(url_for("admin.scenarios"))


# ------------------------------------------------------------------ videos and topics
@bp.route("/content")
@admin_required
def content():
    return render_template("admin/content.html", rows=Topic.query.order_by(Topic.order).all())


@bp.route("/content/<int:tid>", methods=["POST"])
@admin_required
def content_save(tid):
    t = db.session.get(Topic, tid) or abort(404)
    summary = (request.form.get("summary") or "").strip()
    if summary:
        t.summary = summary[:500]
    f = request.files.get("video")
    if f and f.filename:
        if not f.filename.lower().endswith(".mp4"):
            flash("Upload an .mp4 video.", "error")
            return redirect(url_for("admin.content"))
        try:
            duration = float(request.form.get("duration") or 0)
        except ValueError:
            duration = 0
        if duration <= 0:
            flash("Couldn't read the video length. Please enter it in seconds.", "error")
            return redirect(url_for("admin.content"))
        folder = current_app.config["UPLOAD_DIR"]
        os.makedirs(folder, exist_ok=True)
        name = f"{t.slug}-{int(time.time())}.mp4"
        f.save(os.path.join(folder, name))
        v = t.video or Video(topic_id=t.id, title=t.name)
        v.file = f"uploads/{name}"
        v.duration_s = duration
        if t.video is None:
            db.session.add(v)
    db.session.commit()
    flash(f"{t.name} updated.", "success")
    return redirect(url_for("admin.content"))


# ------------------------------------------------------------------ certificates and email
@bp.route("/certificates")
@admin_required
def certificates():
    today = local_today()
    rows = [{"c": c, "status": status(c, today), "days": days_left(c, today)}
            for c in Certificate.query.order_by(Certificate.issue_date.desc()).all()]
    return render_template("admin/certificates.html", rows=rows, css=STATUS_CSS,
                           demo=current_app.config["DEMO_TOOLS"])


@bp.route("/certificates/<int:cid>/shift", methods=["POST"])
@admin_required
def cert_shift(cid):
    if not current_app.config["DEMO_TOOLS"]:
        abort(404)
    cert = db.session.get(Certificate, cid) or abort(404)
    target = request.form.get("target", type=int)
    if target is None or not -60 <= target <= 400:
        abort(400)
    shift = days_left(cert) - target
    if shift > 0:
        shift_dates(cert, shift)
        flash(f"{cert.code} now has {target} days left (dates moved back {shift} days). "
              f"Run the renewal check to send the reminder.", "success")
    else:
        flash("Dates can only be moved into the past.", "info")
    return redirect(_next(url_for("admin.certificates")))


@bp.route("/emails")
@admin_required
def emails():
    return render_template("admin/emails.html",
                           rows=EmailLog.query.order_by(EmailLog.created_at.desc()).limit(200).all())
