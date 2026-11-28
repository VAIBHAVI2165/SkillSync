# SkillSync – Smart Freelance Marketplace
FastAPI + PostgreSQL + SQLAlchemy + Alembic + vanilla JS frontend (served by FastAPI).
## Setup
1. Create DB: `CREATE USER skillsync WITH PASSWORD '...'; CREATE DATABASE skillsync OWNER skillsync;`
2. `cp .env.example .env` and set `DATABASE_URL` and `JWT_SECRET` (`python -c "import secrets;print(secrets.token_hex(32))"`).
3. `pip install -r requirements.txt && alembic upgrade head && python seed.py`
4. `uvicorn app.main:app` then open http://localhost:8000 (API docs at /docs).
Demo logins (password `Password123!`): client1@skillsync.io, freelancer1@skillsync.io; admin: admin@skillsync.io / `Admin#12345`.
Tests: `pytest tests` (uses the configured database and creates throwaway users).
## Matching
`match_score(freelancer, project)` (SQL function) = matched required skills / required skills x 100.
## Known limits
No real payment gateway (payments are recorded manually); no edit/delete project UI; no pagination; frontend not browser-tested beyond API and syntax checks.
