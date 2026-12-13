from datetime import date

from flask import abort, make_response, render_template
from flask_login import current_user, login_required

from ..certs import STATUS_CSS, days_left, status, verify_url
from ..journey import active_renewal
from ..models import Certificate
from ..timeutil import local_today
from . import bp
from .pdf import render


@bp.route("/certificates/")
@login_required
def index():
    certs = (Certificate.query.filter_by(user_id=current_user.id)
             .order_by(Certificate.issue_date.desc(), Certificate.id.desc()).all())
    today = local_today()
    rows = [{"c": c, "status": status(c, today), "css": STATUS_CSS[status(c, today)],
             "days": days_left(c, today)} for c in certs]
    return render_template("certs/index.html", rows=rows, current=rows[0] if rows else None,
                           renewal=active_renewal(current_user.id))


@bp.route("/certificates/<code>.pdf")
@login_required
def pdf(code):
    cert = Certificate.query.filter_by(code=code).first()
    if cert is None or (cert.user_id != current_user.id and not current_user.is_admin):
        abort(404)
    resp = make_response(render(cert, verify_url(cert)))
    resp.headers["Content-Type"] = "application/pdf"
    resp.headers["Content-Disposition"] = f'inline; filename="{cert.code}.pdf"'
    return resp


@bp.route("/verify/<code>")
def verify(code):
    """Public check that a certificate is genuine. Shows only the name, dates and status."""
    cert = Certificate.query.filter_by(code=code.upper()).first()
    st = status(cert) if cert else None
    return render_template("certs/verify.html", cert=cert, status=st,
                           css=STATUS_CSS.get(st, "r")), (200 if cert else 404)
