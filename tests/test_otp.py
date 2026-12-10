from datetime import datetime, timedelta

from app import db
from app.models import EmailLog, EmailOTP, User

from .conftest import login, otp_from_email, register


def test_signup_sends_code_and_blocks_until_verified(client):
    r = register(client, verify=False)
    assert b"Check Your Inbox" in r.data
    u = User.query.filter_by(email="asha@example.com").one()
    assert not u.email_verified
    mail = EmailLog.query.one()
    assert "verification code" in mail.subject and otp_from_email(u.email) in mail.body
    assert client.get("/dashboard").status_code == 302          # not logged in yet
    assert EmailOTP.query.one().code_hash != otp_from_email(u.email)  # only a hash is stored


def test_correct_code_verifies_and_logs_in(client):
    r = register(client)
    assert b"Email verified" in r.data
    assert User.query.one().email_verified
    assert client.get("/dashboard").status_code == 200


def test_wrong_code_and_lockout_after_five_tries(client):
    register(client, verify=False)
    good = otp_from_email("asha@example.com")
    bad = "000000" if good != "000000" else "111111"
    for i in range(4):
        r = client.post("/auth/verify", data={"code": bad})
        assert b"isn&#39;t right" in r.data or b"isn't right" in r.data
    r = client.post("/auth/verify", data={"code": bad})
    assert b"Too many wrong tries" in r.data
    r = client.post("/auth/verify", data={"code": good})        # even the right code is refused now
    assert b"Too many wrong tries" in r.data and not User.query.one().email_verified


def test_expired_code(client):
    register(client, verify=False)
    EmailOTP.query.one().expires_at = datetime.utcnow() - timedelta(seconds=1)
    db.session.commit()
    r = client.post("/auth/verify", data={"code": otp_from_email("asha@example.com")})
    assert b"expired" in r.data


def test_resend_cooldown_and_new_code(client):
    register(client, verify=False)
    first = otp_from_email("asha@example.com")
    r = client.post("/auth/verify/resend", follow_redirects=True)
    assert b"Please wait" in r.data and EmailLog.query.count() == 1
    EmailOTP.query.one().created_at = datetime.utcnow() - timedelta(seconds=61)
    db.session.commit()
    client.post("/auth/verify/resend")
    assert EmailLog.query.count() == 2 and EmailOTP.query.count() == 1   # old code cancelled
    r = client.post("/auth/verify", data={"code": otp_from_email("asha@example.com")}, follow_redirects=True)
    assert b"Email verified" in r.data or first == otp_from_email("asha@example.com")


def test_unverified_login_goes_to_verify(client):
    register(client, verify=False)
    client.get("/")  # new session
    with client.session_transaction() as s:
        s.clear()
    r = login(client)
    assert b"Please verify your email first" in r.data and b"Check Your Inbox" in r.data


def test_real_owner_can_register_over_unverified_signup(client):
    register(client, name="Someone Else", verify=False)
    with client.session_transaction() as s:
        s.clear()
    r = register(client, name="Asha Kumar")
    assert b"Email verified" in r.data
    assert User.query.one().name == "Asha Kumar"


def test_verified_email_cannot_be_registered_again(client):
    register(client)
    client.post("/auth/logout")
    r = register(client, name="Another")
    assert b"already exists" in r.data


def test_email_message_headers(app):
    from app.mailer import build_message
    cfg = {"MAIL_SENDER": "CyberSafe <no-reply@other.example>", "MAIL_USERNAME": "portal@gmail.com"}
    m = build_message(cfg, "a@example.com", "123456 is your code", "text", "<p>html</p>")
    assert "portal@gmail.com" in m["From"]                       # From matches the sending account
    assert m["Date"] and m["Message-ID"].endswith("@gmail.com>")
    assert m.is_multipart() and [p.get_content_type() for p in m.iter_parts()] == ["text/plain", "text/html"]


def test_relay_service_keeps_configured_sender(app):
    from app.mailer import build_message
    cfg = {"MAIL_SENDER": "CyberSafe Portal <info.portal@gmail.com>", "MAIL_USERNAME": "8a1b2c001@smtp-brevo.com"}
    m = build_message(cfg, "a@example.com", "123456 is your code", "text")
    assert m["From"] == "CyberSafe Portal <info.portal@gmail.com>"


def test_mail_failure_does_not_trap_the_user(app, client):
    app.config.update(MAIL_SERVER="127.0.0.1", MAIL_PORT=1, MAIL_USERNAME="x@example.com",
                      MAIL_PASSWORD="not-an-app-password")
    r = register(client, verify=False)
    assert b"couldn&#39;t send the email" in r.data or b"couldn't send the email" in r.data
    mail = EmailLog.query.one()
    assert mail.status == "Failed" and mail.error
    assert b"Check Your Inbox" in r.data        # still on the code page, can resend later


def test_no_password_means_log_mode(app):
    from app.mailer import mail_enabled
    assert not mail_enabled({"MAIL_SERVER": "smtp.gmail.com", "MAIL_USERNAME": "a@gmail.com", "MAIL_PASSWORD": ""})
    assert mail_enabled({"MAIL_SERVER": "smtp.gmail.com", "MAIL_USERNAME": "a@gmail.com", "MAIL_PASSWORD": "abcdabcdabcdabcd"})
