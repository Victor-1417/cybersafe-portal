from app.auth import routes as auth_routes
from app.models import User

from .conftest import login, register


def test_register_creates_hashed_user(client, app):
    r = register(client)
    assert r.status_code == 200
    assert b"Your account is ready" in r.data
    u = User.query.filter_by(email="asha@example.com").one()
    assert u.password_hash != "Secure123pass"
    assert u.check_password("Secure123pass")


def test_email_is_normalised_and_unique(client):
    register(client, email="Asha@Example.com")
    client.post("/auth/logout")
    r = register(client, email="asha@example.com")
    assert b"already exists" in r.data
    assert User.query.count() == 1


def test_weak_password_rejected(client):
    r = register(client, password="abcdefgh")
    assert b"at least one letter and one number" in r.data
    r = register(client, password="ab1")
    assert User.query.count() == 0


def test_mismatched_passwords_rejected(client):
    r = register(client, confirm="Different123")
    assert b"Passwords don" in r.data
    assert User.query.count() == 0


def test_login_success_and_failure(client):
    register(client)
    client.post("/auth/logout")
    r = login(client, password="wrong-pass1")
    assert b"Invalid email or password" in r.data
    r = login(client)
    assert b"Welcome back" in r.data


def test_login_rate_limit(client):
    auth_routes._failed.clear()
    register(client)
    client.post("/auth/logout")
    for _ in range(5):
        login(client, password="wrong-pass1")
    r = client.post("/auth/login", data={"email": "asha@example.com", "password": "Secure123pass"})
    assert r.status_code == 429
    auth_routes._failed.clear()


def test_protected_pages_redirect_when_logged_out(client):
    for url in ("/dashboard", "/learn/", "/learn/phishing", "/quiz/", "/quiz/history"):
        r = client.get(url)
        assert r.status_code == 302
        assert "/auth/login" in r.headers["Location"]


def test_open_redirect_blocked(client):
    register(client)
    client.post("/auth/logout")
    r = client.post("/auth/login?next=https://evil.example/",
                    data={"email": "asha@example.com", "password": "Secure123pass"})
    assert r.headers["Location"].endswith("/dashboard")


def test_password_reset_flow(app, client):
    from app.auth.routes import make_reset_token
    from app.models import EmailLog, User
    register(client)
    client.post("/auth/logout")
    r = client.post("/auth/forgot", data={"email": "nobody@example.com"})
    assert b"If an account exists" in r.data and EmailLog.query.filter(EmailLog.subject.contains("Reset")).count() == 0
    client.post("/auth/forgot", data={"email": "asha@example.com"})
    mail = EmailLog.query.filter(EmailLog.subject.contains("Reset")).one()
    user = User.query.filter_by(email="asha@example.com").first()
    token = make_reset_token(user)
    assert "/auth/reset/" in mail.body
    r = client.post(f"/auth/reset/{token}", data={"password": "NewPass123", "confirm": "NewPass123"},
                    follow_redirects=True)
    assert b"Password updated" in r.data
    assert b"Hi Asha" in login(client, password="NewPass123").data or \
        client.get("/dashboard").status_code == 200
    # the same link can't be used twice
    r = client.get(f"/auth/reset/{token}", follow_redirects=True)
    assert b"invalid or has expired" in r.data


def test_reset_rejects_bad_token(client):
    r = client.get("/auth/reset/not-a-token", follow_redirects=True)
    assert b"invalid or has expired" in r.data
