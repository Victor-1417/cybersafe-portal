"""Result analysis: topic-wise scores and Weak / Developing / Strong classification.

Part 1 uses fixed thresholds. A later part replaces classify() with a trained
Decision Tree that reads the same stored attempts.
"""
from flask import current_app

from .scoring import score_pct

LABELS = {
    "Weak": {"css": "r", "advice": "Revise this lesson before your next attempt."},
    "Developing": {"css": "y", "advice": "Good start. A quick review will make this strong."},
    "Strong": {"css": "g", "advice": "Well understood. No extra study needed."},
}


def classify(pct):
    if pct < current_app.config["WEAK_BELOW"]:
        return "Weak"
    if pct < current_app.config["STRONG_FROM"]:
        return "Developing"
    return "Strong"


def analyse_attempt(attempt):
    """Overall score, per-topic breakdown, strongest/weakest topics and answer review."""
    topics = {}
    review = []
    order = {item["id"]: item["order"] for item in attempt.question_ids}
    answers = sorted(attempt.answers,
                     key=lambda a: [i["id"] for i in attempt.question_ids].index(a.question_id))
    for a in answers:
        q = a.question
        t = topics.setdefault(q.topic_id, {"topic": q.topic, "correct": 0, "total": 0})
        t["total"] += 1
        t["correct"] += a.is_correct
        disp = order.get(q.id, "abcd")
        label_of = {orig: "ABCD"[i] for i, orig in enumerate(disp)}
        review.append({
            "text": q.text, "topic": q.topic.name, "ok": a.is_correct,
            "chosen": getattr(q, f"option_{a.chosen}") if a.chosen else None,
            "chosen_label": label_of.get(a.chosen),
            "correct": getattr(q, f"option_{q.correct}"),
            "correct_label": label_of[q.correct],
            "why": q.explanation,
        })

    rows = []
    for t in sorted(topics.values(), key=lambda x: x["topic"].order):
        pct = score_pct(t["correct"], t["total"])
        label = classify(pct)
        rows.append({**t, "pct": pct, "label": label, "css": LABELS[label]["css"],
                     "advice": LABELS[label]["advice"]})

    correct = sum(r["correct"] for r in rows)
    total = sum(r["total"] for r in rows)
    ranked = sorted(rows, key=lambda r: (r["pct"], -r["topic"].order))
    return {
        "attempt": attempt,
        "score": attempt.score_pct if attempt.score_pct is not None else score_pct(correct, total),
        "correct": correct,
        "total": total,
        "overall_label": classify(attempt.score_pct or 0),
        "topics": rows,
        "weakest": ranked[0] if ranked else None,
        "strongest": ranked[-1] if ranked else None,
        "needs_revision": [r for r in rows if r["label"] != "Strong"],
        "review": review,
    }


def history_summary(attempts):
    """Scores across attempts, change since the first, and per-topic trend."""
    analyses = [analyse_attempt(a) for a in attempts]
    if not analyses:
        return {"analyses": [], "improvement": None, "best": None, "trend": []}
    first, last = analyses[0], analyses[-1]
    trend = []
    for row in last["topics"]:
        series = []
        for an in analyses:
            match = next((r for r in an["topics"] if r["topic"].id == row["topic"].id), None)
            series.append(match["pct"] if match else None)
        trend.append({"topic": row["topic"], "series": series, "label": row["label"],
                      "css": row["css"]})
    return {
        "analyses": analyses,
        "improvement": round(last["score"] - first["score"], 1) if len(analyses) > 1 else None,
        "best": max(a["score"] for a in analyses),
        "trend": trend,
    }
