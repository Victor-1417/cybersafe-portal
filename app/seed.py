"""Load topics, lessons, questions, simulation scenarios and videos from data/ and
static/videos/manifest.json. Safe to run more than once: rows are matched and updated."""
import json
import os

from . import db
from .models import Lesson, Question, SimulationScenario, Topic, Video

BASE = os.path.dirname(os.path.dirname(__file__))
DATA_DIR = os.path.join(BASE, "data")
VIDEO_MANIFEST = os.path.join(os.path.dirname(__file__), "static", "videos", "manifest.json")

LESSON_FILES = ["lessons.json", "lessons_advanced.json", "lessons_renewal.json"]
QUESTION_FILES = ["questions.json", "questions_advanced.json", "questions_renewal.json"]
LEVEL_ORDER = {"basic": 0, "advanced": 100, "renewal": 200}


def _load(name):
    path = os.path.join(DATA_DIR, name)
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def seed_topics():
    added = 0
    for fname in LESSON_FILES:
        for i, t in enumerate(_load(fname), start=1):
            topic = Topic.query.filter_by(slug=t["slug"]).first()
            if topic is None:
                topic = Topic(slug=t["slug"])
                db.session.add(topic)
                added += 1
            topic.name = t["name"]
            topic.level = t.get("level", "basic")
            topic.order = LEVEL_ORDER.get(topic.level, 300) + i
            topic.summary = t["summary"]
            db.session.flush()

            lesson = Lesson.query.filter_by(topic_id=topic.id).first()
            if lesson is None:
                lesson = Lesson(topic_id=topic.id)
                db.session.add(lesson)
            lesson.title = t["title"]
            lesson.body_html = json.dumps(t["sections"])
            lesson.tips = t["tips"]
            lesson.example = t["example"]
            lesson.order = 1
    db.session.flush()
    return added


def seed_questions():
    topics = {t.slug: t for t in Topic.query.all()}
    added = 0
    for fname in QUESTION_FILES:
        for q in _load(fname):
            topic = topics[q["topic"]]
            row = Question.query.filter_by(topic_id=topic.id, text=q["q"]).first()
            if row is None:
                row = Question(topic_id=topic.id, text=q["q"])
                db.session.add(row)
                added += 1
            row.level = topic.level
            row.option_a, row.option_b, row.option_c, row.option_d = q["options"]
            row.correct = q["answer"]
            row.explanation = q["why"]
    db.session.flush()
    return added


def seed_simulations():
    added = 0
    for s in _load("simulations.json"):
        row = SimulationScenario.query.filter_by(slug=s["slug"]).first()
        if row is None:
            row = SimulationScenario(slug=s["slug"])
            db.session.add(row)
            added += 1
        row.track = s["track"]
        row.channel = s["channel"]
        row.sender = s["sender"]
        row.message = s["message"]
        row.question = s.get("question", "What would you do?")
        row.options = s["options"]
        row.correct = s["answer"]
        row.explanation = s["why"]
        row.flags = s.get("flags", [])
        row.topic_slug = s.get("topic")
    db.session.flush()
    return added


def seed_videos(manifest_path=VIDEO_MANIFEST):
    """Register rendered videos. Each manifest entry: slug, title, file, captions, poster, duration."""
    if not os.path.exists(manifest_path):
        return 0
    with open(manifest_path, encoding="utf-8") as f:
        manifest = json.load(f)
    topics = {t.slug: t for t in Topic.query.all()}
    count = 0
    for v in manifest:
        topic = topics.get(v["slug"])
        if topic is None:
            continue
        row = Video.query.filter_by(topic_id=topic.id).first()
        if row is None:
            row = Video(topic_id=topic.id)
            db.session.add(row)
        elif row.file and "uploads/" in row.file:
            continue  # an admin replaced this video: keep their upload
        row.title = v["title"]
        row.file = v["file"]
        row.captions = v.get("captions")
        row.poster = v.get("poster")
        row.duration_s = float(v["duration"])
        count += 1
    db.session.flush()
    return count


def upgrade_schema():
    """Add columns introduced after Part 1 to an existing database (SQLite/MySQL)."""
    from sqlalchemy import inspect, text
    insp = inspect(db.engine)
    if "users" in insp.get_table_names():
        ucols = {c["name"] for c in insp.get_columns("users")}
        if "email_verified" not in ucols:
            # accounts created before email verification existed count as verified
            with db.engine.begin() as conn:
                conn.execute(text("ALTER TABLE users ADD COLUMN email_verified BOOLEAN NOT NULL DEFAULT TRUE"))
    if "quiz_attempts" not in insp.get_table_names():
        return
    cols = {c["name"] for c in insp.get_columns("quiz_attempts")}
    with db.engine.begin() as conn:
        if "topic_id" not in cols:
            conn.execute(text("ALTER TABLE quiz_attempts ADD COLUMN topic_id INTEGER REFERENCES topics(id)"))
        if "track" not in cols:
            conn.execute(text("ALTER TABLE quiz_attempts ADD COLUMN track VARCHAR(20) DEFAULT 'core'"))
            conn.execute(text("UPDATE quiz_attempts SET track = 'core' WHERE track IS NULL"))


def seed_all():
    upgrade_schema()
    db.create_all()
    t = seed_topics()
    q = seed_questions()
    s = seed_simulations()
    v = seed_videos()
    db.session.commit()
    return (f"Seeded: {t} new topics, {q} new questions, {s} new scenarios, {v} videos registered "
            f"({Topic.query.count()} topics, {Question.query.count()} questions, "
            f"{SimulationScenario.query.count()} scenarios in total).")
