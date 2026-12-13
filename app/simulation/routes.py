from flask import abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from .. import db
from ..journey import CORE, active_renewal, all_passed, first_certificate, simulation_unlocked
from ..models import Certificate, SimulationAttempt
from . import bp
from . import engine


def _own(attempt_id):
    a = db.session.get(SimulationAttempt, attempt_id)
    if a is None or a.user_id != current_user.id:
        abort(404)
    return a


def _allowed(track):
    """May the learner run a simulation in this track right now?"""
    if track == CORE:
        return simulation_unlocked(current_user.id)
    r = active_renewal(current_user.id)
    return r is not None and r.track == track and all_passed(current_user.id, "renewal", track)


@bp.route("/")
@login_required
def index():
    uid = current_user.id
    return render_template("simulation/index.html", unlocked=simulation_unlocked(uid),
                           history=engine.submitted(uid, CORE), cert=first_certificate(uid),
                           in_progress=engine.open_attempt(uid, CORE),
                           pass_above=current_app.config["SIM_PASS_ABOVE"])


@bp.route("/begin", methods=["POST"])
@login_required
def begin():
    track = request.form.get("track", CORE)
    if not _allowed(track):
        flash("The simulation unlocks when every topic in this stage is passed.", "info")
        return redirect(url_for("simulation.index") if track == CORE else url_for("renewal.index"))
    if track == CORE and first_certificate(current_user.id):
        flash("You already have your certificate. Use Renewal when it is due.", "info")
        return redirect(url_for("certs.index"))
    a = engine.open_attempt(current_user.id, track) or engine.create(current_user.id, track)
    return redirect(url_for("simulation.take", attempt_id=a.id))


@bp.route("/attempt/<int:attempt_id>", methods=["GET", "POST"])
@login_required
def take(attempt_id):
    a = _own(attempt_id)
    if a.submitted_at:
        return redirect(url_for("simulation.result", attempt_id=a.id))
    if request.method == "POST":
        if not _allowed(a.track):
            abort(403)
        cert = engine.grade(a, request.form)
        if cert:
            flash(f"Certificate {cert.code} issued!", "success")
        return redirect(url_for("simulation.result", attempt_id=a.id))
    return render_template("simulation/take.html", a=a, scenarios=engine.scenarios_for(a),
                           renewal=a.track != CORE, shown_options=engine.shown_options)


@bp.route("/result/<int:attempt_id>")
@login_required
def result(attempt_id):
    a = _own(attempt_id)
    if not a.submitted_at:
        return redirect(url_for("simulation.take", attempt_id=a.id))
    cert = None
    if engine.passed(a):
        q = Certificate.query.filter_by(user_id=current_user.id)
        cert = (q.filter_by(kind="initial").first() if a.track == CORE else
                q.filter_by(kind="renewal").order_by(Certificate.id.desc()).first())
    return render_template("simulation/result.html", a=a, rows=engine.review(a),
                           passed=engine.passed(a), cert=cert, renewal=a.track != CORE,
                           pass_above=current_app.config["SIM_PASS_ABOVE"])
