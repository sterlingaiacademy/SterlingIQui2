# STERLING IQ — AI teaching tools for colleges (multi-college SaaS)

Question papers, class packs, slides, answer-sheet marking, feedback and classroom tools for faculty, with **accounts, roles and a private workspace for each college**. The architecture and the reasons behind it are in [docs/SAAS_ARCHITECTURE.md](docs/SAAS_ARCHITECTURE.md).

## Run it locally

```bash
python -m venv .venv-mac && source .venv-mac/bin/activate
pip install -r requirements.txt
cp .env.example .env          # add OPENAI_API_KEY; everything else can stay empty locally
flask --app app db upgrade    # creates instance/sterling.db (python app.py also does this)
flask --app app create-superadmin   # your company's first platform admin (asks for a password)
flask --app app seed-demo     # optional: a demo college with an admin and a teacher
python app.py                 # http://127.0.0.1:5000
```

Without `SMTP_HOST`, confirmation, reset and invite emails are **printed in the terminal running the app**. Copy the link from there.

## Who does what

| Role | How they get an account | What they can do |
|---|---|---|
| Super Admin (your team) | `flask --app app create-superadmin` | `/platform-admin/`: create colleges, invite college admins, pause or reactivate colleges |
| College Admin | Invitation link from a Super Admin or another college admin | `/admin/`: teachers, join code, email domains, departments, programmes, subjects, tools shown, activity log |
| Teacher | Sign up at `/register` with the college join code (and confirm the email), or use a personal invite link | All teaching tools; their own My Work; syllabus uploads for their college |

Add a college from the command line: `flask --app app create-college "College Name" admin@college.edu`.

## Test

```bash
python -m unittest discover -s tests -v
```

40 automated tests cover the login wall, CSRF, email and mobile sign-up, SMS code checks (with a stand-in for Twilio that only accepts the real code), login by email or mobile, password reset by email or SMS, rate limits, roles, and isolation between colleges.

## Sign-up and login

- **Email:** name, email, password twice. With `SMTP_*` set, a confirmation link is emailed first; without an email service the account is ready at once.
- **Mobile:** with Twilio set: name, number, "Send OTP", then the SMS code and the password twice. Without Twilio (for now): name, number and password twice; the account is ready at once and the number is saved as *not verified*. Adding the `TWILIO_*` values switches the OTP step back on, no code change needed.
- **Login:** email + password, or mobile + password. No code is asked for at login.
- **College:** the college admin shares the sign-up link from *Manage college* (the join code is inside it), or teachers type the join code.

Email needs `SMTP_*` in `.env`; test it with `flask --app app send-test-email you@example.com`. SMS needs the three `TWILIO_*` values; check with `flask --app app sms-status`. See `.env.example`.

## Production checklist

- Set `APP_ENV=production`, a random `SECRET_KEY`, `DATABASE_URL=postgresql://…` (`pip install "psycopg[binary]"`), `APP_BASE_URL`, `SESSION_COOKIE_SECURE=true`, the `SMTP_*` settings (without them, production switches email sign-up off), and the `TWILIO_*` settings for mobile sign-up.
- Run `flask --app app db upgrade` on each deploy. Serve with a WSGI server, for example `gunicorn -w 4 app:app`, behind HTTPS, and set `TRUST_PROXY=true` behind a proxy.
- Rate limits are kept in memory per process. With several servers, move them to Redis.

---

## Original Math-in-Business module

A Python (Flask) hybrid chatbot built for **Business & Management degree teachers and students** (BBA / BCom / MBA). When a student types any mathematics topic, the chatbot explains where it is used in real-life business, provides concrete corporate applications, a worked numerical mini case study, career roles, and a faculty classroom discussion prompt.

## Features

- **Works Offline Out-of-the-Box**: Includes 28 curated Business & Management math modules across 5 syllabus areas (Calculus & Optimization, Financial Mathematics, Statistics & Business Analytics, Linear Algebra & Operations Research, Decision Science & Game Theory) with smart natural-language and typo-tolerant matching.
- **Hybrid AI Support (Optional)**: Add a Google Gemini or OpenAI API key (via `.env` or directly in the **AI Settings** modal) to answer *any* custom math topic or industry-specific question.
- **Built for Faculty & Students**:
  - Audience level selector (**BBA / Undergraduate**, **MBA / Executive Strategy**, **Quick Managerial Intuition**)
  - Searchable syllabus topic sidebar
  - One-click **Copy Lesson Card** & **Export Notes** (`.md`) for slides or LMS handouts

## Quick Start

1. **Activate the virtual environment** (already created in `.venv`):
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```
   *(Or create one fresh with `python -m venv .venv` and `pip install -r requirements.txt`.)*

2. **Run the Flask web app**:
   ```powershell
   .\.venv\Scripts\python.exe app.py
   ```

3. **Open in your browser**:
   Visit `http://127.0.0.1:5000`

## Enabling Optional AI Mode

- **In the Web UI**: Click **AI Settings** in the bottom-left sidebar, choose **Google Gemini** or **OpenAI**, and paste your API key.
- **Or via `.env`**: Copy `.env.example` to `.env` and set `GEMINI_API_KEY` or `OPENAI_API_KEY`.

## Customizing the Syllabus

To add or edit offline topics for your specific course syllabus, edit the `TOPICS` list in `knowledge_base.py`.
