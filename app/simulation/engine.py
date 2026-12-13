"""Real-world threat simulation: realistic scam scenarios, graded on the safest response."""
import random
from datetime import datetime

from flask import current_app

from .. import certs, db
from ..journey import CORE
from ..models import Certificate, Renewal, SimulationAttempt, SimulationScenario, User
from ..quiz.scoring import score_pct

LETTERS = "abcd"


def open_attempt(user_id, track):
    return (SimulationAttempt.query.filter_by(user_id=user_id, track=track, submitted_at=None)
            .order_by(SimulationAttempt.started_at.desc()).first())


def submitted(user_id, track):
    return (SimulationAttempt.query.filter_by(user_id=user_id, track=track)
            .filter(SimulationAttempt.submitted_at.isnot(None))
            .order_by(SimulationAttempt.submitted_at).all())


def create(user_id, track, rng=None):
    rng = rng or random.Random()
    pool_track = "core" if track == CORE else "renewal"
    pool = SimulationScenario.query.filter_by(track=pool_track).all()
    n = min(current_app.config["SIM_QUESTIONS"], len(pool))
    picked = rng.sample(pool, n)
    a = SimulationAttempt(user_id=user_id, track=track, scenario_ids=[s.id for s in picked],
                          answers={}, started_at=datetime.utcnow())
    db.session.add(a)
    db.session.commit()
    return a


def scenarios_for(attempt):
    by_id = {s.id: s for s in SimulationScenario.query.filter(
        SimulationScenario.id.in_(attempt.scenario_ids))}
    return [by_id[i] for i in attempt.scenario_ids if i in by_id]


def shown_options(attempt, scenario):
    """Options in this attempt's own shuffled order: [(original letter, text), ...]."""
    from ..fairness import option_order
    return [(l, scenario.options[LETTERS.index(l)])
            for l in option_order(attempt.id, scenario.id, len(scenario.options))]


def passed(attempt):
    return attempt.score_pct is not None and attempt.score_pct > current_app.config["SIM_PASS_ABOVE"]


def grade(attempt, form):
    """Store answers and score. A pass issues the certificate (core) or completes the renewal.
    Returns the certificate issued, if any."""
    scen = scenarios_for(attempt)
    answers, correct = {}, 0
    for s in scen:
        chosen = form.get(f"s{s.id}")
        if not chosen or chosen not in LETTERS[:len(s.options)] or len(chosen) != 1:
            chosen = None
        answers[str(s.id)] = chosen
        correct += chosen == s.correct
    attempt.answers = answers
    attempt.score_pct = score_pct(correct, len(scen))
    attempt.submitted_at = datetime.utcnow()
    db.session.commit()
    if not passed(attempt):
        return None
    user = db.session.get(User, attempt.user_id)
    if attempt.track == CORE:
        if Certificate.query.filter_by(user_id=user.id, kind="initial").first():
            return None
        quiz = certs.quiz_component(user.id, CORE, ("basic", "advanced"))
        return certs.issue(user, quiz, attempt.score_pct)
    renewal = db.session.get(Renewal, int(attempt.track[1:]))
    if renewal is None or renewal.completed_at:
        return None
    quiz = certs.quiz_component(user.id, attempt.track, ("renewal",))
    cert = certs.issue(user, quiz, attempt.score_pct, kind="renewal", previous=renewal.certificate)
    renewal.completed_at = datetime.utcnow()
    renewal.new_certificate_id = cert.id
    db.session.commit()
    return cert


def review(attempt):
    out = []
    for s in scenarios_for(attempt):
        chosen = (attempt.answers or {}).get(str(s.id))
        out.append({"s": s, "chosen": chosen, "ok": chosen == s.correct,
                    "chosen_text": s.options[LETTERS.index(chosen)] if chosen else None,
                    "correct_text": s.options[LETTERS.index(s.correct)]})
    return out
