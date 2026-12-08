# Demo scripts, part by part

Before any demo: delete `cybersafe.db`, run `.venv/bin/python scripts/seed.py --demo --admin`, then `.venv/bin/python run.py` and open http://localhost:5001.
Learner: `demo@example.com` / `Demo@1234`. Admin: `admin@example.com` / `Admin@1234`.

# Part 1 (about 8 minutes)

## 1. Introduction (1 min)
"Our project is the Intelligent Cyber Safety Awareness and Learning Portal. Today I'm showing Part 1: login, basic learning, the basic quiz and result analysis."
- Show the **home page** and the four steps of the journey.

## 2. Registration and security (1.5 min)
- Click **Register**. Type a weak password to show the strength meter, then a strong passphrase.
- Try mismatched passwords → error message.
- Create the account → you land on the dashboard.
- Explain: passwords are hashed (PBKDF2-SHA256), forms have CSRF protection, 5 wrong logins lock the account for 60 seconds.
- Log out, then log in again (optionally show a wrong password first).

## 3. Dashboard (30 s)
- 0 of 4 lessons, quiz locked, the "Start your first lesson" button.

## 4. Basic Learning (1.5 min)
- Open **Phishing awareness**. Scroll to the annotated phishing email and walk through the numbered red flags.
- Show the do/don't lists and key tips. Click **Mark as Complete** → it moves to the next lesson.
- Briefly open **Safe browsing** to show the real vs fake web address table.
- Complete the remaining lessons → the quiz unlocks.

## 5. Basic Quiz (1.5 min)
- Explain: 20 questions, 5 random per topic, options shuffled, answers marked on the server.
- Answer a few questions, use the number buttons to jump, then **Review answers** to show the unanswered warning.
- Submit.

## 6. Result Analysis (2 min)
- Overall score ring and level.
- **Topic-wise performance**: bars with the 60% and 80% lines; Weak / Developing / Strong.
  "These thresholds are the rubric; in Part 2 a Decision Tree learns it and adds attempt count and answer speed."
- Revision plan and the answer review with explanations (filter to "Wrong").
- **Retake with new questions**, then open **Result Analysis** in the sidebar to show the history table, best score and change since the first attempt.

## Likely questions
- **Where is the data stored?** SQLite now; MySQL by changing one setting (`DATABASE_URL`).
- **Can users see the correct answers before submitting?** No. The page only has the option text, and marking happens on the server.
- **How is the score calculated?** Correct ÷ total × 100, overall and per topic.
- **Testing?** 65 automated tests (`pytest`) cover login, email verification codes, password reset, lessons, quiz marking, analysis, the 85% rule, the Decision Tree, simulation, certificates, reminders, renewal and admin access.


# Part 2: AI Recommended and topic videos (about 8 minutes)

## 1. From quiz to AI (2 min)
- After the basic quiz, click **Next: AI Recommended Videos**.
- Explain the three features (topic score, attempt number, seconds per question) and the labels.
- Point at "Decided by: Decision Tree" and the model accuracy / feature importance on the right.
- Admin → **AI Model** (log in as admin in a second browser): confusion matrix and the learned rules.
  "The training data is synthetic, generated from our rubric, because no public dataset exists. If the
  model file is missing, the portal falls back to the same rules: a hybrid approach."

## 2. Video learning and the 85% rule (4 min)
- **Topic Videos**: cards are ordered weakest-first; each shows the AI label and watch progress.
- Open the weakest topic. Play the video (captions on). Show the green bar filling only where you watched.
- Drag the playhead forward: the skipped part stays grey. "Seeking doesn't count; speed is capped at 2x;
  the server checks the times against the clock."
- The quiz button is locked until 85%. Let it reach 85% (or play at 2x) → it unlocks.

## 3. Pass and fail (2 min)
- Take the Quiz and get 3 of 5 (60%): **not passed**, because the rule is *above* 60%.
  The watch bar is back to 0% ("Round 2"): rewatch to 85% before retrying.
- Pass with 4 or 5 of 5: "Passed" and the next topic is suggested.

# Part 3: Advanced learning, simulation, certificate (about 7 minutes)

- After all four basic topics pass, **Advanced Topics** unlock (QR scams, ransomware, social engineering,
  identity theft). Open one: lesson notes under the video, same 85% / above-60% rule.
- When all 8 topics pass, open **Scam Simulation**: five random realistic scenarios (SMS, email, call,
  chat, web page). Choose the safest response.
- Result: red flags and explanation for each scenario. 4 of 5 (80%) passes and the certificate is issued.
- **Certificates**: final score (50% topic quizzes + 50% simulation), issue and expiry dates (6 months),
  **Download PDF** (QR code), and the **public verification page**.

# Part 4: Renewal reminders, renewal and admin (about 7 minutes)

- Admin → **Certificates**: explain the 30-day / 7-day / expiry reminders and their status.
- Demo tool: set the certificate to "25 days left" → status becomes **Renewal Due**.
  Click **Run Renewal Check Now** → Admin → **Email Log** shows the reminder email
  ("in production this goes by SMTP; the job also runs automatically every day at 08:00").
- As the learner: dashboard shows **Renew your certificate**. Open **Renewal** → Start Renewal →
  three latest-threat videos (deepfake/voice scams, new phishing tricks, UPI/payment scams), same rules →
  renewal simulation → new certificate linked to the old one; the old one shows **Renewed**.
- Admin tour: overview statistics, learners (watch %, rounds, quiz tries), question bank (add/edit),
  simulation scenarios, replacing a video, AI Model retrain.
