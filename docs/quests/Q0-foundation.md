# Q0 · Foundation

- **status:** open
- **goal:** the compose stack runs (postgres + pgvector, redis, api, ai, web) and a fresh session can
  pick up work without re-researching anything.

## Tasks

| ID | Task | Status | Depends |
|---|---|---|---|
| T-001 | Version lock + environment proof | ready | none |
| T-002 | Repo skeleton + Docker Compose (5 services healthy) | ready | T-001 |
| T-003 | API skeleton: FastAPI app, health, SQLAlchemy, Alembic | ready | T-002 |
| T-004 | AI skeleton: FastAPI app, health, provider registry stub | ready | T-002 |
| T-005 | Web scaffold (T3-style) + typed API client + proxy | ready | T-002 |
| T-006 | Docs set + AGENTS.md contract | done | none |

## Acceptance

- `docker compose up -d` → `docker compose ps` shows postgres, redis, api, ai and web healthy.
- `curl http://localhost:8000/api/v1/health` → `{"status":"ok","db":"ok","redis":"ok"}`
- `curl http://localhost:8001/health` → `{"status":"ok"}`
- `http://localhost:3000` serves the app shell and shows the API's health from the API.
- `docker compose exec api alembic upgrade head` applies the initial migration, and
  `alembic current` reports it.
- A fresh session can read `AGENTS.md` + `docs/tasks/README.md` and start T-001 without asking a
  question.

## Notes

- **T-006 is done and verified** — the doc set and the contract were written during planning; the
  manager verified them against the repo on 2026-11-06 and fixed the six defects that pass found
  (see the manager log in `docs/tasks/README.md`).
- The compose file exists but the three app images do not. **T-002** creates the skeletons that make
  it work; until then `docker compose up` fails on the missing build contexts. That is expected.
- `data/` holds the uploads, the artefacts and the logs. It is gitignored and disposable.
- Nothing in this quest calls a model provider. The provider keys are needed in Q2.
