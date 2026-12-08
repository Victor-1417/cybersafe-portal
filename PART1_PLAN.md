# Plan: Part 1 of the CyberSafe Portal (Login, Basic Learning, Basic Quiz, Result Analysis)

## Context
The user is building the "Intelligent Cyber Safety Awareness and Learning Portal" as a final-year project and will demo it to faculty in parts. Part 1 is: user login/registration, traditional (text + illustration) basic learning, basic quiz, and result analysis. Later parts (videos with 85% watch rule, recommendations/ML, advanced learning, simulation, certificates, renewal, admin) will be requested separately.

**Approach chosen: build part by part, on a foundation designed for the whole project.** Each part is fully finished, tested and demo-ready before the next starts, so faculty always see working, polished software and feedback can shape the next part. The folder structure, database models and app setup are laid out now so later parts plug in without rewriting Part 1. Building everything at once would mean showing faculty half-hidden code and reworking it after their feedback.

Decisions already made: Flask + SQLAlchemy with SQLite now (switch to MySQL by changing `DATABASE_URL`), plain HTML/CSS/JS frontend, visual style from the walkthrough artifact (road-sign yellow `#ffcf2e`, ink `#15161b`, green `#15a35f`, red `#e23b3b`, Archivo + Atkinson Hyperlegible). Project folder: `/Volumes/Vicky's Drive/Merlin's Project` (contains only `walkthrough/`). System Python 3.9.6, nothing installed: use a venv.

## Folder structure (Part 1 files only; later parts add blueprints beside them)
```
Merlin's Project/
  run.py  config.py  requirements.txt  .env.example  README.md  .gitignore
  app/
    __init__.py            # create_app(), db, login_manager, csrf, blueprints, error pages
    models.py              # User, Topic, Lesson, LessonProgress, Question, QuizAttempt, QuizAnswer
    auth/      __init__.py routes.py forms.py
    main/      __init__.py routes.py          # home, dashboard
    learning/  __init__.py routes.py          # topic list, lesson pages, mark complete
    quiz/      __init__.py routes.py scoring.py analysis.py
    templates/ base.html, home.html, dashboard.html, errors/404.html,
               auth/login.html, auth/register.html,
               learning/index.html, learning/lesson.html,
               quiz/start.html, quiz/take.html, quiz/result.html, quiz/history.html
    static/    css/style.css  js/quiz.js  img/ (inline-SVG illustrations per topic)
  data/
    lessons.json           # 4 basic topics, each 3–4 sections + tips + example
    questions.json         # 10 questions per topic (40 total), 4 options, answer, explanation
  scripts/seed.py          # create tables, load JSON (idempotent)
  tests/  conftest.py test_auth.py test_learning.py test_quiz.py test_analysis.py
```

## Data model (models.py) — designed for later parts too
- `User` (id, name, email unique, password_hash, role default "user", created_at)
- `Topic` (id, slug, name, level basic/advanced, order, summary) — advanced rows added in a later part
- `Lesson` (id, topic_id, title, body_html, tips JSON, example JSON, order)
- `LessonProgress` (user_id, lesson_id, completed_at; unique pair)
- `Question` (id, topic_id, level, text, option_a–d, correct, explanation)
- `QuizAttempt` (id, user_id, stage "basic", started_at, submitted_at, time_taken_s, score_pct, question_ids JSON)
- `QuizAnswer` (attempt_id, question_id, chosen, is_correct)
Later parts add tables (videos, watch progress, certificates…) without touching these.

## Features

**1. Authentication**
- Register (full name, email, password, confirm), login, logout, "remember me". Flask-WTF forms with CSRF and server-side validation (email format, unique email, password ≥ 8 chars with a letter and a number, passwords match). Werkzeug password hashing. Generic "invalid email or password" message.
- Simple login rate limit in session (5 failed tries → wait 60 s). `@login_required` on all learning/quiz pages. Secure session cookie settings, `SECRET_KEY` from `.env`.
- Forgot password: shown as a link to a "contact admin" note (real reset needs email, which comes with the renewal part).

**2. Dashboard**
- Greeting, overall progress (lessons completed of total, quiz status), 4 topic cards with status (Not started / In progress / Completed), latest quiz score with a link to its analysis, clear next-step button.

**3. Traditional basic learning** — 4 topics: Phishing awareness, Password safety, Online privacy, Safe browsing.
- Topics page → lesson page per topic: readable article (sections, inline SVG illustration, a realistic example such as a fictional phishing email with red flags marked, do/don't list, key tips box), previous/next navigation, "Mark as complete".
- Content written by me from well-known public guidance (CISA-style advice), clearly educational, fictional examples only.
- Quiz unlocks when all 4 topics are marked complete (dashboard explains why it is locked).

**4. Basic quiz**
- 20 questions: 5 random per topic from the 40-question bank, options shuffled per attempt; question set stored on the attempt so refresh doesn't reshuffle.
- One page with a question-by-question view (JS: next/previous, progress bar, answered count, "review before submit"); works without JS as a plain form. Correct answers are never sent to the browser; grading is server-side. Timer records time taken (shown, not enforced).
- Retakes allowed; every attempt saved.

**5. Result analysis** (quiz/analysis.py)
- Overall score = correct / total × 100, with pass/needs-practice message.
- Topic-wise scores with horizontal bars and labels: below 60% Weak, 60–79% Developing, 80%+ Strong (rule-based now; the Decision Tree replaces it in the later "intelligence" part using these same stored attempts).
- Strongest and weakest topic called out, with a link back to the weak topic's lesson ("Revise this topic").
- Answer review: each question, your answer, correct answer, explanation.
- History page: all attempts with date, score and time; improvement vs first attempt; per-topic trend across attempts (small bar comparison).
- Charts drawn with plain HTML/CSS bars (no external library needed).

## Design
Matches the walkthrough: yellow hero on home, dark sidebar app layout after login, Archivo headings, Atkinson Hyperlegible body, chips for status, red/green answer feedback. Responsive down to phone width, visible focus states, accessible labels, flash messages styled as toasts, custom 404/500 pages.

## Build steps
1. venv + `requirements.txt` (Flask 3.0, Flask-SQLAlchemy, Flask-Login, Flask-WTF, email-validator, python-dotenv, pytest), config, app factory, models, seed script, base layout + CSS.
2. Auth (register, login, logout, rate limit) + home + dashboard.
3. Write `lessons.json` (4 topics) and `questions.json` (40 questions with explanations); learning pages + progress.
4. Quiz: start, take (with quiz.js), submit, grading.
5. Result analysis + history pages.
6. Tests, README (setup, run, seed, demo account, how to switch to MySQL, what Part 2 will add), and a short "Part 1 demo script" for the faculty presentation.

## Verification
- `pytest`: register (valid, duplicate email, weak password, mismatched passwords), login success/failure/rate-limit, protected pages redirect when logged out, lesson completion, quiz locked until all lessons done, 20 questions with 5 per topic, grading math, answers not present in quiz page HTML, topic classification thresholds (59→Weak, 60→Developing, 80→Strong), history ordering and improvement.
- Manual: `python scripts/seed.py`, `python run.py`, then walk register → lessons → quiz → result → retake → history in the built-in browser at localhost, at desktop and phone widths; screenshot each page; check the console for errors.
