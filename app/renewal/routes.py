from datetime import date, timedelta

from flask import current_app, flash, redirect, render_template, url_for
from flask_login import current_user, login_required

from .. import db
from ..certs import STATUS_CSS, days_left, status
from ..journey import active_renewal, all_passed, latest_certificate, topic_state, topics
from ..models import Renewal
from ..simulation import engine
from . import bp

RENEWABLE = ("Renewal Due", "Expired")


@bp.route("/")
@login_required
def index():
    uid = current_user.id
    cert = latest_certificate(uid)
    st = status(cert) if cert else None
    r = active_renewal(uid)
    rows = [topic_state(uid, t, r.track) for t in topics("renewal")] if r else []
    sim_ready = bool(r) and all_passed(uid, "renewal", r.track)
    history = (Renewal.query.filter_by(user_id=uid).filter(Renewal.completed_at.isnot(None))
               .order_by(Renewal.completed_at.desc()).all())
    return render_template("renewal/index.html", cert=cert, status=st, css=STATUS_CSS.get(st, ""),
                           days=days_left(cert) if cert else None, renewal=r, rows=rows,
                           sim_ready=sim_ready, history=history,
                           opens_on=(cert.expiry_date - timedelta(days=30)) if cert else None,
                           sims=engine.submitted(uid, r.track) if r else [],
                           sim_open=engine.open_attempt(uid, r.track) if r else None,
                           pass_above=current_app.config["SIM_PASS_ABOVE"])


@bp.route("/start", methods=["POST"])
@login_required
def start():
    uid = current_user.id
    if active_renewal(uid):
        return redirect(url_for("renewal.index"))
    cert = latest_certificate(uid)
    if cert is None:
        flash("You need a certificate before you can renew it.", "info")
        return redirect(url_for("certs.index"))
    if status(cert) not in RENEWABLE:
        flash(f"Renewal opens 30 days before expiry, on {cert.expiry_date - timedelta(days=30):%d %B %Y}.", "info")
        return redirect(url_for("renewal.index"))
    db.session.add(Renewal(user_id=uid, certificate_id=cert.id))
    db.session.commit()
    flash("Renewal started. Watch the three new videos and pass their quizzes.", "success")
    return redirect(url_for("renewal.index"))
