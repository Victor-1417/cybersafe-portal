"""Part 2+: recommendations, topic videos (85% rule), simulation, certificate, renewal."""
from datetime import date, datetime, timedelta

import pytest

from app import db
from app.certs import expiry_for, shift_dates, status
from app.models import (Certificate, CertificateNotification, EmailLog, QuizAttempt,
                        Recommendation, Renewal, SimulationAttempt, SimulationScenario, Topic,
                        TopicProgress, User, WatchProgress)
from app.reminders import run as run_reminders
from tests.conftest import answer_form, complete_all_lessons, login, register

BASIC = ["phishing", "passwords", "privacy", "safe-browsing"]
ADVANCED = ["qr-scams", "ransomware", "social-engineering", "identity-theft"]
RENEWAL = ["deepfake-scams", "new-phishing", "payment-scams"]


def uid():
    return User.query.filter_by(email="asha@example.com").first().id


def take_basic_quiz(client, n_correct=20):
    complete_all_lessons(client)
    client.post("/quiz/begin")
    a = QuizAttempt.query.filter_by(stage="basic", submitted_at=None).first()
    client.post(f"/quiz/attempt/{a.id}", data=answer_form(a, n_correct))
    return a


def watch(client, slug, fraction):
    t = Topic.query.filter_by(slug=slug).first()
    client.get(f"/topics/{slug}")
    wp = WatchProgress.query.filter_by(video_id=t.video.id, user_id=uid()).first()
    wp.last_update = datetime.utcnow() - timedelta(seconds=1000)
    db.session.commit()
    return client.post(f"/topics/api/watch/{t.video.id}",
                       json={"intervals": [[0, t.video.duration_s * fraction]]}).get_json()


def topic_quiz(client, slug, n_correct):
    client.post(f"/topics/{slug}/quiz")
    t = Topic.query.filter_by(slug=slug).first()
    a = (QuizAttempt.query.filter_by(topic_id=t.id, submitted_at=None)
         .order_by(QuizAttempt.id.desc()).first())
    assert a is not None, f"quiz for {slug} did not open"
    client.post(f"/topics/quiz/{a.id}", data=answer_form(a, n_correct))
    db.session.refresh(a)
    return a


def pass_topic(client, slug):
    watch(client, slug, 0.9)
    return topic_quiz(client, slug, 5)


def sim_attempt(client, n_correct, track="core"):
    client.post("/simulation/begin", data={"track": track})
    a = (SimulationAttempt.query.filter_by(track=track, submitted_at=None)
         .order_by(SimulationAttempt.id.desc()).first())
    assert a is not None
    form = {}
    for i, sid in enumerate(a.scenario_ids):
        s = db.session.get(SimulationScenario, sid)
        form[f"s{sid}"] = s.correct if i < n_correct else next(l for l in "abcd" if l != s.correct)
    client.post(f"/simulation/attempt/{a.id}", data=form)
    db.session.refresh(a)
    return a


def certify(client):
    take_basic_quiz(client, 12)
    for slug in BASIC + ADVANCED:
        pass_topic(client, slug)
    sim_attempt(client, 5)
    return Certificate.query.filter_by(user_id=uid()).first()


# ------------------------------------------------------------------ gating and recommendations
def test_videos_locked_until_basic_quiz(user_client):
    r = user_client.get("/topics/phishing")
    assert r.status_code == 302 and "/quiz" in r.headers["Location"]
    t = Topic.query.filter_by(slug="phishing").first()
    assert user_client.post(f"/topics/api/watch/{t.video.id}", json={"intervals": [[0, 5]]}).status_code == 403


def test_recommendations_after_basic_quiz(user_client):
    take_basic_quiz(user_client, 10)
    recs = Recommendation.query.filter_by(user_id=uid()).all()
    assert len(recs) == 4
    assert {r.label for r in recs} <= {"Weak", "Developing", "Strong"}
    page = user_client.get("/recommendations/").get_data(as_text=True)
    assert "AI Recommended" in page and "Start with" in page


def test_rule_fallback_when_model_missing(app, user_client):
    app.config["MODEL_PATH"] = "ml/does-not-exist.pkl"
    take_basic_quiz(user_client, 20)
    assert {r.source for r in Recommendation.query.all()} == {"rules"}
    assert {r.label for r in Recommendation.query.all()} == {"Strong"}


def test_decision_tree_used_when_model_present(user_client):
    take_basic_quiz(user_client, 20)
    assert {r.source for r in Recommendation.query.all()} == {"decision_tree"}


# ------------------------------------------------------------------ 85% watch rule
def test_quiz_locked_below_85_percent(user_client):
    take_basic_quiz(user_client)
    d = watch(user_client, "phishing", 0.84)
    assert d["unlocked"] is False
    user_client.post("/topics/phishing/quiz")
    assert QuizAttempt.query.filter_by(stage="topic").count() == 0
    d = watch(user_client, "phishing", 0.86)
    assert d["unlocked"] is True and d["pct"] >= 0.85


def test_score_of_60_fails_and_resets_watch(user_client):
    take_basic_quiz(user_client)
    watch(user_client, "phishing", 0.9)
    a = topic_quiz(user_client, "phishing", 3)  # 3/5 = 60%, must be ABOVE 60 to pass
    assert a.score_pct == 60.0
    t = Topic.query.filter_by(slug="phishing").first()
    tp = TopicProgress.query.filter_by(topic_id=t.id).first()
    assert tp.passed_at is None and tp.attempts == 1
    wp = WatchProgress.query.filter_by(video_id=t.video.id).first()
    assert wp.pct == 0 and wp.cycle_no == 2
    # must rewatch before another quiz
    user_client.post("/topics/phishing/quiz")
    assert QuizAttempt.query.filter_by(stage="topic", submitted_at=None).count() == 0
    page = user_client.get(f"/topics/quiz/{a.id}/result").get_data(as_text=True)
    assert "Rewatch the Video" in page


def test_score_of_80_passes(user_client):
    take_basic_quiz(user_client)
    watch(user_client, "phishing", 0.9)
    a = topic_quiz(user_client, "phishing", 4)
    assert a.score_pct == 80.0
    tp = TopicProgress.query.first()
    assert tp.passed_at is not None and tp.passed_score == 80.0


def test_advanced_locked_until_basic_passed(user_client):
    take_basic_quiz(user_client)
    assert user_client.get("/topics/qr-scams").status_code == 302
    for slug in BASIC:
        pass_topic(user_client, slug)
    assert user_client.get("/topics/qr-scams").status_code == 200


def test_topic_attempt_cannot_be_opened_as_basic_quiz(user_client):
    take_basic_quiz(user_client)
    a = pass_topic(user_client, "phishing")
    assert user_client.get(f"/quiz/attempt/{a.id}").status_code == 404


def test_other_users_topic_attempt_is_hidden(app, client):
    register(client)
    take_basic_quiz(client)
    a = pass_topic(client, "phishing")
    client.post("/auth/logout")
    register(client, email="ravi@example.com")
    assert client.get(f"/topics/quiz/{a.id}/result").status_code == 404


# ------------------------------------------------------------------ simulation and certificate
def test_simulation_locked_until_all_topics_passed(user_client):
    take_basic_quiz(user_client)
    for slug in BASIC:
        pass_topic(user_client, slug)
    user_client.post("/simulation/begin", data={"track": "core"})
    assert SimulationAttempt.query.count() == 0


def test_simulation_fail_then_pass_issues_certificate(user_client):
    take_basic_quiz(user_client)
    for slug in BASIC + ADVANCED:
        pass_topic(user_client, slug)
    a = sim_attempt(user_client, 3)
    assert a.score_pct == 60.0 and Certificate.query.count() == 0
    a = sim_attempt(user_client, 4)
    cert = Certificate.query.one()
    assert cert.code.startswith(f"CSC-{date.today().year}-")
    assert cert.expiry_date == expiry_for(cert.issue_date)
    assert cert.simulation_score == 80.0 and cert.quiz_score == 100.0 and cert.final_score == 90.0
    assert {n.kind for n in cert.notifications} == {"30_day", "7_day", "expiry"}
    assert EmailLog.query.filter(EmailLog.subject.contains("earned")).count() == 1


def test_six_month_validity_month_end(app):
    assert expiry_for(date(2026, 8, 31)) == date(2027, 2, 28)
    assert expiry_for(date(2027, 8, 31)) == date(2028, 2, 29)
    assert expiry_for(date(2026, 1, 15)) == date(2026, 7, 15)


def test_status_boundaries(app):
    c = Certificate(issue_date=date(2026, 1, 1), expiry_date=date(2026, 7, 1), renewed=False)
    assert status(c, date(2026, 5, 31)) == "Active"
    assert status(c, date(2026, 6, 1)) == "Renewal Due"
    assert status(c, date(2026, 7, 1)) == "Renewal Due"
    assert status(c, date(2026, 7, 2)) == "Expired"
    c.renewed = True
    assert status(c, date(2026, 7, 2)) == "Renewed"


def test_certificate_pdf_and_verify(user_client):
    cert = certify(user_client)
    r = user_client.get(f"/certificates/{cert.code}.pdf")
    assert r.status_code == 200 and r.mimetype == "application/pdf" and r.data[:4] == b"%PDF"
    assert user_client.get(f"/verify/{cert.code}").status_code == 200
    assert user_client.get("/verify/CSC-1999-9999").status_code == 404


def test_other_user_cannot_download_pdf(client):
    register(client)
    cert = certify(client)
    client.post("/auth/logout")
    register(client, email="ravi@example.com")
    assert client.get(f"/certificates/{cert.code}.pdf").status_code == 404


# ------------------------------------------------------------------ reminders
def test_reminders_sent_once_each(user_client):
    cert = certify(user_client)
    exp = cert.expiry_date
    assert run_reminders(exp - timedelta(days=31))["sent"] == 0
    assert run_reminders(exp - timedelta(days=30))["sent"] == 1
    assert run_reminders(exp - timedelta(days=30))["sent"] == 0   # not twice
    assert run_reminders(exp - timedelta(days=7))["sent"] == 1
    assert run_reminders(exp)["sent"] == 1
    kinds = {n.kind: n.status for n in cert.notifications}
    assert kinds == {"30_day": "Sent", "7_day": "Sent", "expiry": "Sent"}


def test_overdue_reminders_send_only_latest(user_client):
    cert = certify(user_client)
    r = run_reminders(cert.expiry_date + timedelta(days=2))
    assert r == {"date": (cert.expiry_date + timedelta(days=2)).isoformat(), "sent": 1, "skipped": 2, "failed": 0}
    assert CertificateNotification.query.filter_by(kind="expiry").one().status == "Sent"


# ------------------------------------------------------------------ renewal
def test_renewal_flow(user_client):
    cert = certify(user_client)
    user_client.post("/renewal/start")
    assert Renewal.query.count() == 0                      # still Active: not allowed
    assert user_client.get("/topics/deepfake-scams").status_code == 302
    shift_dates(cert, (cert.expiry_date - date.today()).days - 5)   # 5 days left
    assert status(cert) == "Renewal Due"
    user_client.post("/renewal/start")
    r = Renewal.query.one()
    for slug in RENEWAL:
        a = pass_topic(user_client, slug)
        assert a.track == r.track and a.stage == "renewal"
    sim_attempt(user_client, 5, track=r.track)
    db.session.refresh(r)
    new = db.session.get(Certificate, r.new_certificate_id)
    db.session.refresh(cert)
    assert new.kind == "renewal" and new.previous_id == cert.id and cert.renewed
    assert status(cert) == "Renewed" and status(new) == "Active"
    assert {n.status for n in cert.notifications} <= {"Skipped", "Sent"}
    # core progress is untouched by the renewal track
    assert TopicProgress.query.filter_by(track="core").count() == 8


# ------------------------------------------------------------------ admin
ADMIN_PAGES = ["/admin/", "/admin/learners", "/admin/questions", "/admin/questions/new",
               "/admin/scenarios", "/admin/scenarios/new", "/admin/content",
               "/admin/certificates", "/admin/emails", "/admin/model"]


def test_admin_pages_forbidden_for_learners(user_client):
    for p in ADMIN_PAGES:
        assert user_client.get(p).status_code == 403, p


def test_admin_pages_load(app, client):
    register(client)
    certify(client)
    u = User.query.filter_by(email="asha@example.com").first()
    u.role = "admin"
    db.session.commit()
    for p in ADMIN_PAGES + [f"/admin/learners/{u.id}"]:
        assert client.get(p).status_code == 200, p


def test_admin_demo_shift_and_check(app, client):
    register(client)
    cert = certify(client)
    User.query.first().role = "admin"
    db.session.commit()
    client.post(f"/admin/certificates/{cert.id}/shift", data={"target": 25})
    db.session.refresh(cert)
    assert (cert.expiry_date - date.today()).days == 25 and status(cert) == "Renewal Due"
    client.post("/admin/run-renewal-check")
    assert CertificateNotification.query.filter_by(kind="30_day").one().status == "Sent"


def test_admin_question_validation(app, client):
    register(client)
    User.query.first().role = "admin"
    db.session.commit()
    n = Topic.query.first().questions.__len__()
    r = client.post("/admin/questions/new", data={"topic_id": Topic.query.first().id, "text": "short"})
    assert b"at least 10 characters" in r.data
    client.post("/admin/questions/new", data={
        "topic_id": Topic.query.first().id, "text": "Which of these is a strong password habit?",
        "option_a": "One", "option_b": "Two", "option_c": "Three", "option_d": "Four",
        "correct": "b", "explanation": "Because."})
    assert len(Topic.query.first().questions) == n + 1


def test_dashboard_shows_journey(user_client):
    page = user_client.get("/dashboard").get_data(as_text=True)
    for label in ("Basic Learning", "AI Recommended", "Topic Videos", "Scam Simulation", "Certificate"):
        assert label in page
