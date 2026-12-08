"""Sign-up email verification with a 6-digit one-time code (OTP).

- The code is random (secrets), valid for 10 minutes, and only an HMAC of it is stored.
- 5 wrong tries cancel the code; a new code can be requested after 60 seconds.
"""
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta

from flask import current_app, render_template

from . import db
from .mailer import send_email
from .models import EmailOTP

TTL_MINUTES = 10
MAX_TRIES = 5
RESEND_SECONDS = 60


def _hash(code):
    key = current_app.config["SECRET_KEY"].encode()
    return hmac.new(key, code.encode(), hashlib.sha256).hexdigest()


def latest(user_id):
    return (EmailOTP.query.filter_by(user_id=user_id, used_at=None)
            .order_by(EmailOTP.created_at.desc()).first())


def seconds_until_resend(user_id, now=None):
    otp = latest(user_id)
    if otp is None:
        return 0
    waited = ((now or datetime.utcnow()) - otp.created_at).total_seconds()
    return max(0, int(RESEND_SECONDS - waited))


def issue(user):
    """Create a new code (cancelling older ones) and email it."""
    EmailOTP.query.filter_by(user_id=user.id, used_at=None).delete()
    code = f"{secrets.randbelow(1_000_000):06d}"
    now = datetime.utcnow()
    db.session.add(EmailOTP(user_id=user.id, code_hash=_hash(code), created_at=now,
                            expires_at=now + timedelta(minutes=TTL_MINUTES)))
    db.session.commit()
    first = user.name.split()[0]
    text = (f"Hi {first},\n\nYour CyberSafe verification code is: {code}\n\n"
            f"Enter it on the sign-up page to finish creating your account. "
            f"The code expires in {TTL_MINUTES} minutes.\n\n"
            f"If you didn't create a CyberSafe account, you can ignore this email.\n"
            f"We will never ask you to share this code with anyone.\n\nCyberSafe Portal")
    html = render_template("email/otp.html", name=first, code=code, minutes=TTL_MINUTES)
    sent = send_email(user.email, f"{code} is your CyberSafe verification code", text,
                      user_id=user.id, html=html)
    return sent


def check(user, code):
    """Return (ok, message)."""
    otp = latest(user.id)
    code = (code or "").strip().replace(" ", "")
    if otp is None:
        return False, "No active code. Please request a new one."
    if datetime.utcnow() > otp.expires_at:
        return False, "That code has expired. Please request a new one."
    if otp.tries >= MAX_TRIES:
        return False, "Too many wrong tries. Please request a new code."
    if not (len(code) == 6 and code.isdigit() and hmac.compare_digest(otp.code_hash, _hash(code))):
        otp.tries += 1
        db.session.commit()
        left = MAX_TRIES - otp.tries
        if left <= 0:
            return False, "Too many wrong tries. Please request a new code."
        return False, f"That code isn't right. {left} tr{'y' if left == 1 else 'ies'} left."
    otp.used_at = datetime.utcnow()
    user.email_verified = True
    db.session.commit()
    return True, "Email verified."
