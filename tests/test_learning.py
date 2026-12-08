from app.models import LessonProgress

from .conftest import complete_all_lessons


def test_lessons_list_and_pages(user_client):
    r = user_client.get("/learn/")
    for name in (b"Phishing awareness", b"Password safety", b"Online privacy", b"Safe browsing"):
        assert name in r.data
    r = user_client.get("/learn/phishing")
    assert r.status_code == 200
    assert b"spot the red flags" in r.data
    assert user_client.get("/learn/not-a-topic").status_code == 404


def test_mark_complete_is_idempotent(user_client):
    user_client.post("/learn/phishing/complete")
    user_client.post("/learn/phishing/complete")
    assert LessonProgress.query.count() == 1


def test_quiz_locked_until_all_lessons_done(user_client):
    user_client.post("/learn/phishing/complete")
    r = user_client.post("/quiz/begin", follow_redirects=True)
    assert b"Finish all four lessons" in r.data
    complete_all_lessons(user_client)
    r = user_client.post("/quiz/begin")
    assert "/quiz/attempt/" in r.headers["Location"]


def test_dashboard_shows_progress(user_client):
    user_client.post("/learn/phishing/complete")
    r = user_client.get("/dashboard")
    assert b"lessons completed" in r.data
    assert b"Continue: Password safety" in r.data
