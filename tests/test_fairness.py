"""The answer can't be guessed from option length or position."""
import json
import os
from collections import Counter

import pytest

from app import db
from app.fairness import MAX_RATIO, length_ratio, length_warning
from app.models import SimulationAttempt, SimulationScenario, Topic, User

from .conftest import register

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
BANKS = ["questions.json", "questions_advanced.json", "questions_renewal.json", "simulations.json"]


def _items(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as f:
        return json.load(f)


@pytest.mark.parametrize("bank", BANKS)
def test_right_option_is_not_much_longer(bank):
    for item in _items(bank):
        assert len(set(item["options"])) == 4
        assert length_ratio(item["options"], item["answer"]) <= MAX_RATIO, item["options"]


@pytest.mark.parametrize("bank", BANKS)
def test_no_length_rule_beats_guessing_by_much(bank):
    """'Pick the longest' (or 2nd longest, ... or shortest) must not work well."""
    items = _items(bank)
    rank = Counter()
    for item in items:
        lengths = [len(o) for o in item["options"]]
        order = sorted(range(4), key=lambda j: (-lengths[j], j))
        rank[order.index("abcd".index(item["answer"]))] += 1
    for position in range(4):
        assert rank[position] / len(items) <= 0.40, (bank, dict(rank))


def test_simulation_options_are_shuffled_per_attempt(app, user_client):
    from app.simulation.engine import create, shown_options
    uid = User.query.one().id
    s = SimulationScenario.query.filter_by(track="core").first()
    slots = Counter()
    for _ in range(30):
        a = SimulationAttempt(user_id=uid, track="core", scenario_ids=[s.id], answers={})
        db.session.add(a)
        db.session.flush()
        shown = shown_options(a, s)
        assert sorted(letter for letter, _ in shown) == ["a", "b", "c", "d"]
        assert shown == shown_options(a, s)                      # stable for one attempt
        slots[[letter for letter, _ in shown].index(s.correct)] += 1
    assert len(slots) >= 3                                      # the right answer moves around


def test_simulation_page_values_still_grade_correctly(app, user_client):
    from app.simulation.engine import create
    a = create(User.query.one().id, "core")
    page = user_client.get(f"/simulation/attempt/{a.id}").get_data(as_text=True)
    form = {f"s{sid}": db.session.get(SimulationScenario, sid).correct for sid in a.scenario_ids}
    for sid, letter in form.items():
        assert f'name="{sid}" value="{letter}"' in page
    from app.simulation import engine
    engine.grade(a, form)
    assert a.score_pct == 100


def test_admin_gets_a_tip_for_a_give_away_option(app, client):
    register(client)
    User.query.first().role = "admin"
    db.session.commit()
    r = client.post("/admin/questions/new", data={
        "topic_id": Topic.query.first().id, "text": "What should you do with a strange link?",
        "option_a": "Click it", "option_b": "Check where it really goes by hovering before you open it",
        "option_c": "Share it", "option_d": "Open it", "correct": "b", "explanation": "Hover first."},
        follow_redirects=True)
    assert b"guess it by length" in r.data
    assert length_warning(["Hover to check the address", "Click it to see where it goes",
                           "Forward it to a friend first", "Open it in private mode"], "a") is None
