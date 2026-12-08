import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app, db  # noqa: E402
from app.seed import seed_all  # noqa: E402
from config import TestConfig  # noqa: E402


@pytest.fixture
def app():
    app = create_app(TestConfig)
    with app.app_context():
        seed_all()
        ensure_videos()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def otp_from_email(email):
    """Read the newest verification code emailed to this address (tests can't see the hash)."""
    import re
    from app.models import EmailLog
    mail = (EmailLog.query.filter_by(to=email.strip().lower()).filter(EmailLog.subject.contains("verification code"))
            .order_by(EmailLog.id.desc()).first())
    return re.search(r"\b(\d{6})\b", mail.subject).group(1) if mail else None


def register(client, email="asha@example.com", password="Secure123pass", name="Asha Kumar",
             confirm=None, verify=True):
    """Sign up; by default also enter the emailed code, like a real user would."""
    r = client.post("/auth/register", data={
        "name": name, "email": email, "password": password,
        "confirm": confirm if confirm is not None else password,
    }, follow_redirects=True)
    if verify and b"Check Your Inbox" in r.data:
        r = client.post("/auth/verify", data={"code": otp_from_email(email)}, follow_redirects=True)
    return r


def login(client, email="asha@example.com", password="Secure123pass"):
    return client.post("/auth/login", data={"email": email, "password": password},
                       follow_redirects=True)


def complete_all_lessons(client):
    for slug in ("phishing", "passwords", "privacy", "safe-browsing"):
        client.post(f"/learn/{slug}/complete")


@pytest.fixture
def user_client(client):
    register(client)
    return client


def ensure_videos(duration=100.0):
    """Tests don't depend on rendered MP4s: give every topic a 100-second video row."""
    from app.models import Topic, Video
    for t in Topic.query.all():
        if t.video is None:
            db.session.add(Video(topic_id=t.id, title=t.name, file=f"videos/{t.slug}.mp4",
                                 duration_s=duration))
        else:
            t.video.duration_s = duration
    db.session.commit()


def answer_form(attempt, n_correct):
    """Form data answering the first n questions of a quiz attempt correctly, the rest wrong."""
    from app.models import Question
    form = {}
    for i, item in enumerate(attempt.question_ids):
        q = db.session.get(Question, item["id"])
        form[f"q{q.id}"] = q.correct if i < n_correct else next(l for l in "abcd" if l != q.correct)
    return form
