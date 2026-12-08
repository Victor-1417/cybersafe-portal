"""Shared helpers for a learner's progress through Part 1."""
from .models import Lesson, LessonProgress, QuizAttempt, Topic


def basic_topics():
    return Topic.query.filter_by(level="basic").order_by(Topic.order).all()


def completed_lesson_ids(user_id):
    return {p.lesson_id for p in LessonProgress.query.filter_by(user_id=user_id)}


def topic_statuses(user_id):
    """Return a list of dicts: topic, lesson, done (bool)."""
    done = completed_lesson_ids(user_id)
    rows = []
    for t in basic_topics():
        lesson = Lesson.query.filter_by(topic_id=t.id).order_by(Lesson.order).first()
        rows.append({"topic": t, "lesson": lesson, "done": bool(lesson and lesson.id in done)})
    return rows


def quiz_unlocked(user_id):
    rows = topic_statuses(user_id)
    return bool(rows) and all(r["done"] for r in rows)


def submitted_attempts(user_id, stage="basic"):
    return (QuizAttempt.query
            .filter_by(user_id=user_id, stage=stage)
            .filter(QuizAttempt.submitted_at.isnot(None))
            .order_by(QuizAttempt.submitted_at)
            .all())
