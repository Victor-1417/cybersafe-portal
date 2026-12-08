"""Turn the classifier's topic labels into an ordered list of video recommendations."""
from .. import db
from ..models import QuizAttempt, Recommendation
from ..progress import submitted_attempts
from ..quiz.analysis import analyse_attempt
from .classifier import predict

PRIORITY = {"Weak": 0, "Developing": 1, "Strong": 2}
REASONS = {
    "Weak": "Scored {score:.0f}% in this topic. Watch this video first and focus on the examples.",
    "Developing": "Scored {score:.0f}%. You know the basics; the video will fill the gaps.",
    "Strong": "Scored {score:.0f}%. Well understood, so this video is a quick refresher.",
}


def features_for(attempt, topic_row):
    attempts = submitted_attempts(attempt.user_id)
    attempt_no = next((i for i, a in enumerate(attempts, 1) if a.id == attempt.id), len(attempts))
    n = max(1, len(attempt.question_ids))
    secs = round((attempt.time_taken_s or 0) / n, 1)
    return topic_row["pct"], attempt_no, secs


def generate(attempt):
    """Classify each topic of a basic quiz attempt and store recommendations (idempotent)."""
    Recommendation.query.filter_by(attempt_id=attempt.id).delete()
    analysis = analyse_attempt(attempt)
    out = []
    for row in analysis["topics"]:
        score, attempt_no, secs = features_for(attempt, row)
        label, source = predict(score, attempt_no, secs)
        reason = REASONS[label].format(score=score)
        if secs < 8 and score < 80:
            reason += " You answered very quickly, so some answers may have been guesses."
        rec = Recommendation(user_id=attempt.user_id, topic_id=row["topic"].id, attempt_id=attempt.id,
                             label=label, source=source, reason=reason)
        db.session.add(rec)
        out.append(rec)
    db.session.commit()
    return out


def latest(user_id):
    """Recommendations from the learner's most recent basic quiz, weakest first."""
    attempts = submitted_attempts(user_id)
    if not attempts:
        return []
    last = attempts[-1]
    recs = Recommendation.query.filter_by(attempt_id=last.id).all()
    if not recs:
        recs = generate(last)
    return sorted(recs, key=lambda r: (PRIORITY.get(r.label, 3), r.topic.order))
