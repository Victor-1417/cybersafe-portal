from urllib.parse import urlparse

from flask import current_app, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from .. import db
from .. import otp
from .. import throttle
from ..mailer import mail_enabled
from ..models import EmailLog, EmailOTP, User
from . import bp
from .forms import ForgotForm, LoginForm, RegisterForm, ResetForm, VerifyForm



def _human(seconds):
    if seconds <= 90:
        return f"{seconds} seconds"
    return f"{(seconds + 59) // 60} minutes"


def _login_key(email):
    return f"login:email:{email}"


def _issue_code(user):
    """Email a sign-up code, within the per-account and site-wide email limits."""
    cfg = current_app.config
    if not throttle.allow(f"code:user:{user.id}", cfg["CODES_PER_USER_HOUR"], 3600):
        return "limit"
    if not throttle.allow("mail:auth:day", cfg["AUTH_EMAILS_PER_DAY"], 86400):
        return "paused"
    return "sent" if otp.issue(user) else "failed"


def _safe_next(target):
    if not target:
        return None
    parts = urlparse(target)
    if parts.scheme or parts.netloc or not target.startswith("/"):
        return None
    return target


@bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    form = RegisterForm()
    if request.method == "POST" and request.form.get("website"):
        # the hidden "website" box is invisible to people; only form-filling bots type in it
        return redirect(url_for("main.home"))
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        cfg = current_app.config
        if throttle.wait("mail:auth:day"):
            flash("New sign-ups are paused for today because the portal reached its daily email "
                  "limit. Please try again tomorrow.", "error")
            return render_template("auth/register.html", form=form), 429
        ip = throttle.client_ip()
        if (not throttle.allow(f"signup:ip:{ip}", cfg["SIGNUPS_PER_IP_HOUR"], 3600)
                or not throttle.allow(f"signup:email:{email}", 5, 3600)):
            flash("Too many sign-up attempts. Please try again in an hour.", "error")
            return render_template("auth/register.html", form=form), 429
        # An unverified sign-up for this email (e.g. a typo or someone else's attempt)
        # never became an account, so the real owner can register over it.
        stale = User.query.filter_by(email=email, email_verified=False).first()
        if stale:
            EmailOTP.query.filter_by(user_id=stale.id).delete()
            # keep the email history but unlink it (PostgreSQL enforces the foreign key)
            EmailLog.query.filter_by(user_id=stale.id).update({"user_id": None})
            db.session.delete(stale)
            db.session.commit()
        user = User(name=form.name.data.strip(), email=email, email_verified=False)
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        sent = _issue_code(user)
        session["verify_uid"] = user.id
        _flash_sent(sent, user.email)
        return redirect(url_for("auth.verify"))
    return render_template("auth/register.html", form=form)


def _flash_sent(sent, email):
    if sent in (True, "sent"):
        flash(f"We've emailed a 6-digit code to {email}.", "success")
    elif sent == "limit":
        flash("You've asked for several codes in the last hour. Please use the latest code, "
              "or try again later.", "error")
    elif sent == "paused":
        flash("The portal reached today's email limit. Please try again tomorrow.", "error")
    else:
        flash("We couldn't send the email just now. Please try \"Send a new code\" in a minute, "
              "or contact the portal admin.", "error")


def _pending_user():
    uid = session.get("verify_uid")
    user = db.session.get(User, uid) if uid else None
    return user if user and not user.email_verified else None


@bp.route("/verify", methods=["GET", "POST"])
def verify():
    user = _pending_user()
    if user is None:
        return redirect(url_for("main.dashboard") if current_user.is_authenticated else url_for("auth.login"))
    form = VerifyForm()
    if form.validate_on_submit():
        ok, message = otp.check(user, form.code.data)
        if ok:
            session.pop("verify_uid", None)
            login_user(user)
            flash(f"Email verified. Welcome, {user.name.split()[0]}! Your account is ready.", "success")
            return redirect(url_for("main.dashboard"))
        form.code.errors.append(message)
    return render_template("auth/verify.html", form=form, email=user.email,
                           wait=otp.seconds_until_resend(user.id), dev_mode=not mail_enabled())


@bp.route("/verify/resend", methods=["POST"])
def resend():
    user = _pending_user()
    if user is None:
        return redirect(url_for("auth.login"))
    wait = otp.seconds_until_resend(user.id)
    if wait:
        flash(f"Please wait {wait} seconds before asking for a new code.", "info")
    else:
        result = _issue_code(user)
        if result == "sent":
            flash("A new code is on its way. Check your inbox.", "success")
        else:
            _flash_sent(result, user.email)
    return redirect(url_for("auth.verify"))


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    form = LoginForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        cfg = current_app.config
        ip_key = f"login:ip:{throttle.client_ip()}"
        wait = max(throttle.wait(_login_key(email)), throttle.wait(ip_key))
        if wait:
            flash(f"Too many failed attempts. Try again in {_human(wait)}.", "error")
            return render_template("auth/login.html", form=form), 429

        user = User.query.filter_by(email=email).first()
        if user and user.check_password(form.password.data):
            throttle.clear(_login_key(email))
            if not user.email_verified:
                session["verify_uid"] = user.id
                if not otp.seconds_until_resend(user.id):
                    result = _issue_code(user)
                    if result != "sent":
                        _flash_sent(result, user.email)
                        return redirect(url_for("auth.verify"))
                flash("Please verify your email first. We've sent you a 6-digit code.", "info")
                return redirect(url_for("auth.verify"))
            login_user(user, remember=form.remember.data)
            flash(f"Welcome back, {user.name.split()[0]}.", "success")
            return redirect(_safe_next(request.args.get("next")) or url_for("main.dashboard"))

        # Count the failure for this account (lock doubles each time) and for this network
        locked = max(
            throttle.hit(_login_key(email), cfg["MAX_LOGIN_FAILS"], 900,
                         cfg["LOGIN_LOCK_SECONDS"], escalate=True),
            throttle.hit(ip_key, cfg["IP_LOGIN_FAILS"], 900, 900))
        if locked:
            flash(f"Too many failed attempts. Please wait {_human(locked)} and try again.", "error")
        else:
            flash("Invalid email or password.", "error")
    return render_template("auth/login.html", form=form)


@bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    flash("You've been logged out.", "info")
    return redirect(url_for("main.home"))


RESET_MAX_AGE = 3600  # reset links work for one hour


def _reset_serializer():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="password-reset")


def make_reset_token(user):
    # The current hash is part of the token, so a link stops working once it has been used.
    return _reset_serializer().dumps({"id": user.id, "h": user.password_hash[-12:]})


def user_from_token(token):
    try:
        data = _reset_serializer().loads(token, max_age=RESET_MAX_AGE)
    except (BadSignature, SignatureExpired):
        return None
    user = db.session.get(User, data.get("id"))
    if user is None or user.password_hash[-12:] != data.get("h"):
        return None
    return user


@bp.route("/forgot", methods=["GET", "POST"])
def forgot():
    form = ForgotForm()
    sent = False
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        cfg = current_app.config
        user = User.query.filter_by(email=email).first()
        allowed = (throttle.allow(f"reset:ip:{throttle.client_ip()}", cfg["RESETS_PER_IP_HOUR"], 3600)
                   and throttle.allow(f"reset:email:{email}", cfg["RESETS_PER_EMAIL_HOUR"], 3600))
        if user and allowed and throttle.allow("mail:auth:day", cfg["AUTH_EMAILS_PER_DAY"], 86400):
            from ..certs import site_url
            from ..mailer import send_email
            link = site_url(url_for("auth.reset", token=make_reset_token(user)))
            send_email(user.email, "Reset your CyberSafe password",
                       f"Hi {user.name},\n\nSomeone (hopefully you) asked to reset your CyberSafe "
                       f"password. Open this link within one hour to choose a new one:\n{link}\n\n"
                       f"If you didn't ask for this, ignore this email; your password won't change.\n\n"
                       f"CyberSafe Portal", user_id=user.id)
        sent = True  # same message either way, so the form doesn't reveal who has an account
    return render_template("auth/forgot.html", form=form, sent=sent, dev_mode=not mail_enabled())


@bp.route("/reset/<token>", methods=["GET", "POST"])
def reset(token):
    user = user_from_token(token)
    if user is None:
        flash("That reset link is invalid or has expired. Please request a new one.", "error")
        return redirect(url_for("auth.forgot"))
    form = ResetForm()
    if form.validate_on_submit():
        user.set_password(form.password.data)
        db.session.commit()
        throttle.clear(_login_key(user.email))
        flash("Password updated. You can log in now.", "success")
        return redirect(url_for("auth.login"))
    return render_template("auth/reset.html", form=form)
