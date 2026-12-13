"""A learner's own data: download a copy, or delete the account and everything linked to it."""
from datetime import date, datetime

from . import db
from .models import (Certificate, CertificateNotification, EmailLog, EmailOTP, Lesson, LessonProgress,
                     QuizAnswer, QuizAttempt, Recommendation, Renewal, SimulationAttempt, Throttle,
                     Topic, TopicProgress, User, WatchProgress)


def _plain(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


def _rows(query, *fields):
    return [{f: _plain(getattr(r, f)) for f in fields} for r in query]


def export_user_data(user):
    """Everything stored about this learner, except secrets (password hash, code hashes)."""
    topics = {t.id: t.name for t in Topic.query}
    lessons = {l.id: l.title for l in Lesson.query}
    attempts = QuizAttempt.query.filter_by(user_id=user.id).order_by(QuizAttempt.id).all()
    quiz = []
    for a in attempts:
        quiz.append({
            "stage": a.stage, "topic": topics.get(a.topic_id),
            "started_at": _plain(a.started_at), "submitted_at": _plain(a.submitted_at),
            "time_taken_s": a.time_taken_s, "score_pct": a.score_pct,
            "answers": [{"question": ans.question.text, "your_answer": ans.chosen,
                         "correct": ans.is_correct}
                        for ans in QuizAnswer.query.filter_by(attempt_id=a.id)],
        })
    return {
        "exported_at": datetime.utcnow().isoformat() + "Z",
        "account": {"name": user.name, "email": user.email, "role": user.role,
                    "email_verified": user.email_verified, "created_at": _plain(user.created_at)},
        "lessons_completed": [{"lesson": lessons.get(lp.lesson_id),
                               "completed_at": _plain(lp.completed_at)}
                              for lp in LessonProgress.query.filter_by(user_id=user.id)],
        "quiz_attempts": quiz,
        "videos_watched": [{"video": w.video.title, "track": w.track, "watched_pct": round(w.pct * 100, 1),
                            "reached_85pct_at": _plain(w.reached_at)}
                           for w in WatchProgress.query.filter_by(user_id=user.id)],
        "topics": [{"topic": t.topic.name, "track": t.track, "attempts": t.attempts,
                    "best_score": t.best_score, "passed_at": _plain(t.passed_at)}
                   for t in TopicProgress.query.filter_by(user_id=user.id)],
        "ai_recommendations": [{"topic": r.topic.name, "label": r.label, "reason": r.reason,
                                "created_at": _plain(r.created_at)}
                               for r in Recommendation.query.filter_by(user_id=user.id)],
        "simulations": _rows(SimulationAttempt.query.filter_by(user_id=user.id),
                             "track", "score_pct", "started_at", "submitted_at"),
        "certificates": _rows(Certificate.query.filter_by(user_id=user.id), "code", "kind",
                              "issue_date", "expiry_date", "final_score", "renewed"),
        "renewals": _rows(Renewal.query.filter_by(user_id=user.id), "started_at", "completed_at"),
        # subjects only: bodies can hold sign-in links
        "emails_sent_to_you": _rows(EmailLog.query.filter_by(user_id=user.id).order_by(EmailLog.id),
                                    "subject", "status", "created_at"),
    }


def delete_user(user):
    """Remove the account and every row that belongs to it. Certificates stop verifying."""
    uid, email = user.id, user.email
    attempt_ids = [a.id for a in QuizAttempt.query.filter_by(user_id=uid)]
    cert_ids = [c.id for c in Certificate.query.filter_by(user_id=uid)]

    Recommendation.query.filter_by(user_id=uid).delete(synchronize_session=False)
    if attempt_ids:
        QuizAnswer.query.filter(QuizAnswer.attempt_id.in_(attempt_ids)).delete(synchronize_session=False)
    QuizAttempt.query.filter_by(user_id=uid).delete(synchronize_session=False)
    for model in (LessonProgress, WatchProgress, TopicProgress, SimulationAttempt, Renewal, EmailOTP):
        model.query.filter_by(user_id=uid).delete(synchronize_session=False)
    if cert_ids:
        CertificateNotification.query.filter(CertificateNotification.certificate_id.in_(cert_ids)) \
            .delete(synchronize_session=False)
        Certificate.query.filter(Certificate.id.in_(cert_ids)).update({"previous_id": None},
                                                                     synchronize_session=False)
        Certificate.query.filter(Certificate.id.in_(cert_ids)).delete(synchronize_session=False)
    EmailLog.query.filter((EmailLog.user_id == uid) | (EmailLog.to == email)) \
        .delete(synchronize_session=False)
    Throttle.query.filter(Throttle.key.in_([f"login:email:{email}", f"signup:email:{email}",
                                            f"reset:email:{email}", f"code:user:{uid}"])) \
        .delete(synchronize_session=False)
    db.session.delete(db.session.get(User, uid))
    db.session.commit()
