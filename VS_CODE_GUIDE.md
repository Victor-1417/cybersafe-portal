# Running the CyberSafe Portal in VS Code

## 1. Open the project

1. Open **Visual Studio Code**.
2. **File → Open Folder…** → choose `Vicky's Drive / Merlin's Project` → **Open**.
3. If VS Code asks *"Do you trust the authors?"*, click **Yes, I trust the authors**.
4. If it suggests extensions (Python, Jinja), click **Install**.
5. Bottom-right corner should show the Python version with **('.venv')**. If not: press
   `Cmd + Shift + P` → type **Python: Select Interpreter** → pick the one with **.venv**.

## 2. Run it and show the output

Click the **Run and Debug** icon on the left bar (▷ with a bug), choose an item from the
drop-down at the top, then press the green ▷ (or **F5**). Output appears in the **Terminal** at the bottom.

| Choose | What it shows |
|---|---|
| **1. Run the CyberSafe Portal (website)** | Starts the website. The terminal prints `Running on http://127.0.0.1:5001` and the browser opens it. Log in with `demo@example.com` / `Demo@1234` (learner) or `admin@example.com` / `Admin@1234` (admin). Stop with the red ■ button. |
| **2. Run all automated tests (pytest)** | Runs the 103 tests one by one, each marked `PASSED`, ending with `103 passed`. |
| **3. Train the AI model (Decision Tree)** | Trains the model and prints its accuracy, feature importance and the decision tree's rules. |
| **4. Load content + demo accounts (seed)** | Loads lessons, questions, scenarios and videos into the database and makes sure the two demo accounts exist. |

**Without the Run menu** (same result): **Terminal → New Terminal**, then type:

```bash
.venv/bin/python run.py                  # the website, then open http://localhost:5001
.venv/bin/python -m pytest -v            # the tests
.venv/bin/python -m ml.train_model      # the AI model
```

**Tests panel:** the flask icon on the left bar lists every test; click ▷ next to any one to run just that test.

**Debugging (to show the code running live):** open `app/quiz/scoring.py`, click left of a line number to
put a red dot (breakpoint), run option 1, take a quiz in the browser, and VS Code pauses on that line
showing the variables.

## 3. Languages used

| Language | Where | What it does | Size |
|---|---|---|---|
| **Python** 3 | `app/`, `ml/`, `tests/`, `scripts/`, `run.py`, `config.py`, `wsgi.py` | The whole server: pages, logins, quizzes, scoring, AI recommendations, video rules, certificates, emails, reminders, admin | 61 files, ~4,800 lines |
| **SQL** (through SQLAlchemy) | `app/models.py` (tables), `app/seed.py` (a few `ALTER TABLE` statements) | Database: SQLite on the Mac, PostgreSQL on the live site. SQLAlchemy turns Python classes into SQL | 19 tables |
| **HTML** + **Jinja** templates | `app/templates/` | Every page's layout. Jinja fills in data, like `{{ current_user.name }}` | 48 files, ~2,300 lines |
| **CSS** | `app/static/css/style.css` | Colours, layout, sidebar, hover animations, phone layout | ~440 lines |
| **JavaScript** (in the browser) | `app/static/js/` | Quiz screen, video watch tracking (85% rule), password meter, resizable sidebar | 3 files, ~300 lines |
| **JavaScript** (Node.js) + **React (JSX)** | `video/` | Generates the 11 animated videos (4 basic, 4 advanced, 3 renewal): React describes each animated scene, Node.js adds the narration and captions, and Remotion renders it to MP4. Runs once on the Mac; the website only plays the finished MP4 files | 6 files, ~550 lines |
| **JSON** | `data/`, `video/scripts.json` | Content: lessons, 104 questions, 16 scam scenarios, video scripts | |
| **CSV** | `data/learner_topic_performance.csv` | 1,200 rows of training data for the AI model | |
| **YAML** | `render.yaml` | Hosting setup for Render (the live website) | |
| **Markdown** | `README.md`, `DEMO_SCRIPT.md`, this file | Documentation | |

Main Python libraries: **Flask** (web framework), **Flask-Login** (sessions), **Flask-WTF** (forms and
CSRF protection), **SQLAlchemy** (database), **scikit-learn** + **pandas** (AI model), **ReportLab** (PDF
certificates), **APScheduler** (daily reminder job), **pytest** (tests), **gunicorn** (live server).

## 4. Project structure

```text
Merlin's Project/
├── run.py                      Python   Start the website on your computer (python run.py)
├── wsgi.py                     Python   Start the website on the live server (gunicorn)
├── config.py                   Python   Settings: database, email, time zone, security limits
├── requirements.txt            text     Python libraries to install
├── render.yaml, Procfile       YAML     Hosting setup for Render
├── .env                        text     Secrets on this Mac (email password). Never shared
│
├── app/                        ── the web application ──
│   ├── __init__.py             Python   Creates the app, connects all parts
│   ├── models.py               Python+SQL  Database tables (users, quizzes, videos, certificates…)
│   ├── seed.py                 Python+SQL  Loads content from data/ into the database
│   ├── auth/                   Python   Sign up, email code (OTP), log in, forgot password
│   ├── main/                   Python   Home, dashboard, My Account, Privacy Notice
│   ├── learning/               Python   Basic Learning lessons
│   ├── quiz/                   Python   Basic Quiz: picking questions, scoring, result analysis
│   ├── intelligence/           Python   AI: Decision Tree labels topics Weak/Developing/Strong
│   ├── topics/                 Python   Topic videos, 85% watch rule, topic quizzes
│   ├── simulation/             Python   Scam simulation: scenarios and grading
│   ├── certificates/           Python   Certificate PDF with QR code
│   ├── renewal/                Python   6-month renewal journey
│   ├── admin/                  Python   Admin dashboard: learners, questions, videos, emails, AI model
│   ├── mailer.py, otp.py       Python   Sending emails and 6-digit codes
│   ├── reminders.py, scheduler.py  Python  Daily certificate-expiry reminder emails
│   ├── throttle.py             Python   Login locks and email limits (security)
│   ├── fairness.py             Python   Stops "pick the longest answer" guessing
│   ├── account.py              Python   Download or delete my data
│   ├── templates/              HTML+Jinja  All pages (learner, admin, emails)
│   └── static/
│       ├── css/style.css       CSS      Design and animations
│       ├── js/app.js           JavaScript  Menu, password meter, resizable sidebar
│       ├── js/quiz.js          JavaScript  One-question-at-a-time quiz screen
│       ├── js/video.js         JavaScript  Tracks how much of a video was watched
│       └── videos/             MP4, VTT, JPG  The 11 finished videos, captions, thumbnails
│
├── data/                       JSON, CSV  Lessons, questions, scenarios, AI training data
├── ml/                         ── the AI model ──
│   ├── generate_dataset.py     Python   Builds the training data (CSV)
│   ├── train_model.py          Python   Trains the Decision Tree, saves model.pkl
│   └── model.pkl               binary   The trained model the website uses
├── video/                      ── video generator (runs once on the Mac, not part of the website) ──
│   ├── scripts.json            JSON     Narration text for each scene
│   ├── scripts/narrate.mjs     JavaScript (Node)  Text-to-speech voice + captions
│   ├── scripts/render.mjs      JavaScript (Node)  Renders each video to MP4
│   └── src/*.jsx               React (JSX)  The animated scenes
├── scripts/seed.py             Python   Load content and demo accounts
├── tests/                      Python   103 automated tests (pytest)
└── .vscode/                    JSON     The Run buttons used in section 2
```

## 5. How a request flows (for the viva)

```text
Browser (HTML/CSS/JS)  →  Flask route (Python)  →  logic (scoring / AI / rules, Python)
        ↑                                                   ↓
  Jinja page (HTML)  ←  data  ←  SQLAlchemy  ←→  Database (SQLite / PostgreSQL)
```

Example: submitting the Basic Quiz → `app/quiz/routes.py` receives the answers → `app/quiz/scoring.py`
marks them → `app/quiz/analysis.py` works out topic scores → `app/intelligence/recommender.py` asks the
Decision Tree (`ml/model.pkl`) for Weak/Developing/Strong → results saved by `app/models.py` → shown by
`app/templates/quiz/result.html`.

## 6. Good files to open in front of faculty

| To explain | Open |
|---|---|
| The AI model | `ml/train_model.py`, then `app/intelligence/classifier.py` |
| Quiz scoring and topic analysis | `app/quiz/scoring.py`, `app/quiz/analysis.py` |
| The 85% video rule | `app/topics/watch.py` and `app/static/js/video.js` |
| Certificates and 6-month validity | `app/certs.py`, `app/certificates/pdf.py` |
| Database design | `app/models.py` |
| Security (passwords, OTP, locks) | `app/models.py` (`set_password`), `app/otp.py`, `app/throttle.py` |
