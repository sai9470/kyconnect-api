# KyConnect API

FastAPI backend for KyConnect (layers: `api` → `application` → `infrastructure`).

## Features

- JWT auth (register / login / forgot-password / LinkedIn stub)
- Role memberships with **RBAC** on employer, HM, client, and admin routes
- Candidates, jobs, submittals, network, saved items, chats, notifications
- Documents (S3 stub), assessments, timesheets
- Employer approvals / clients / team / Stripe checkout stub
- HM shortlists & scorecards · End Client reqs/vendors · Platform trust/IDV/disputes
- Integration ports: email, LinkedIn, S3, Stripe, IDV, realtime (stubbed)

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- OpenAPI docs: http://localhost:8000/docs  
- Health: http://localhost:8000/api/v1/health  

## Demo users

Password for all: `Password123!`

| Email | Role |
|-------|------|
| recruiter@kyconnect.demo | Recruiter |
| bench@kyconnect.demo | Bench Sales |
| seeker@kyconnect.demo | Job Seeker |
| employer@kyconnect.demo | Employer Admin |
| hm@kyconnect.demo | Hiring Manager |
| client@kyconnect.demo | End Client |
| admin@kyconnect.demo | Platform Admin |

## Tests

```bash
pytest -q
```

Coverage includes auth, RBAC denials, marketplace, workspace, network/saved, employer/client/admin endpoints.

## Config

Copy `env.example`. Default DB is SQLite `./kyconnect.db`.  
Set `DATABASE_URL=postgresql+psycopg2://...` for Postgres.

## Related

| Package | Port |
|---------|------|
| [Kyconnect](https://github.com/sai9470/Kyconnect) frontend | 3000 |
| [kyconnect-mocks](https://github.com/sai9470/kyconnect-mocks) | 8090 |
| [kyconnect-test-console](https://github.com/sai9470/kyconnect-test-console) | 3200 |
