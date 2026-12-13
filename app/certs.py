"""Certificates: issue, status, 6-month validity and reminder schedule."""
from datetime import date, timedelta

from dateutil.relativedelta import relativedelta
from flask import current_app

from . import db
from .mailer import send_email
from .models import Certificate, CertificateNotification, TopicProgress
from .timeutil import local_today

STATUS_CSS = {"Active": "g", "Renewal Due": "y", "Expired": "r", "Renewed": "b"}


def expiry_for(issue):
    """Valid for VALIDITY_MONTHS calendar months (31 Aug + 6 months = 28/29 Feb)."""
    return issue + relativedelta(months=current_app.config["VALIDITY_MONTHS"])


def status(cert, today=None):
    today = today or local_today()
    if cert.renewed:
        return "Renewed"
    if today > cert.expiry_date:
        return "Expired"
    if today >= cert.expiry_date - timedelta(days=30):
        return "Renewal Due"
    return "Active"


def days_left(cert, today=None):
    return (cert.expiry_date - (today or local_today())).days


def new_code(issue):
    prefix = f"CSC-{issue.year}-"
    last = (Certificate.query.filter(Certificate.code.like(prefix + "%"))
            .order_by(Certificate.code.desc()).first())
    n = int(last.code.rsplit("-", 1)[1]) + 1 if last else 1
    return f"{prefix}{n:04d}"


def schedule_reminders(cert):
    days = current_app.config["REMINDER_DAYS"]  # (30, 7, 0)
    kinds = {30: "30_day", 7: "7_day", 0: "expiry"}
    for d in days:
        kind = kinds.get(d, f"{d}_day")
        if not CertificateNotification.query.filter_by(certificate_id=cert.id, kind=kind).first():
            db.session.add(CertificateNotification(certificate_id=cert.id, kind=kind,
                                                   scheduled_date=cert.expiry_date - timedelta(days=d)))


def quiz_component(user_id, track, levels):
    """Mean of the passing scores of every topic in the given levels for this track."""
    from .journey import topics
    scores = []
    for level in levels:
        for t in topics(level):
            tp = TopicProgress.query.filter_by(user_id=user_id, topic_id=t.id, track=track).first()
            if tp and tp.passed_score is not None:
                scores.append(tp.passed_score)
    return round(sum(scores) / len(scores), 1) if scores else 0.0


def site_url(path):
    """Absolute link for emails and QR codes. Built from BASE_URL (not url_for) because the
    daily reminder job runs outside any web request."""
    return current_app.config["BASE_URL"].rstrip("/") + path


def verify_url(cert):
    return site_url(f"/verify/{cert.code}")


def issue(user, quiz_score, sim_score, kind="initial", previous=None, today=None):
    today = today or local_today()
    cert = Certificate(code=new_code(today), user_id=user.id, issue_date=today,
                       expiry_date=expiry_for(today), quiz_score=quiz_score,
                       simulation_score=sim_score,
                       final_score=round(0.5 * quiz_score + 0.5 * sim_score, 1),
                       kind=kind, previous_id=previous.id if previous else None)
    db.session.add(cert)
    db.session.flush()
    schedule_reminders(cert)
    if previous is not None:
        previous.renewed = True
        for n in previous.notifications:
            if n.status == "Pending":
                n.status = "Skipped"
    db.session.commit()
    word = "renewed" if previous else "earned"
    send_email(user.email, f"Your CyberSafe certificate has been {word} ({cert.code})",
               f"Hi {user.name},\n\nCongratulations! You have {word} your CyberSafe Awareness "
               f"certificate.\n\nCertificate number: {cert.code}\nFinal score: {cert.final_score:.0f}%\n"
               f"Valid until: {cert.expiry_date:%d %B %Y}\n\nDownload it from your Certificates page. "
               f"Anyone can check it at {verify_url(cert)}\n\nWe'll remind you 30 days and 7 days "
               f"before it expires.\n\nCyberSafe Portal", user_id=user.id)
    return cert


def shift_dates(cert, days):
    """Demo tool: move a certificate (and its reminder dates) `days` into the past."""
    delta = timedelta(days=days)
    cert.issue_date -= delta
    cert.expiry_date -= delta
    for n in cert.notifications:
        n.scheduled_date -= delta
    db.session.commit()
