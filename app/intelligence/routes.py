from flask import Blueprint, render_template
from flask_login import current_user, login_required

from ..journey import CORE, topic_state
from ..progress import submitted_attempts
from ..quiz.analysis import analyse_attempt
from .classifier import model_info
from .recommender import latest

bp = Blueprint("recommend", __name__)


@bp.route("/")
@login_required
def index():
    recs = latest(current_user.id)
    attempts = submitted_attempts(current_user.id)
    analysis = analyse_attempt(attempts[-1]) if attempts else None
    rows = []
    for r in recs:
        row = next((x for x in analysis["topics"] if x["topic"].id == r.topic_id), None) if analysis else None
        rows.append({"rec": r, "score": row["pct"] if row else None,
                     "state": topic_state(current_user.id, r.topic, CORE)})
    return render_template("recommend/index.html", rows=rows, analysis=analysis,
                           info=model_info(), attempts=attempts)
