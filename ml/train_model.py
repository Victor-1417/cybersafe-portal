"""Train the Decision Tree that labels each topic Weak / Developing / Strong.

Run:  python -m ml.train_model   (generates the synthetic dataset first if it is missing)
Saves ml/model.pkl and ml/model_info.json (accuracy, feature importance, readable tree).
"""
import json
import os
from datetime import datetime

import joblib
import pandas as pd
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier, export_text

from ml import generate_dataset

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = generate_dataset.OUT
MODEL = os.path.join(ROOT, "ml", "model.pkl")
INFO = os.path.join(ROOT, "ml", "model_info.json")
FEATURES = ["score", "attempt_no", "secs_per_question"]
CLASSES = ["Weak", "Developing", "Strong"]


def train(data_path=DATA, model_path=MODEL, info_path=INFO):
    if not os.path.exists(data_path):
        generate_dataset.main()
    df = pd.read_csv(data_path)
    X, y = df[FEATURES], df["label"]
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.25, random_state=7,
                                                        stratify=y)
    model = DecisionTreeClassifier(max_depth=4, min_samples_leaf=10, random_state=7)
    model.fit(X_train, y_train)
    pred = model.predict(X_test)
    acc = accuracy_score(y_test, pred)
    info = {
        "trained_at": datetime.now().isoformat(timespec="seconds"),
        "algorithm": "DecisionTreeClassifier (max_depth=4, min_samples_leaf=10)",
        "dataset": os.path.relpath(data_path, ROOT),
        "dataset_note": "Synthetic, generated from a documented rubric (see ml/generate_dataset.py).",
        "rows": int(len(df)), "train_rows": int(len(X_train)), "test_rows": int(len(X_test)),
        "features": FEATURES,
        "accuracy": round(float(acc), 4),
        "importance": {f: round(float(v), 4) for f, v in zip(FEATURES, model.feature_importances_)},
        "classes": CLASSES,
        "confusion_matrix": confusion_matrix(y_test, pred, labels=CLASSES).tolist(),
        "report": classification_report(y_test, pred, labels=CLASSES, output_dict=True, zero_division=0),
        "tree": export_text(model, feature_names=FEATURES),
    }
    joblib.dump(model, model_path)
    with open(info_path, "w", encoding="utf-8") as f:
        json.dump(info, f, indent=1)
    return info


if __name__ == "__main__":
    i = train()
    print(f"Accuracy on held-out data: {i['accuracy']:.1%}")
    print("Feature importance:", i["importance"])
    print(i["tree"])
