# CyberSafe Portal

**Intelligent Cyber Safety Awareness and Learning Portal** — a final-year project.

| | |
|---|---|
| Domain | Cybersecurity (sub-domain: AI/ML, implementation: web development) |
| Backend | Python 3.9+, Flask 3, SQLAlchemy |
| Database | SQLite by default, MySQL-ready |
| Frontend | HTML, CSS, JavaScript (Jinja templates, no frameworks) |
| AI/ML | scikit-learn Decision Tree + rule-based fallback ("Hybrid Rule-Based Classification and Recommendation") |
| Other | ReportLab (PDF certificates with QR code), APScheduler (daily reminders), Remotion (topic videos) |

## Run it

```bash
cd "Merlin's Project"
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env              # then put a long random SECRET_KEY in .env
.venv/bin/python scripts/seed.py --demo --admin
.venv/bin/python run.py
```

Open **http://localhost:5001**.

| Account | Email | Password |
|---|---|---|
| Learner (demo) | `demo@example.com` | `Demo@1234` |
| Admin | `admin@example.com` | `Admin@1234` |

- Tests: `.venv/bin/python -m pytest -q` (103 tests). Against PostgreSQL like the live site:
  `TEST_DATABASE_URL=postgresql://user@host/testdb .venv/bin/python -m pytest -q`
- Reset to a clean database: delete `cybersafe.db`, then run the seed command again
- Retrain the AI model: `.venv/bin/flask --app run train-model` (or the button on Admin → AI model)
- Send due renewal reminders now: `.venv/bin/flask --app run check-renewals` (also runs daily at 08:00 and at start-up)

## The learner journey

```
Register / log in
 → 1 Basic learning (4 text lessons)                         Part 1
 → 2 Basic quiz (20 questions) → result analysis              Part 1
 → 3 AI recommendations (Decision Tree labels each topic)     Part 2
 → 4 Topic videos: watch ≥ 85% → quiz unlocks → score > 60%   Part 2
      (fail → watch progress resets, rewatch to 85%, retry)
 → 5 Advanced topics (4 more: lesson + video + quiz, same rule) Part 3
 → 6 Real-world scam simulation (5 random scenarios, > 60%)   Part 3
 → 7 Certificate (PDF + QR verification), valid 6 months      Part 3
 → Reminders 30 days / 7 days / on expiry → renewal           Part 4
      (3 latest-threat videos + quizzes + new simulation → renewed certificate)
Admin dashboard: learners, questions, scenarios, videos, certificates, emails, AI model   Part 4
```

### Part 1 — Login, basic learning, basic quiz, result analysis
- Register/login/logout, PBKDF2-SHA256 password hashing, CSRF on every form, 5 failed logins →
  60 s lockout, safe redirects, security headers, password reset by email (link valid 1 hour, single use).
- 4 lessons (Phishing, Passwords, Privacy, Safe browsing) with worked examples, do/don't lists and tips.
- Basic quiz: 5 random questions per topic from a 40-question bank, options shuffled, marked on the server.
- Result analysis: score = correct ÷ total × 100; each topic Weak (< 60), Developing (60–79), Strong (≥ 80);
  answer review with explanations; history and per-topic trend.

### Part 2 — AI recommendations and topic videos
- **Decision Tree** (`ml/train_model.py`): features = topic score, attempt number, seconds per question;
  labels Weak / Developing / Strong. Trained on a **synthetic** dataset (`ml/generate_dataset.py`,
  1,200 rows from a documented rubric plus 5% noise — clearly labelled as illustrative). Held-out
  accuracy ≈ 95%. If the model file is missing or fails, the same rubric is applied (hybrid fallback).
- Recommendations page orders the videos weakest-first and explains why.
- **11 animated narrated videos** (1:10–1:50 each, with captions) made with Remotion and offline
  text-to-speech; sources in `video/`.
- **85% rule**: the browser reports only the parts actually played (seeking doesn't count, speed capped
  at 2×). The server merges the intervals, clamps them to the real video length and rejects
  implausible jumps (more new viewing than the clock allows). Quiz unlocks at ≥ 85%.
- **Topic quiz**: 5 questions, pass = score **above** 60% (3/5 = 60% fails, 4/5 passes). A fail
  resets the watch progress to 0% (new "round"), so the learner must rewatch before retrying.

### Part 3 — Advanced learning, simulation, certificate
- Advanced topics unlock after all basic topics pass: QR-code scams, Ransomware, Social engineering,
  Identity theft (lesson notes + video + quiz).
- Simulation unlocks after all 8 topics pass: 5 random scenarios (SMS, email, calls, chat, web)
  from 10; choose the safest response; pass = above 60% (4 of 5). Feedback shows red flags.
- **Final score** = 50% × average of the 8 topic-quiz pass scores + 50% × simulation score.
- **Certificate** `CSC-YYYY-NNNN`, PDF with QR code to the public `/verify/<code>` page.
  Valid 6 calendar months (31 Aug → 28/29 Feb). Status: Active → Renewal Due (last 30 days) → Expired;
  Renewed when replaced.

### Part 4 — Renewal reminders, renewal, admin
- Reminder schedule stored per certificate (30-day, 7-day, expiry). A daily APScheduler job sends
  each one once; if several are overdue (server was off) only the latest is sent.
- Email: with no `MAIL_SERVER` set, emails are written to `logs/emails.log` and the Email log page.
  Set the SMTP values in `.env` to send real email.
- Renewal (opens when Renewal Due or Expired): 3 latest-threat videos (Deepfake & voice scams,
  New phishing tricks, UPI/payment scams) with the same 85% / > 60% rule, then a renewal simulation
  → new certificate linked to the old one; history kept.
- Admin: overview stats, learner progress, question bank CRUD, simulation scenario CRUD,
  replace a topic's video, certificates with a **demo tool** to move dates into the past
  (to show reminders without waiting months), "run renewal check now", email log, AI model
  details and retrain.

## Project structure

```
app/
  __init__.py          app factory, blueprints, error pages, CLI commands
  models.py            all database tables
  journey.py           stage gates and topic pass state (single source of truth)
  certs.py             certificate issue, 6-month validity, status, reminder schedule
  reminders.py         daily reminder check      scheduler.py   APScheduler set-up
  mailer.py            SMTP or log-file email
  auth/ main/ learning/ quiz/          Part 1
  intelligence/        classifier.py (Decision Tree + rules), recommender.py, routes
  topics/              video pages, watch tracking (watch.py), topic quizzes
  simulation/          engine.py (scenarios, grading, certificate on pass), routes
  certificates/        certificate pages, pdf.py (ReportLab), public verify page
  renewal/             renewal flow
  admin/               admin dashboard
  static/videos/       rendered MP4s, captions (.vtt), posters, manifest.json
data/                  lessons*.json, questions*.json, simulations.json, learner_topic_performance.csv
ml/                    generate_dataset.py, train_model.py, model.pkl, model_info.json
video/                 Remotion project: scripts.json (all narration), src/, scripts/narrate.mjs, render.mjs
scripts/seed.py        create tables + load content (+ --demo / --admin accounts)
tests/                 pytest suite
```

## Rebuilding the videos (optional)

Needs Node 18+ and macOS (narration uses the built-in `say` voices; set `VOICE=...` to change).

```bash
cd video && npm install
node scripts/narrate.mjs          # audio + captions + timings
node scripts/render.mjs           # MP4s + posters + manifest into app/static/videos
cd .. && .venv/bin/python scripts/seed.py
```

## Sign-up email codes (OTP) and getting them into the inbox

New accounts get a 6-digit code by email (valid 10 minutes, 5 tries, new code after 60 s);
the account can't log in until the code is entered. Without mail settings the email is written
to `logs/emails.log`. To send real email, put these in `.env` and restart:

```
MAIL_SERVER=smtp.gmail.com
MAIL_PORT=587
MAIL_USE_TLS=true
MAIL_USERNAME=yourportal@gmail.com
MAIL_PASSWORD=<16-character Google app password>
MAIL_SENDER=CyberSafe Portal <yourportal@gmail.com>
```

What the portal does to stay out of spam: sends through an authenticated SMTP account, always
uses that account as the From address, adds Date and Message-ID headers, sends a plain-text part
with the HTML, and keeps the subject short and factual ("123456 is your CyberSafe verification code").
What only the mail account can do: send from a provider that signs mail (Gmail, Outlook, Brevo,
SendGrid…). If you use your own domain, add its SPF, DKIM and DMARC records. A brand-new
address may land in spam the first few times; marking one message "Not spam" fixes that quickly.

## Publishing and updating without losing users

**GitHub stores the code only.** `.gitignore` keeps these out of the repository, so they are
never published: `.env` (passwords and keys), `cybersafe.db` (user accounts and progress),
`logs/` (emails, including sign-up codes) and `instance/` (issued certificate PDFs).
GitHub Pages can't run a Python site, so to put the portal online connect the GitHub repository
to a Python host (Render, Railway, PythonAnywhere…):

- Start command: `gunicorn wsgi:app --workers 1 --threads 4` (already in `Procfile`).
- Set the `.env` values in the host's environment settings, plus `BASE_URL=https://your-site`
  and `DEMO_TOOLS=false`.
- Keep the database on **persistent storage**: a MySQL/PostgreSQL database
  (`DATABASE_URL`), or a persistent disk for the SQLite file. A host's temporary disk is wiped
  on every deploy, which would delete the accounts.

**Updating:** change the code → `git add -A && git commit -m "…" && git push` → the host redeploys.
On every start the portal runs a safe update (`AUTO_UPDATE_CONTENT=true`): it adds any new
tables/columns and loads new or edited lessons, questions, scenarios and videos from `data/`.
It only inserts or updates content; user accounts, progress, attempts and certificates are
never deleted, so nobody has to sign up again. `tests/test_updates.py` checks this.

Never run the "reset" (deleting `cybersafe.db`) on the live site, and back the database up
regularly.

## Switching to MySQL

```bash
.venv/bin/pip install pymysql
```
In `.env`: `DATABASE_URL=mysql+pymysql://user:password@localhost/cybersafe`, create the empty
`cybersafe` database, then run `scripts/seed.py`. No code changes are needed.
