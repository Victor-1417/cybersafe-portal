import time
from urllib.parse import urlparse

from flask import current_app, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from .. import db
from .. import otp
from ..mailer import mail_enabled
from ..models import EmailLog, EmailOTP, User
from . import bp
from .forms import ForgotForm, LoginForm, RegisterForm, ResetForm, VerifyForm

# Failed login tracking per email: {email: [fail_count, locked_until]}
_failed = {}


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
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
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
        sent = otp.issue(user)
        session["verify_uid"] = user.id
        _flash_sent(sent, user.email)
        return redirect(url_for("auth.verify"))
    return render_template("auth/register.html", form=form)


def _flash_sent(sent, email):
    if sent:
        flash(f"We've emailed a 6-digit code to {email}.", "success")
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
    elif otp.issue(user):
        flash("A new code is on its way. Check your inbox.", "success")
    else:
        _flash_sent(False, user.email)
    return redirect(url_for("auth.verify"))


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    form = LoginForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        count, locked_until = _failed.get(email, [0, 0])
        now = time.time()
        if locked_until > now:
            wait = int(locked_until - now) + 1
            flash(f"Too many failed attempts. Try again in {wait} seconds.", "error")
            return render_template("auth/login.html", form=form), 429

        user = User.query.filter_by(email=email).first()
        if user and user.check_password(form.password.data):
            _failed.pop(email, None)
            if not user.email_verified:
                session["verify_uid"] = user.id
                if not otp.seconds_until_resend(user.id):
                    if not otp.issue(user):
                        _flash_sent(False, user.email)
                        return redirect(url_for("auth.verify"))
                flash("Please verify your email first. We've sent you a 6-digit code.", "info")
                return redirect(url_for("auth.verify"))
            login_user(user, remember=form.remember.data)
            flash(f"Welcome back, {user.name.split()[0]}.", "success")
            return redirect(_safe_next(request.args.get("next")) or url_for("main.dashboard"))

        count += 1
        if count >= current_app.config["MAX_LOGIN_FAILS"]:
            _failed[email] = [0, now + current_app.config["LOGIN_LOCK_SECONDS"]]
            flash("Too many failed attempts. Please wait a minute and try again.", "error")
        else:
            _failed[email] = [count, 0]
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
        user = User.query.filter_by(email=form.email.data.strip().lower()).first()
        if user:
            from ..certs import site_url
            from ..mailer import send_email
            link = site_url(url_for("auth.reset", token=make_reset_token(user)))
            send_email(user.email, "Reset your CyberSafe password",
                       f"Hi {user.name},\n\nSomeone (hopefully you) asked to reset your CyberSafe "
                       f"password. Open this link within one hour to choose a new one:\n{link}\n\n"
                       f"If you didn't ask for this, ignore this email; your password won't change.\n\n"
                       f"CyberSafe Portal", user_id=user.id)
        sent = True  # same message either way, so the form doesn't reveal who has an account
    from ..mailer import mail_enabled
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
        _failed.pop(user.email, None)
        flash("Password updated. You can log in now.", "success")
        return redirect(url_for("auth.login"))
    return render_template("auth/reset.html", form=form)
