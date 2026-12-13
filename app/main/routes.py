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


# ---------------------------------------------------------------- my account and privacy
@bp.route("/privacy")
def privacy():
    cfg = current_app.config
    contact = cfg.get("CONTACT_EMAIL") or (cfg.get("ADMIN_EMAIL") or "").split(",")[0].strip() \
        or cfg.get("MAIL_USERNAME") or ""
    return render_template("privacy.html", contact=contact)


@bp.route("/account")
@login_required
def account():
    return render_template("account.html")


@bp.route("/account/export")
@login_required
def account_export():
    import json
    from flask import Response
    from ..account import export_user_data
    body = json.dumps(export_user_data(current_user), indent=2, ensure_ascii=False)
    return Response(body, mimetype="application/json", headers={
        "Content-Disposition": "attachment; filename=cybersafe-my-data.json",
        "Cache-Control": "no-store"})


@bp.route("/account/delete", methods=["POST"])
@login_required
def account_delete():
    from flask import flash, request
    from flask_login import logout_user
    from ..account import delete_user
    if current_user.is_admin:
        flash("Admin accounts can't be deleted here. Remove the email from ADMIN_EMAIL first.", "error")
        return redirect(url_for("main.account"))
    if not current_user.check_password(request.form.get("password", "")):
        flash("That password isn't right, so nothing was deleted.", "error")
        return redirect(url_for("main.account"))
    if request.form.get("confirm", "").strip().upper() != "DELETE":
        flash("Type DELETE in the box to confirm.", "error")
        return redirect(url_for("main.account"))
    user = current_user._get_current_object()
    logout_user()
    delete_user(user)
    flash("Your account and all your learning data have been deleted.", "success")
    return redirect(url_for("main.home"))
