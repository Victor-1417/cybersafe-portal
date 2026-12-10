"""Publishing an update (restart + content sync) must never remove accounts or progress."""
import os
import tempfile

from app import create_app, db
from app.models import LessonProgress, Question, User
from config import TestConfig

from .conftest import complete_all_lessons, login, register


def test_content_sync_keeps_users_and_progress(app, client):
    from app.seed import seed_all
    register(client)
    complete_all_lessons(client)
    users, progress, questions = User.query.count(), LessonProgress.query.count(), Question.query.count()
    seed_all()
    seed_all()
    assert User.query.count() == users
    assert LessonProgress.query.count() == progress
    assert Question.query.count() == questions          # no duplicated content
    client.get("/auth/logout")
    r = login(client)
    assert r.status_code == 200 and b"Invalid email or password" not in r.data


def test_restart_with_auto_update_keeps_accounts():
    path = os.path.join(tempfile.mkdtemp(), "site.db")

    class Live(TestConfig):
        SQLALCHEMY_DATABASE_URI = "sqlite:///" + path
        AUTO_UPDATE_CONTENT = True
        TESTING = False   # behave like the real server at start-up

    first = create_app(Live)                     # first deploy: builds tables + content
    with first.app_context():
        u = User(name="Real Customer", email="customer@example.com", email_verified=True)
        u.set_password("Secure123pass")
        db.session.add(u)
        db.session.commit()
        db.session.remove()
    second = create_app(Live)                    # next deploy: same database, new code
    with second.app_context():
        assert User.query.filter_by(email="customer@example.com").first().check_password("Secure123pass")
        assert Question.query.count() > 0
        db.session.remove()


def test_uploaded_video_survives_content_sync(app, client):
    from app.models import Video
    from app.seed import seed_all
    v = Video.query.first()
    v.file = "uploads/phishing-123.mp4"
    db.session.commit()
    seed_all()
    assert db.session.get(Video, v.id).file == "uploads/phishing-123.mp4"


def test_healthz(client):
    assert client.get("/healthz").get_json() == {"status": "ok"}


def test_admin_email_promotes_verified_account(app):
    from app import _promote_admins
    u = User(name="Owner", email="owner@example.com", email_verified=True)
    u.set_password("Secure123pass")
    db.session.add(u)
    db.session.commit()
    app.config["ADMIN_EMAIL"] = "Owner@example.com"
    _promote_admins(app)
    assert u.role == "admin"
