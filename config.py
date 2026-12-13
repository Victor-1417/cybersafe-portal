import os
import re
import tempfile
from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))
# Everything written while the site runs (SQLite database, email log, uploaded videos).
# On a host, point DATA_DIR at a persistent disk so it survives deploys.
DATA_DIR = os.path.abspath(os.environ.get("DATA_DIR") or BASE_DIR)


def _database_url():
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url:
        return "sqlite:///" + os.path.join(DATA_DIR, "cybersafe.db")
    # Accept what database dashboards copy, e.g.  psql 'postgresql://user:pw@host/db?sslmode=require'
    found = re.search(r"(postgres(?:ql)?(?:\+\w+)?|mysql(?:\+\w+)?|sqlite)://[^\s'\"]+", url)
    if found:
        url = found.group(0)
    # postgres:// (Render/Heroku) or postgresql+psycopg:// (Neon's SQLAlchemy snippet) ->
    # the installed driver, psycopg2
    url = re.sub(r"^postgres(?:ql)?(?:\+\w+)?://", "postgresql+psycopg2://", url)
    return url


def _mail_password():
    """Google shows App Passwords as 'abcd efgh ijkl mnop'; Gmail wants the 16 letters only."""
    pw = os.environ.get("MAIL_PASSWORD", "").strip().strip("'\"")
    squeezed = pw.replace(" ", "")
    return squeezed if len(squeezed) == 16 and squeezed.isalpha() else pw


def _bool(name, default):
    return os.environ.get(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")
    # SQLite by default; for MySQL set DATABASE_URL=mysql+pymysql://user:pass@host/dbname
    SQLALCHEMY_DATABASE_URI = _database_url()
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}   # reconnect after idle DB drops
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UPLOAD_DIR = os.path.join(DATA_DIR, "uploads")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_HTTPONLY = True
    # Cookies only travel over HTTPS on the live site (BASE_URL starts with https://)
    SESSION_COOKIE_SECURE = REMEMBER_COOKIE_SECURE = _bool(
        "COOKIE_SECURE", os.environ.get("BASE_URL", "").startswith("https://"))
    # Behind a hosting proxy (Render): read the visitor's address and https from its headers
    # (Render sets RENDER=true on its servers, so this switches on there by itself)
    TRUST_PROXY = int(os.environ.get("TRUST_PROXY") or (1 if os.environ.get("RENDER") else 0))
    MAX_CONTENT_LENGTH = 200 * 1024 * 1024   # admin video uploads

    # Part 1: basic quiz and analysis
    QUESTIONS_PER_TOPIC = 5
    WEAK_BELOW = 60
    STRONG_FROM = 80
    MAX_LOGIN_FAILS = 5           # wrong passwords for one account within 15 minutes ...
    LOGIN_LOCK_SECONDS = 60       # ... lock it for this long; each further lock doubles (max 1 hour)
    IP_LOGIN_FAILS = 50           # wrong passwords from one network within 15 minutes -> 15 min pause
    SIGNUPS_PER_IP_HOUR = 60      # generous: a whole class can sign up from one college network
    RESETS_PER_EMAIL_HOUR = 3     # "forgot password" emails to one address
    RESETS_PER_IP_HOUR = 20
    CODES_PER_USER_HOUR = 5       # sign-up codes (first code + "send a new code")
    AUTH_EMAILS_PER_DAY = 250     # site-wide cap on sign-up/reset emails (Brevo free: 300/day),
                                  # so a bot can't use up the quota meant for certificate reminders
    CONTACT_EMAIL = os.environ.get("CONTACT_EMAIL", "")

    # Part 2: videos and topic quizzes
    WATCH_THRESHOLD = 0.85        # share of the video that must be watched to unlock the quiz
    TOPIC_QUIZ_QUESTIONS = 5
    TOPIC_PASS_ABOVE = 60         # a topic quiz passes when the score is strictly above this
    MAX_PLAYBACK_RATE = 2.0

    # Part 3: simulation, evaluation and certificate
    SIM_QUESTIONS = 5
    SIM_PASS_ABOVE = 60
    VALIDITY_MONTHS = 6
    REMINDER_DAYS = (30, 7, 0)    # days before expiry when reminder emails are sent
    CERT_DIR = os.path.join(DATA_DIR, "instance", "certificates")
    MODEL_PATH = os.path.join(BASE_DIR, "ml", "model.pkl")
    MODEL_INFO_PATH = os.path.join(BASE_DIR, "ml", "model_info.json")

    # Email: leave MAIL_SERVER empty to write emails to logs/emails.log instead of sending them
    MAIL_SERVER = os.environ.get("MAIL_SERVER", "")
    MAIL_PORT = int(os.environ.get("MAIL_PORT", 587))
    MAIL_USE_TLS = _bool("MAIL_USE_TLS", True)
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "")
    MAIL_PASSWORD = _mail_password()
    MAIL_SENDER = os.environ.get("MAIL_SENDER", "CyberSafe Portal <no-reply@cybersafe.local>")
    EMAIL_LOG = os.path.join(DATA_DIR, "logs", "emails.log")
    BASE_URL = os.environ.get("BASE_URL", "http://localhost:5001")

    SCHEDULER_ENABLED = _bool("SCHEDULER_ENABLED", True)
    REMINDER_HOUR = int(os.environ.get("REMINDER_HOUR", 8))   # hour of day in TIMEZONE
    TIMEZONE = os.environ.get("TIMEZONE", "Asia/Kolkata")
    DEMO_TOOLS = _bool("DEMO_TOOLS", True)   # admin "move dates back" button for demonstrating renewal
    # On every start: add new tables/columns and load new or changed lessons, questions,
    # scenarios and videos. User accounts and progress are never touched.
    AUTO_UPDATE_CONTENT = _bool("AUTO_UPDATE_CONTENT", True)
    ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "")   # these signed-up accounts become admins


class TestConfig(Config):
    TESTING = True
    WTF_CSRF_ENABLED = False
    # TEST_DATABASE_URL=postgresql://... runs the suite against PostgreSQL (like the live site)
    SQLALCHEMY_DATABASE_URI = os.environ.get("TEST_DATABASE_URL") or "sqlite:///:memory:"
    SCHEDULER_ENABLED = False
    AUTO_UPDATE_CONTENT = False
    MAIL_SERVER = ""
    EMAIL_LOG = os.path.join(tempfile.gettempdir(), "cybersafe-test-emails.log")
    UPLOAD_DIR = os.path.join(tempfile.gettempdir(), "cybersafe-test-uploads")
