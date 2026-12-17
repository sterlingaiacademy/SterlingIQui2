# STERLING IQ: architecture report and SaaS plan

This report has two parts. Part A describes the app **as it was** before the SaaS work. Part B describes what was built and how to run it.

---

## Part A: what existed before

### 1. Technology stack

| Layer | Technology |
|---|---|
| Backend | Python 3 with **Flask** (a single file, `app.py`, plus service modules such as `cia_setter_service.py` and `platform_core/`) |
| Frontend | Server-rendered **Jinja HTML templates** with plain JavaScript and CSS (no React or Vue) |
| AI | OpenAI or Gemini over HTTPS, using keys from `.env` |
| Files | python-docx, python-pptx, openpyxl and pypdf build the Word, PowerPoint, Excel and PDF files |

### 2. Database

**There was no database.** No PostgreSQL, MySQL, MongoDB or SQLite, and no ORM. Nothing was installed for one either: `requirements.txt` had no database driver.

Data lived in three places instead:

| Data | Where it was kept | Problem for a SaaS |
|---|---|---|
| College setup (college name, programmes, hidden tools) | `localStorage` in each teacher's browser | Every teacher set it up separately. It was lost when the browser data was cleared, and an admin could not manage it. |
| "My Work" (saved papers, decks, evaluations) | `IndexedDB` in each teacher's browser | It never left that one computer, had no owner and no backup, and could not be used on another device. |
| Uploaded syllabus documents (Teaching Assistant) | A Python list **in server memory** | **One list shared by everybody.** College A's syllabus would be used to answer College B's teachers. It was also wiped on every restart. |

So there was no schema: no tables or collections existed.

### 3. Authentication

**None.** There were no accounts, no login and no sessions. Every page and every `/api/...` endpoint was open to anyone who could reach the server. There were no roles and no tenant (college) separation.

### 4. Was it suitable for multi-tenant SaaS?

The **tools themselves** were suitable. They are stateless: they take a request, call the AI and return a result. They do not need to change.

The **data layer** was not suitable:

- There was no persistent store to hold users, colleges or saved work.
- The shared, in-memory syllabus store leaked data between colleges.
- With no identity, the server could not tell one college from another.

### 5. Required database changes

A database had to be **added**. Nothing was replaced, because nothing existed. It needs tables for:

- institutions (colleges)
- users and their roles
- departments, programmes and subjects (courses)
- which teacher teaches which subject
- invitations, and email-verification and password-reset tokens
- saved work
- syllabus documents
- an audit log

---

## Part B: what was built

### Database choice

**SQLAlchemy ORM + Flask-Migrate (Alembic migrations).** It uses **SQLite** by default and **PostgreSQL** in production, set by one environment variable, `DATABASE_URL`.

- SQLite needs no setup, so the app still runs on a laptop with one command.
- For real customers, PostgreSQL is recommended: it handles many teachers writing at the same time, backups and hosting. Switching is a config change, not a code change, because all access goes through SQLAlchemy.

### Tenancy model: shared database, tenant column

Every college is an **Institution**. Every row of college-owned data carries an `institution_id`.

- **The server decides the tenant from the logged-in user's session, never from anything the browser sends.**
- Every query for college data goes through helpers that add `WHERE institution_id = <your college>`.
- Saved work is filtered further, by `user_id`.
- A record from another college looks exactly like a record that does not exist: **404**, not 403, so other colleges' IDs cannot even be confirmed.
- The syllabus (RAG) store is now **one separate store per college**. It is saved to the database and reloaded after a restart.

### Tables

```
institutions        id, name, slug, join_code, status (active/suspended), allowed_email_domains, settings(JSON), created_at
departments         id, institution_id → institutions, name
programmes          id, institution_id → institutions, department_id → departments (optional), name, level
subjects            id, institution_id → institutions, programme_id → programmes, name, code, semester
subject_teachers    subject_id → subjects, user_id → users        (which teacher teaches what)
users               id, institution_id → institutions (empty for platform staff), email (unique), full_name,
                    password_hash, role, department_id → departments, email_verified_at, is_active,
                    session_version, preferences(JSON), last_login_at, created_at
invitations         id, institution_id, email, role, token_hash, expires_at, accepted_at, created_by_id
auth_tokens         id, user_id, purpose (verify_email / reset_password), token_hash, expires_at, used_at
work_items          id, institution_id, user_id, public_id, tool, title, summary, state(JSON), created_at, updated_at
knowledge_documents id, institution_id, uploaded_by_id, name, doc_type, text, created_at
audit_logs          id, institution_id, actor_id, action, target, detail, ip, created_at
```

### Roles and permissions

Roles live in one table in the code (`saas/permissions.py`). Each role is a list of named permissions. To add a role later, such as "HOD" or "Exam cell", you add one entry there; no database change is needed.

| Role | Can do |
|---|---|
| **Super Admin** (your company) | Create, suspend and reactivate colleges. See every college with counts. Invite each college's first admin. Use the tools. |
| **College Admin** | Manage teachers (invite, change role, deactivate), departments, programmes, subjects and teaching assignments, college settings, the join code and the allowed email domains. Use the tools. |
| **Teacher** | Use all teaching tools. See and manage only their **own** saved work. Upload syllabus documents for their college. |

Checks run on the **server**. Hidden buttons are only a convenience.

### How teachers join

Teachers can join in two ways:

1. **College join code.** The admin shares a code such as `GRN-7K2QX4`. A teacher registers with name, email, password and the code. They must confirm their email before logging in. The admin can limit sign-ups to the college's email domain, such as `greenfield.edu.in`, and can change the code at any time.
2. **Personal invite link.** The admin enters a teacher's email and gets a single-use link, valid for 7 days. Opening the link means the email is already confirmed.

Each new college starts with an invite link for its first admin, which the Super Admin creates.

### Security measures

- Passwords are hashed with **scrypt**, Werkzeug's default memory-hard algorithm. They are never stored or logged in plain text.
- Email-verification, reset and invite tokens are random 256-bit values. Only their SHA-256 hash is stored, and each token is single-use and time-limited: 48 hours to verify, 1 hour to reset, 7 days for an invite.
- Changing or resetting a password signs out every other session, through `session_version`.
- Cookies are HttpOnly and SameSite=Lax, and Secure when you set `SESSION_COOKIE_SECURE=true` behind HTTPS.
- Every form and every `fetch` that changes data must carry a CSRF token.
- Login, registration, forgot-password and resend are rate-limited.
- Messages never reveal whether an email has an account: "If an account exists, we've sent a link".
- Security headers are set: `X-Frame-Options`, `X-Content-Type-Options` and `Referrer-Policy`.
- An audit log records logins, invites and admin changes.

See `README.md` for environment variables, setup and test steps.


## Part C: email and mobile sign-in (added later)

### Why confirmation emails were not arriving
`.env` had no `SMTP_*` settings, so the mailer was in "console" mode: every email was printed in the server terminal and never sent. The sign-up page also ignored whether sending worked and always said "we've sent you a link". Now:
- `saas/mailer.py` has three modes: `smtp` (real sending), `console` (development only, and the page says so), `off` (production without SMTP: email sign-up is refused with a clear message instead of a link that never arrives).
- A failed send is shown to the user with a "send again" button and logged with the reason (wrong Gmail password vs. unverified sender, for example).
- `flask --app app send-test-email <address>` checks the settings.

### Mobile numbers
- `users.phone` (E.164, unique) and `users.phone_verified_at` were added; `users.email` became optional. Migration `73e79d1cb405` only adds columns, so existing accounts are unchanged.
- SMS codes use **Twilio Verify** (`saas/sms.py`, plain HTTPS via `requests`). Twilio creates, sends, expires (10 minutes) and checks the code; the app never sees or stores it, so nothing can be faked. A number is marked verified only when Twilio answers `approved`.
- Sign-up keeps the pending details in the signed session until the code is approved; no account exists before that.
- Limits: 3 codes per number per 10 minutes and 8 a day, 10 per network per hour, 30-second wait before "send again", 5 wrong codes per sent code, 30 code checks per network per hour.
- Login by mobile is mobile + password. Forgot-password by mobile sends a code, then sets the new password and signs out other devices. Unknown numbers get the same reply and no SMS.
- Mobile sign-up joins through the college join code or sign-up link (invitations stay email-based), always as a teacher.
