"""Hybrid Rule-Based Classification: a trained Decision Tree with the rubric as a fallback."""
import json
import os

from flask import current_app

FEATURES = ["score", "attempt_no", "secs_per_question"]
LEVELS = ["Weak", "Developing", "Strong"]
_cache = {"path": None, "mtime": None, "model": None}


def _model_path():
    p = current_app.config["MODEL_PATH"]
    return p if os.path.isabs(p) else os.path.join(current_app.root_path, "..", p)


def load_model():
    """Load (and cache) the trained model; None if it is missing or cannot be read."""
    path = _model_path()
    if not os.path.exists(path):
        return None
    mtime = os.path.getmtime(path)
    if _cache["path"] == path and _cache["mtime"] == mtime:
        return _cache["model"]
    try:
        import joblib
        model = joblib.load(path)
    except Exception:  # corrupt file or incompatible library version
        current_app.logger.exception("Could not load %s; using rules", path)
        model = None
    _cache.update(path=path, mtime=mtime, model=model)
    return model


def model_info():
    p = current_app.config["MODEL_INFO_PATH"]
    path = p if os.path.isabs(p) else os.path.join(current_app.root_path, "..", p)
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def rule_label(score, attempt_no, secs):
    """The same rubric the training data was built from (used when no model is available)."""
    weak, strong = current_app.config["WEAK_BELOW"], current_app.config["STRONG_FROM"]
    label = "Weak" if score < weak else "Developing" if score < strong else "Strong"
    if attempt_no >= 3 and label == "Strong":
        label = "Developing"
    if secs < 8 and score < strong:
        label = LEVELS[max(0, LEVELS.index(label) - 1)]
    return label


def predict(score, attempt_no, secs):
    """Return (label, source) where source is 'decision_tree' or 'rules'."""
    model = load_model()
    if model is not None:
        try:
            import pandas as pd
            row = pd.DataFrame([[score, attempt_no, secs]], columns=FEATURES)
            label = str(model.predict(row)[0])
            if label in LEVELS:
                return label, "decision_tree"
        except Exception:
            current_app.logger.exception("Decision Tree prediction failed; using rules")
    return rule_label(score, attempt_no, secs), "rules"
