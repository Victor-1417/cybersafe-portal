"""Daily renewal-reminder check (run by APScheduler, `flask check-renewals` or the admin page)."""
from datetime import date, datetime


from . import db
from .certs import site_url, status, verify_url
from .mailer import send_email
from .models import Certificate, CertificateNotification
from .timeutil import local_today

ORDER = {"30_day": 0, "7_day": 1, "expiry": 2}
SUBJECTS = {
    "30_day": "Your CyberSafe certificate expires in 30 days",
    "7_day": "Reminder: your CyberSafe certificate expires in 7 days",
    "expiry": "Your CyberSafe certificate has expired",
}


def _body(cert, kind):
    renew = site_url("/renewal/")
    user = cert.user
    if kind == "expiry":
        lead = (f"your CyberSafe Awareness certificate {cert.code} expired on "
                f"{cert.expiry_date:%d %B %Y}.")
    else:
        lead = (f"your CyberSafe Awareness certificate {cert.code} expires on "
                f"{cert.expiry_date:%d %B %Y}.")
    return (f"Hi {user.name},\n\nThis is a reminder that {lead}\n\nScams change quickly, so the "
            f"certificate is valid for 6 months. To renew it, watch three short videos on the latest "
            f"scams, pass their quizzes and complete a new simulation:\n{renew}\n\n"
            f"Certificate check: {verify_url(cert)}\n\nCyberSafe Portal")


def run(today=None):
    """Send every reminder that is due and not yet sent. Returns a summary dict.

    If several reminders of one certificate are overdue (e.g. the server was off), only the
    latest is sent and the earlier ones are marked Skipped, so nobody gets three emails at once.
    """
    today = today or local_today()
    due = (CertificateNotification.query
           .filter(CertificateNotification.status == "Pending",
                   CertificateNotification.scheduled_date <= today)
           .all())
    by_cert = {}
    for n in due:
        by_cert.setdefault(n.certificate_id, []).append(n)
    sent = skipped = failed = 0
    for cert_id, notes in by_cert.items():
        cert = db.session.get(Certificate, cert_id)
        notes.sort(key=lambda n: ORDER.get(n.kind, 9))
        if cert.renewed:
            for n in notes:
                n.status = "Skipped"
                skipped += 1
            continue
        *older, latest = notes
        for n in older:
            n.status = "Skipped"
            skipped += 1
        ok = send_email(cert.user.email, SUBJECTS.get(latest.kind, "CyberSafe certificate reminder"),
                        _body(cert, latest.kind), user_id=cert.user_id)
        latest.status = "Sent" if ok else "Failed"
        latest.sent_at = datetime.utcnow()
        sent += ok
        failed += not ok
    db.session.commit()
    return {"date": today.isoformat(), "sent": sent, "skipped": skipped, "failed": failed}


def counts(today=None):
    today = today or local_today()
    out = {"Active": 0, "Renewal Due": 0, "Expired": 0, "Renewed": 0}
    for c in Certificate.query.all():
        out[status(c, today)] += 1
    return out
