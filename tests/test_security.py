"""Login locks, email limits, bot trap, time zone, cookies, account export/delete, privacy."""
import json
from datetime import datetime, timedelta

from app import create_app, db, throttle
from app.models import Certificate, EmailLog, LessonProgress, QuizAttempt, Throttle, User
from config import TestConfig

from .conftest import complete_all_lessons, login, register


def test_login_lock_is_kept_in_the_database_and_doubles(app, client):
    register(client)
    client.post("/auth/logout")
    for _ in range(5):
        login(client, password="wrong-pass1")
    row = Throttle.query.filter_by(key="login:email:asha@example.com").one()
    assert row.strikes == 1 and row.locked_until > datetime.utcnow()
    assert client.post("/auth/login", data={"email": "asha@example.com",
                                            "password": "Secure123pass"}).status_code == 429
    # after the lock ends, the next round of 5 wrong tries locks for twice as long
    row.locked_until = datetime.utcnow() - timedelta(seconds=1)
    db.session.commit()
    for _ in range(5):
        login(client, password="wrong-pass1")
    row = Throttle.query.filter_by(key="login:email:asha@example.com").one()
    assert 110 <= (row.locked_until - datetime.utcnow()).total_seconds() <= 121


def test_successful_login_clears_the_counter(app, client):
    register(client)
    client.post("/auth/logout")
    login(client, password="wrong-pass1")
    login(client)
    assert Throttle.query.filter_by(key="login:email:asha@example.com").first() is None


def test_lock_survives_a_restart(app, client):
    register(client)
    client.post("/auth/logout")
    for _ in range(5):
        login(client, password="wrong-pass1")
    # a brand-new app object (like a server restart) still sees the lock
    assert throttle.wait("login:email:asha@example.com") > 0


def test_forgot_password_emails_are_limited_per_address(app, client):
    register(client)
    client.post("/auth/logout")
    for _ in range(6):
        r = client.post("/auth/forgot", data={"email": "asha@example.com"})
        assert b"If an account exists" in r.data       # same answer every time
    sent = EmailLog.query.filter(EmailLog.subject.contains("Reset")).count()
    assert sent == app.config["RESETS_PER_EMAIL_HOUR"]


def test_sign_up_codes_are_limited(app, client):
    register(client, verify=False)
    user = User.query.one()
    for _ in range(10):
        client.post("/auth/verify/resend")
        # skip the 60-second wait between codes
        from app.models import EmailOTP
        for o in EmailOTP.query.filter_by(user_id=user.id):
            o.created_at -= timedelta(minutes=2)
        db.session.commit()
    codes = EmailLog.query.filter(EmailLog.subject.contains("verification code")).count()
    assert codes == app.config["CODES_PER_USER_HOUR"]


def test_daily_email_cap_pauses_sign_ups(app, client):
    app.config["AUTH_EMAILS_PER_DAY"] = 1
    register(client, verify=False)                       # uses the one email
    r = client.post("/auth/register", data={"name": "Ravi K", "email": "ravi@example.com",
                                            "password": "Secure123pass", "confirm": "Secure123pass"})
    assert r.status_code == 429 and b"paused for today" in r.data
    assert User.query.filter_by(email="ravi@example.com").first() is None


def test_bot_trap_creates_nothing(app, client):
    r = client.post("/auth/register", data={"name": "Bot", "email": "bot@example.com",
                                            "password": "Secure123pass", "confirm": "Secure123pass",
                                            "website": "http://spam.example"})
    assert r.status_code == 302 and User.query.count() == 0 and EmailLog.query.count() == 0


def test_sign_ups_limited_per_network(app, client):
    app.config["SIGNUPS_PER_IP_HOUR"] = 2
    for i in range(3):
        r = client.post("/auth/register", data={"name": "Person", "email": f"p{i}@example.com",
                                                "password": "Secure123pass", "confirm": "Secure123pass"})
    assert r.status_code == 429 and User.query.count() == 2


def test_cleanup_removes_old_counters(app):
    db.session.add(Throttle(key="x", count=1, updated_at=datetime.utcnow() - timedelta(days=3)))
    db.session.add(Throttle(key="y", count=1))
    db.session.commit()
    assert throttle.cleanup() == 1 and Throttle.query.one().key == "y"


def test_reminders_use_indian_time(app):
    from app.timeutil import local_now
    assert app.config["TIMEZONE"] == "Asia/Kolkata"
    assert local_now().utcoffset() == timedelta(hours=5, minutes=30)


def test_scheduler_runs_in_portal_time_zone(monkeypatch):
    from app import scheduler

    class Cfg(TestConfig):
        TESTING = False
        SCHEDULER_ENABLED = True
    app = create_app(Cfg)
    app.testing = False
    monkeypatch.setattr(scheduler, "_scheduler", None)
    s = scheduler.start(app)
    try:
        assert str(s.timezone) == "Asia/Kolkata"
        job = s.get_job("renewal_check")
        assert "hour='8'" in str(job.trigger)
    finally:
        s.shutdown(wait=False)
        monkeypatch.setattr(scheduler, "_scheduler", None)


def test_secure_cookies_follow_https_base_url(monkeypatch):
    import importlib
    import config
    monkeypatch.setenv("BASE_URL", "https://portal.example.org")
    importlib.reload(config)
    assert config.Config.SESSION_COOKIE_SECURE and config.Config.REMEMBER_COOKIE_SECURE
    monkeypatch.setenv("BASE_URL", "http://localhost:5001")
    importlib.reload(config)
    assert not config.Config.SESSION_COOKIE_SECURE


def test_proxy_address_is_used_on_render(monkeypatch):
    import importlib
    import config
    monkeypatch.setenv("RENDER", "true")
    importlib.reload(config)
    assert config.Config.TRUST_PROXY == 1
    monkeypatch.delenv("RENDER")
    importlib.reload(config)
    assert config.Config.TRUST_PROXY == 0


def test_privacy_page_is_public(client):
    r = client.get("/privacy")
    assert r.status_code == 200 and b"Privacy Notice" in r.data and b"Delete My Account" in r.data
    assert b"Privacy Notice" in client.get("/auth/register").data


def test_export_my_data(app, client):
    register(client)
    complete_all_lessons(client)
    r = client.get("/account/export")
    assert r.status_code == 200 and "attachment" in r.headers["Content-Disposition"]
    data = json.loads(r.data)
    assert data["account"]["email"] == "asha@example.com"
    assert len(data["lessons_completed"]) >= 4
    assert "password_hash" not in r.get_data(as_text=True) and "code_hash" not in r.get_data(as_text=True)


def test_delete_account_needs_password_and_word(app, client):
    register(client)
    client.post("/account/delete", data={"password": "wrong", "confirm": "DELETE"})
    assert User.query.count() == 1
    client.post("/account/delete", data={"password": "Secure123pass", "confirm": "nope"})
    assert User.query.count() == 1


def test_delete_account_removes_everything(app, user_client):
    from .test_journey import certify
    client = user_client
    complete_all_lessons(client)
    certify(client)
    assert Certificate.query.count() == 1
    r = client.post("/account/delete", data={"password": "Secure123pass", "confirm": "delete"},
                    follow_redirects=True)
    assert b"have been deleted" in r.data
    assert User.query.count() == 0 and Certificate.query.count() == 0
    assert QuizAttempt.query.count() == 0 and LessonProgress.query.count() == 0
    assert EmailLog.query.count() == 0
    assert client.get("/dashboard").status_code == 302       # logged out


def test_admin_cannot_delete_themselves(app, client):
    register(client)
    u = User.query.one(); u.role = "admin"; db.session.commit()
    client.post("/account/delete", data={"password": "Secure123pass", "confirm": "DELETE"})
    assert User.query.count() == 1


def test_account_page_and_sidebar_link(client):
    register(client)
    r = client.get("/account")
    assert r.status_code == 200 and b"Download My Data" in r.data
    assert b'href="/account"' in client.get("/dashboard").data
