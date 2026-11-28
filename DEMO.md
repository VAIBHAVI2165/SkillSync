# SkillSync – Setup & Demo Script

## A. One-time setup (VS Code terminal, Windows PowerShell)
Prereqs: Python 3.11 or 3.12, PostgreSQL 14+ (with pgAdmin).
1. Open pgAdmin > Query Tool (as postgres) > paste/run `setup.sql`.
2. In VS Code: File > Open Folder > `skillsync`. Open terminal (Ctrl+`).
3. `python -m venv venv` then `venv\Scripts\activate`   (Mac/Linux: `source venv/bin/activate`)
4. `pip install -r requirements.txt`
5. `copy .env.example .env`  (Mac/Linux: `cp`) then edit `.env`:
   DATABASE_URL=postgresql+psycopg2://skillsync:skillsync_dev_pw@localhost:5432/skillsync
   JWT_SECRET=<any long random string>
6. `alembic upgrade head`   (creates tables, function, view, triggers)
7. `python seed.py`         (demo users/projects)
8. `uvicorn app.main:app --reload`  -> open http://localhost:8000

Logins (password `Password123!`): client1@skillsync.io, freelancer1@skillsync.io. Admin: admin@skillsync.io / `Admin#12345`.

## B. Live demo script (~8 min)
1. **Architecture (30s)** – show folders: `app/` (FastAPI), `alembic/` (migrations), `frontend/` (HTML/CSS/JS), `tests/`.
2. **Database (1 min)** – pgAdmin: show 14 tables; open `alembic/versions/0001_init.py` and point to `match_score()` function, `freelancer_ratings` view, audit triggers.
3. **Landing page** – scroll through; featured projects come from PostgreSQL.
4. **Client** – log in as client1 > "My projects" > create a project (skills: `Python, PostgreSQL`) > "Recommended freelancers" shows match % (explain: matched skills / required skills).
   In pgAdmin run: `SELECT * FROM projects ORDER BY id DESC LIMIT 1;` – the new row is there.
5. **Freelancer** – log out, log in as freelancer1 > Browse (search "API", filter budget) > note Match % > Apply with a bid.
6. **Client again** – Proposals > Accept. Contracts: add milestone, mark complete, Pay, Complete contract, Review (5 stars).
   Show the project turned `in_progress` automatically (trigger).
7. **Freelancer** – Payments and Profile & reviews show the payment and rating.
8. **Admin** – log in as admin: stats, users (deactivate/activate), all contracts/payments, **Audit log** (filled by DB triggers: run `SELECT * FROM audit_log ORDER BY id DESC LIMIT 5;`).
9. **Tests (30s)** – `pytest tests` -> 1 passed (full client-freelancer workflow).
10. **Persistence** – stop server (Ctrl+C), restart, data is still there.

## C. Honest limitations to mention
No real payment gateway (payments are recorded manually); no project edit/delete UI; one end-to-end test; no pagination.
