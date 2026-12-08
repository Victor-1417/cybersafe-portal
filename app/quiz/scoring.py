"""Building and grading quiz attempts."""
import random
from datetime import datetime

from flask import current_app

from .. import db
from ..models import Question, QuizAnswer, QuizAttempt
from ..progress import basic_topics

LETTERS = "abcd"


def score_pct(correct, total):
    """Score = correct answers / total questions x 100, rounded to 1 decimal."""
    if total <= 0:
        return 0.0
    return round(correct / total * 100, 1)


def open_attempt(user_id, stage="basic"):
    return (QuizAttempt.query
            .filter_by(user_id=user_id, stage=stage, submitted_at=None)
            .order_by(QuizAttempt.started_at.desc())
            .first())


def create_attempt(user_id, rng=None):
    """Pick N random questions per basic topic and shuffle the option order."""
    rng = rng or random.Random()
    per_topic = current_app.config["QUESTIONS_PER_TOPIC"]
    items = []
    for topic in basic_topics():
        pool = Question.query.filter_by(topic_id=topic.id, level="basic").all()
        for q in rng.sample(pool, min(per_topic, len(pool))):
            order = list(LETTERS)
            rng.shuffle(order)
            items.append({"id": q.id, "order": "".join(order)})
    rng.shuffle(items)
    attempt = QuizAttempt(user_id=user_id, stage="basic", question_ids=items,
                          started_at=datetime.utcnow())
    db.session.add(attempt)
    db.session.commit()
    return attempt


def questions_for(attempt):
    """Questions in attempt order, each with its options in the shuffled display order.

    Option values are the original letters, so the page never reveals which one is correct.
    """
    by_id = {q.id: q for q in Question.query.filter(
        Question.id.in_([i["id"] for i in attempt.question_ids]))}
    out = []
    for n, item in enumerate(attempt.question_ids, start=1):
        q = by_id[item["id"]]
        opts = [(letter, getattr(q, f"option_{letter}")) for letter in item["order"]]
        out.append({"n": n, "id": q.id, "text": q.text, "topic": q.topic.name, "options": opts})
    return out


def grade_attempt(attempt, form):
    """Store each answer and the overall score. Unanswered questions count as wrong."""
    by_id = {q.id: q for q in Question.query.filter(
        Question.id.in_([i["id"] for i in attempt.question_ids]))}
    correct = 0
    for item in attempt.question_ids:
        q = by_id[item["id"]]
        chosen = form.get(f"q{q.id}")
        if not chosen or len(chosen) != 1 or chosen not in LETTERS:
            chosen = None
        ok = chosen == q.correct
        correct += ok
        db.session.add(QuizAnswer(attempt_id=attempt.id, question_id=q.id,
                                  chosen=chosen, is_correct=ok))
    attempt.submitted_at = datetime.utcnow()
    attempt.time_taken_s = max(1, int((attempt.submitted_at - attempt.started_at).total_seconds()))
    attempt.score_pct = score_pct(correct, len(attempt.question_ids))
    db.session.commit()
    return attempt


def create_topic_attempt(user_id, topic, track="core", rng=None):
    """A short quiz on one topic (Part 2+). Stage is "renewal" for renewal topics, else "topic"."""
    rng = rng or random.Random()
    n = current_app.config["TOPIC_QUIZ_QUESTIONS"]
    pool = Question.query.filter_by(topic_id=topic.id).all()
    items = []
    for q in rng.sample(pool, min(n, len(pool))):
        order = list(LETTERS)
        rng.shuffle(order)
        items.append({"id": q.id, "order": "".join(order)})
    attempt = QuizAttempt(user_id=user_id, stage="renewal" if topic.level == "renewal" else "topic",
                          topic_id=topic.id, track=track, question_ids=items,
                          started_at=datetime.utcnow())
    db.session.add(attempt)
    db.session.commit()
    return attempt


def open_topic_attempt(user_id, topic_id, track):
    return (QuizAttempt.query
            .filter_by(user_id=user_id, topic_id=topic_id, track=track, submitted_at=None)
            .order_by(QuizAttempt.started_at.desc())
            .first())
