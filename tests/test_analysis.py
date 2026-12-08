from app import db
from app.models import Question, QuizAttempt
from app.quiz.analysis import analyse_attempt, classify, history_summary

from .conftest import complete_all_lessons


def test_classification_thresholds(app):
    assert classify(0) == "Weak"
    assert classify(59.9) == "Weak"
    assert classify(60) == "Developing"
    assert classify(79.9) == "Developing"
    assert classify(80) == "Strong"
    assert classify(100) == "Strong"


def _take(client, correct_for):
    """Start an attempt and answer correctly only for topics in correct_for."""
    client.post("/quiz/begin")
    attempt = QuizAttempt.query.filter_by(submitted_at=None).one()
    data = {}
    for item in attempt.question_ids:
        q = db.session.get(Question, item["id"])
        if q.topic.slug in correct_for:
            data[f"q{q.id}"] = q.correct
        else:
            data[f"q{q.id}"] = next(x for x in "abcd" if x != q.correct)
    client.post(f"/quiz/attempt/{attempt.id}", data=data)
    return attempt


def test_topic_breakdown_and_weakest(user_client):
    complete_all_lessons(user_client)
    attempt = _take(user_client, {"phishing", "passwords"})
    a = analyse_attempt(attempt)
    assert a["score"] == 50.0
    by = {r["topic"].slug: r for r in a["topics"]}
    assert by["phishing"]["pct"] == 100 and by["phishing"]["label"] == "Strong"
    assert by["privacy"]["pct"] == 0 and by["privacy"]["label"] == "Weak"
    assert a["weakest"]["label"] == "Weak"
    assert a["strongest"]["label"] == "Strong"
    assert len(a["needs_revision"]) == 2
    assert len(a["review"]) == 20
    wrong = [r for r in a["review"] if not r["ok"]]
    assert all(r["chosen_label"] in "ABCD" and r["correct_label"] in "ABCD" for r in wrong)


def test_result_page_renders(user_client):
    complete_all_lessons(user_client)
    attempt = _take(user_client, {"phishing"})
    r = user_client.get(f"/quiz/result/{attempt.id}")
    assert r.status_code == 200
    assert b"Topic-wise performance" in r.data
    assert b"Your revision plan" in r.data


def test_history_improvement(user_client):
    complete_all_lessons(user_client)
    _take(user_client, {"phishing"})
    _take(user_client, {"phishing", "passwords", "privacy", "safe-browsing"})
    attempts = QuizAttempt.query.order_by(QuizAttempt.submitted_at).all()
    h = history_summary(attempts)
    assert h["improvement"] == 75.0
    assert h["best"] == 100.0
    assert len(h["trend"]) == 4
    r = user_client.get("/quiz/history")
    assert r.status_code == 200
    assert b"+75" in r.data
