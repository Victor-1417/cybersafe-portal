from app import db
import re
from collections import Counter

from app.models import Question, QuizAttempt
from app.quiz.scoring import score_pct

from .conftest import complete_all_lessons, register


def _start(client):
    complete_all_lessons(client)
    r = client.post("/quiz/begin")
    attempt_id = int(r.headers["Location"].rstrip("/").split("/")[-1])
    return db.session.get(QuizAttempt, attempt_id)


def test_attempt_has_20_questions_5_per_topic(user_client):
    attempt = _start(user_client)
    ids = [i["id"] for i in attempt.question_ids]
    assert len(ids) == 20 and len(set(ids)) == 20
    topics = Counter(db.session.get(Question, i).topic.slug for i in ids)
    assert set(topics.values()) == {5}


def test_quiz_page_does_not_reveal_answers(user_client):
    attempt = _start(user_client)
    html = user_client.get(f"/quiz/attempt/{attempt.id}").get_data(as_text=True)
    assert html.count('type="radio"') == 80
    for q in Question.query.all():
        assert q.explanation not in html
    assert "correct" not in re.sub(r"<script.*?</script>", "", html, flags=re.S).lower()


def test_begin_resumes_unfinished_attempt(user_client):
    a1 = _start(user_client)
    r = user_client.post("/quiz/begin")
    assert r.headers["Location"].endswith(f"/quiz/attempt/{a1.id}")


def test_grading_all_correct_and_partial(user_client):
    attempt = _start(user_client)
    qs = {q.id: q for q in Question.query.all()}
    ids = [i["id"] for i in attempt.question_ids]
    answers = {f"q{i}": qs[i].correct for i in ids[:15]}  # 15 right, 5 unanswered
    r = user_client.post(f"/quiz/attempt/{attempt.id}", data=answers)
    assert f"/quiz/result/{attempt.id}" in r.headers["Location"]
    assert attempt.score_pct == 75.0
    assert len(attempt.answers) == 20
    assert sum(a.is_correct for a in attempt.answers) == 15


def test_invalid_answer_value_counts_as_wrong(user_client):
    attempt = _start(user_client)
    ids = [i["id"] for i in attempt.question_ids]
    user_client.post(f"/quiz/attempt/{attempt.id}", data={f"q{ids[0]}": "z"})
    assert attempt.score_pct == 0.0


def test_submitted_attempt_cannot_be_resubmitted(user_client):
    attempt = _start(user_client)
    user_client.post(f"/quiz/attempt/{attempt.id}", data={})
    r = user_client.post(f"/quiz/attempt/{attempt.id}", data={})
    assert "/quiz/result/" in r.headers["Location"]
    assert len(attempt.answers) == 20


def test_other_users_cannot_see_attempt(user_client, app):
    attempt = _start(user_client)
    user_client.post(f"/quiz/attempt/{attempt.id}", data={})
    user_client.post("/auth/logout")
    register(user_client, email="other@example.com")
    assert user_client.get(f"/quiz/result/{attempt.id}").status_code == 404
    assert user_client.get(f"/quiz/attempt/{attempt.id}").status_code == 404


def test_score_formula():
    assert score_pct(8, 10) == 80.0
    assert score_pct(0, 20) == 0.0
    assert score_pct(1, 3) == 33.3
    assert score_pct(0, 0) == 0.0
