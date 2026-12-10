"""Send email through SMTP when MAIL_SERVER is set; otherwise log it (development mode).

Every message is also stored in the email_log table so the admin page can show it.
"""
import os
import smtplib
from datetime import datetime
from email.message import EmailMessage
from email.utils import formatdate, make_msgid, parseaddr

from flask import current_app

from . import db
from .models import EmailLog


MAILBOX_DOMAINS = {"gmail.com", "googlemail.com", "outlook.com", "hotmail.com", "live.com",
                   "yahoo.com", "icloud.com", "me.com"}


def mail_enabled(cfg=None):
    """Real sending needs a server and, if a username is given, its password."""
    cfg = cfg or current_app.config
    return bool(cfg.get("MAIL_SERVER")) and (bool(cfg.get("MAIL_PASSWORD")) or not cfg.get("MAIL_USERNAME"))


def friendly_error(e):
    """Turn SMTP errors into a hint the admin can act on."""
    text = str(e)
    if isinstance(e, (smtplib.SMTPAuthenticationError, smtplib.SMTPServerDisconnected)) or "535" in text or "534" in text:
        return ("Gmail refused the login. MAIL_PASSWORD must be a 16-letter Google App Password "
                "(not the normal Gmail password) and MAIL_USERNAME the full Gmail address. " + text)[:300]
    if isinstance(e, (OSError, smtplib.SMTPConnectError)):
        return ("Couldn't reach the mail server. Check the internet connection, MAIL_SERVER and MAIL_PORT. " + text)[:300]
    return text[:300]


def _log_to_file(to, subject, body):
    path = current_app.config["EMAIL_LOG"]
    if not os.path.isabs(path):
        path = os.path.join(current_app.root_path, "..", path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"===== {datetime.now():%Y-%m-%d %H:%M:%S} =====\nTo: {to}\nSubject: {subject}\n\n{body}\n\n")


def send_email(to, subject, body, user_id=None, html=None):
    cfg = current_app.config
    row = EmailLog(user_id=user_id, to=to, subject=subject, body=body)
    if not mail_enabled(cfg):
        _log_to_file(to, subject, body)
        if not current_app.testing:
            print(f"[email] to={to} subject={subject!r} (logged to {cfg['EMAIL_LOG']})")
        row.status = "Logged"
    else:
        msg = build_message(cfg, to, subject, body, html)
        try:
            # "localhost" as the client name: some Macs otherwise announce a long ip6.arpa name
            with smtplib.SMTP(cfg["MAIL_SERVER"], cfg["MAIL_PORT"], timeout=20,
                              local_hostname="localhost") as s:
                if cfg.get("MAIL_USE_TLS"):
                    s.starttls()
                    s.ehlo("localhost")
                if cfg.get("MAIL_USERNAME"):
                    s.login(cfg["MAIL_USERNAME"], cfg["MAIL_PASSWORD"])
                s.send_message(msg)
            row.status = "Sent"
        except Exception as e:  # network or auth problem: record it, don't crash the request
            row.status = "Failed"
            row.error = friendly_error(e)
            current_app.logger.warning("Email to %s failed: %s", to, row.error)
            # keep a copy so nothing is lost (an admin can still read a sign-up code)
            _log_to_file(to, f"[NOT SENT: {row.error[:80]}] {subject}", body)
    db.session.add(row)
    db.session.commit()
    return row.status != "Failed"


def build_message(cfg, to, subject, body, html=None):
    """A well-formed transactional email. Spam filters penalise messages without a Date or
    Message-ID, HTML-only messages, and a From address that differs from the account that
    actually sends the mail, so all of those are handled here."""
    sender = cfg["MAIL_SENDER"]
    sender_addr = parseaddr(sender)[1] or cfg.get("MAIL_USERNAME", "")
    login = cfg.get("MAIL_USERNAME") or ""
    # Mailbox providers (Gmail, Outlook…) only send as the signed-in address. Relay services
    # (Brevo, SendGrid…) use a separate login and send as the verified MAIL_SENDER instead.
    mailbox = login.rsplit("@", 1)[-1].lower() in MAILBOX_DOMAINS if "@" in login else False
    if mailbox and sender_addr.lower() != login.lower():
        # e.g. Gmail rewrites or flags mail whose From doesn't match the signed-in account
        sender = f"CyberSafe Portal <{login}>"
        sender_addr = login
    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = to
    msg["Subject"] = subject
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid(domain=sender_addr.split("@")[-1] or None)
    msg["Reply-To"] = sender
    msg["Auto-Submitted"] = "auto-generated"
    msg.set_content(body)                      # plain-text part
    if html:
        msg.add_alternative(html, subtype="html")
    return msg
