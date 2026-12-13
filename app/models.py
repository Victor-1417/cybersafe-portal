from datetime import datetime

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from . import db


class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="user")
    email_verified = db.Column(db.Boolean, nullable=False, default=False)

    @property
    def is_admin(self):
        return self.role == "admin"
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        # PBKDF2-SHA256 with 600,000 iterations (works on every Python build, unlike scrypt)
        self.password_hash = generate_password_hash(password, method="pbkdf2:sha256:600000")

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Topic(db.Model):
    __tablename__ = "topics"
    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(60), unique=True, nullable=False)
    name = db.Column(db.String(120), nullable=False)
    level = db.Column(db.String(20), nullable=False, default="basic")
    order = db.Column(db.Integer, nullable=False, default=0)
    summary = db.Column(db.Text, default="")
    lessons = db.relationship("Lesson", backref="topic", order_by="Lesson.order")
    questions = db.relationship("Question", backref="topic")


class Lesson(db.Model):
    __tablename__ = "lessons"
    id = db.Column(db.Integer, primary_key=True)
    topic_id = db.Column(db.Integer, db.ForeignKey("topics.id"), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    body_html = db.Column(db.Text, nullable=False)
    tips = db.Column(db.JSON, default=list)
    example = db.Column(db.JSON, default=dict)
    order = db.Column(db.Integer, nullable=False, default=0)


class LessonProgress(db.Model):
    __tablename__ = "lesson_progress"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    lesson_id = db.Column(db.Integer, db.ForeignKey("lessons.id"), nullable=False)
    completed_at = db.Column(db.DateTime, default=datetime.utcnow)
    __table_args__ = (db.UniqueConstraint("user_id", "lesson_id"),)


class Question(db.Model):
    __tablename__ = "questions"
    id = db.Column(db.Integer, primary_key=True)
    topic_id = db.Column(db.Integer, db.ForeignKey("topics.id"), nullable=False)
    level = db.Column(db.String(20), nullable=False, default="basic")
    text = db.Column(db.Text, nullable=False)
    option_a = db.Column(db.String(300), nullable=False)
    option_b = db.Column(db.String(300), nullable=False)
    option_c = db.Column(db.String(300), nullable=False)
    option_d = db.Column(db.String(300), nullable=False)
    correct = db.Column(db.String(1), nullable=False)  # 'a'..'d'
    explanation = db.Column(db.Text, default="")


class QuizAttempt(db.Model):
    __tablename__ = "quiz_attempts"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    stage = db.Column(db.String(20), nullable=False, default="basic")
    started_at = db.Column(db.DateTime, default=datetime.utcnow)
    submitted_at = db.Column(db.DateTime)
    time_taken_s = db.Column(db.Integer)
    score_pct = db.Column(db.Float)
    question_ids = db.Column(db.JSON, nullable=False)  # [{"id": q, "order": "cabd"}, ...]
    # Part 2+: per-topic quizzes ("topic" / "renewal" stage) record the topic and learning track
    topic_id = db.Column(db.Integer, db.ForeignKey("topics.id"))
    track = db.Column(db.String(20), default="core")
    answers = db.relationship("QuizAnswer", backref="attempt", cascade="all, delete-orphan")


class QuizAnswer(db.Model):
    __tablename__ = "quiz_answers"
    id = db.Column(db.Integer, primary_key=True)
    attempt_id = db.Column(db.Integer, db.ForeignKey("quiz_attempts.id"), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey("questions.id"), nullable=False)
    chosen = db.Column(db.String(1))
    is_correct = db.Column(db.Boolean, nullable=False, default=False)
    question = db.relationship("Question")


# ---------------------------------------------------------------- Part 2+: videos and watch tracking
class Video(db.Model):
    __tablename__ = "videos"
    id = db.Column(db.Integer, primary_key=True)
    topic_id = db.Column(db.Integer, db.ForeignKey("topics.id"), nullable=False, unique=True)
    title = db.Column(db.String(200), nullable=False)
    file = db.Column(db.String(255), nullable=False)        # path under static/, e.g. videos/phishing.mp4
    captions = db.Column(db.String(255))
    poster = db.Column(db.String(255))
    duration_s = db.Column(db.Float, nullable=False, default=0)
    topic = db.relationship("Topic", backref=db.backref("video", uselist=False))


class WatchProgress(db.Model):
    """Played intervals of one video for one learner in one track (core or a renewal)."""
    __tablename__ = "watch_progress"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    video_id = db.Column(db.Integer, db.ForeignKey("videos.id"), nullable=False)
    track = db.Column(db.String(20), nullable=False, default="core")
    cycle_no = db.Column(db.Integer, nullable=False, default=1)
    intervals = db.Column(db.JSON, nullable=False, default=list)
    watched_s = db.Column(db.Float, nullable=False, default=0)
    pct = db.Column(db.Float, nullable=False, default=0)
    last_update = db.Column(db.DateTime, default=datetime.utcnow)
    reached_at = db.Column(db.DateTime)                       # when 85% was first reached this cycle
    total_watched_s = db.Column(db.Float, nullable=False, default=0)  # all cycles, for analytics
    __table_args__ = (db.UniqueConstraint("user_id", "video_id", "track"),)
    video = db.relationship("Video")


class TopicProgress(db.Model):
    """Pass state of a topic (video >= 85% then quiz > 60%) in a track."""
    __tablename__ = "topic_progress"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    topic_id = db.Column(db.Integer, db.ForeignKey("topics.id"), nullable=False)
    track = db.Column(db.String(20), nullable=False, default="core")
    attempts = db.Column(db.Integer, nullable=False, default=0)
    best_score = db.Column(db.Float)
    passed_at = db.Column(db.DateTime)
    passed_score = db.Column(db.Float)
    __table_args__ = (db.UniqueConstraint("user_id", "topic_id", "track"),)
    topic = db.relationship("Topic")


class Recommendation(db.Model):
    __tablename__ = "recommendations"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    topic_id = db.Column(db.Integer, db.ForeignKey("topics.id"), nullable=False)
    attempt_id = db.Column(db.Integer, db.ForeignKey("quiz_attempts.id"))
    label = db.Column(db.String(20), nullable=False)          # Weak / Developing / Strong
    source = db.Column(db.String(20), nullable=False)         # decision_tree / rules
    reason = db.Column(db.String(300))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    topic = db.relationship("Topic")


# ---------------------------------------------------------------- simulation
class SimulationScenario(db.Model):
    __tablename__ = "simulation_scenarios"
    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(60), unique=True, nullable=False)
    track = db.Column(db.String(20), nullable=False, default="core")   # core / renewal
    channel = db.Column(db.String(20), nullable=False)                 # sms, email, call, qr, web, chat
    sender = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    question = db.Column(db.String(300), nullable=False, default="What would you do?")
    options = db.Column(db.JSON, nullable=False)                       # 4 strings, a..d
    correct = db.Column(db.String(1), nullable=False)
    explanation = db.Column(db.Text, nullable=False)
    flags = db.Column(db.JSON, default=list)
    topic_slug = db.Column(db.String(60))


class SimulationAttempt(db.Model):
    __tablename__ = "simulation_attempts"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    track = db.Column(db.String(20), nullable=False, default="core")
    scenario_ids = db.Column(db.JSON, nullable=False)
    answers = db.Column(db.JSON, default=dict)
    score_pct = db.Column(db.Float)
    started_at = db.Column(db.DateTime, default=datetime.utcnow)
    submitted_at = db.Column(db.DateTime)


# ---------------------------------------------------------------- certificates and renewal
class Certificate(db.Model):
    __tablename__ = "certificates"
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(30), unique=True, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    issue_date = db.Column(db.Date, nullable=False)
    expiry_date = db.Column(db.Date, nullable=False)
    final_score = db.Column(db.Float, nullable=False)
    quiz_score = db.Column(db.Float)
    simulation_score = db.Column(db.Float)
    kind = db.Column(db.String(20), nullable=False, default="initial")   # initial / renewal
    previous_id = db.Column(db.Integer, db.ForeignKey("certificates.id"))
    renewed = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user = db.relationship("User", backref="certificates")
    previous = db.relationship("Certificate", remote_side=[id])
    notifications = db.relationship("CertificateNotification", backref="certificate",
                                    cascade="all, delete-orphan")


class CertificateNotification(db.Model):
    __tablename__ = "certificate_notifications"
    id = db.Column(db.Integer, primary_key=True)
    certificate_id = db.Column(db.Integer, db.ForeignKey("certificates.id"), nullable=False)
    kind = db.Column(db.String(20), nullable=False)      # 30_day / 7_day / expiry / issued / renewed
    scheduled_date = db.Column(db.Date, nullable=False)
    sent_at = db.Column(db.DateTime)
    status = db.Column(db.String(20), nullable=False, default="Pending")  # Pending / Sent / Failed / Skipped
    __table_args__ = (db.UniqueConstraint("certificate_id", "kind"),)


class Renewal(db.Model):
    __tablename__ = "renewals"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    certificate_id = db.Column(db.Integer, db.ForeignKey("certificates.id"), nullable=False)
    started_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime)
    new_certificate_id = db.Column(db.Integer, db.ForeignKey("certificates.id"))
    certificate = db.relationship("Certificate", foreign_keys=[certificate_id])

    @property
    def track(self):
        return f"r{self.id}"


class EmailLog(db.Model):
    __tablename__ = "email_log"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    to = db.Column(db.String(255), nullable=False)
    subject = db.Column(db.String(300), nullable=False)
    body = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="Logged")   # Logged / Sent / Failed
    error = db.Column(db.String(300))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class EmailOTP(db.Model):
    """One-time code emailed at sign-up. Only a keyed hash of the code is stored."""
    __tablename__ = "email_otps"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    code_hash = db.Column(db.String(64), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    tries = db.Column(db.Integer, nullable=False, default=0)
    used_at = db.Column(db.DateTime)


# ---------------------------------------------------------------- security
class Throttle(db.Model):
    """Counters for rate limits and login locks, kept in the database so they hold across
    restarts and server processes. key examples: login:email:x@y.com, signup:ip:1.2.3.4"""
    __tablename__ = "throttles"
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(300), unique=True, nullable=False, index=True)
    count = db.Column(db.Integer, nullable=False, default=0)
    window_start = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    locked_until = db.Column(db.DateTime)
    strikes = db.Column(db.Integer, nullable=False, default=0)   # locks so far; each doubles the wait
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
