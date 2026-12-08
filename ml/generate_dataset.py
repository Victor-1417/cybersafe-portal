"""Generate the SYNTHETIC training data for the weak-topic classifier.

There is no public dataset of learners' cyber-safety quiz scores, so this script creates an
illustrative one from a documented labelling rubric (the "expert rules") plus a little noise.
The Decision Tree then learns these rules from examples. Replace this file's output with real,
anonymised learner data once the portal has been used by a cohort.

Rubric (per learner per topic):
  score < 60            -> Weak
  60 <= score < 80      -> Developing
  score >= 80           -> Strong
  needed 3+ attempts and Strong            -> Developing (knowledge not yet stable)
  rushed (< 8 s per question) and score < 80 -> one level lower (guessing)
  ~5% of labels are randomly changed to mimic real-world noise.

Features: score (0-100), attempt_no (1..), secs_per_question.
Run:  python -m ml.generate_dataset   -> data/learner_topic_performance.csv
"""
import csv
import os
import random

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "learner_topic_performance.csv")
LEVELS = ["Weak", "Developing", "Strong"]
TOPICS = ["phishing", "passwords", "privacy", "safe-browsing"]


def rubric(score, attempt_no, secs):
    label = "Weak" if score < 60 else "Developing" if score < 80 else "Strong"
    if attempt_no >= 3 and label == "Strong":
        label = "Developing"
    if secs < 8 and score < 80:
        label = LEVELS[max(0, LEVELS.index(label) - 1)]
    return label


def generate(n=1200, seed=42, noise=0.05):
    rng = random.Random(seed)
    rows = []
    for i in range(n):
        attempt_no = rng.choices([1, 2, 3, 4, 5], weights=[45, 25, 15, 10, 5])[0]
        # Quizzes have 5 questions per topic, so topic scores move in 20-point steps.
        skill = rng.random()
        correct = sum(rng.random() < 0.25 + 0.7 * skill for _ in range(5))
        score = correct * 20
        secs = round(max(2.0, rng.gauss(22 if skill > 0.4 else 14, 8)), 1)
        label = rubric(score, attempt_no, secs)
        if rng.random() < noise:
            label = rng.choice([l for l in LEVELS if l != label])
        rows.append({"learner_id": f"L{i // 4:04d}", "topic": TOPICS[i % 4], "score": score,
                     "attempt_no": attempt_no, "secs_per_question": secs, "label": label})
    return rows


def main():
    rows = generate()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {len(rows)} synthetic rows to {OUT}")


if __name__ == "__main__":
    main()
