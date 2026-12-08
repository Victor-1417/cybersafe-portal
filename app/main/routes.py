from flask import current_app, redirect, render_template, send_from_directory, url_for
from flask_login import current_user, login_required

from ..certs import STATUS_CSS, days_left, status
from ..journey import journey, latest_certificate
from ..progress import quiz_unlocked, submitted_attempts, topic_statuses
from ..quiz.analysis import analyse_attempt
from . import bp


@bp.route("/")
def home():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    return render_template("home.html")


@bp.route("/dashboard")
@login_required
def dashboard():
    rows = topic_statuses(current_user.id)
    done = sum(r["done"] for r in rows)
    attempts = submitted_attempts(current_user.id)
    latest = analyse_attempt(attempts[-1]) if attempts else None
    unlocked = quiz_unlocked(current_user.id)

    if not unlocked:
        nxt = next((r for r in rows if not r["done"]), None)
        next_step = {"label": f"Continue: {nxt['topic'].name}" if done else "Start your first lesson",
                     "url": url_for("learning.lesson", slug=nxt["topic"].slug)} if nxt else None
    elif not attempts:
        next_step = {"label": "Take the basic quiz", "url": url_for("quiz.start")}
    else:
        next_step = {"label": "See your result analysis", "url": url_for("quiz.result", attempt_id=attempts[-1].id)}

    steps = journey(current_user.id)
    cur = next((s for s in steps if s["state"] == "current"), None)
    if cur and cur["key"] not in ("lessons", "quiz"):
        next_step = {"label": f"Continue: {cur['label']}", "url": cur["url"]}
    cert = latest_certificate(current_user.id)
    cert_info = None
    if cert:
        st = status(cert)
        cert_info = {"c": cert, "status": st, "css": STATUS_CSS[st], "days": days_left(cert)}
        if st in ("Renewal Due", "Expired"):
            next_step = {"label": "Renew your certificate", "url": url_for("renewal.index")}
        elif not cur:
            next_step = {"label": "View your certificate", "url": url_for("certs.index")}

    return render_template("dashboard.html", rows=rows, done=done, total=len(rows),
                           attempts=attempts, latest=latest, unlocked=unlocked,
                           next_step=next_step, steps=steps, cert=cert_info)


@bp.route("/healthz")
def healthz():
    """Used by the host to check the site is up."""
    return {"status": "ok"}


@bp.route("/media/uploads/<path:name>")
def upload(name):
    """Videos uploaded by an admin (kept outside the code so deploys don't remove them)."""
    return send_from_directory(current_app.config["UPLOAD_DIR"], name, conditional=True)
