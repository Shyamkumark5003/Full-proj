# HR Policy and Leave Assistant

A self-service assistant for HR. Employees and managers ask policy questions and get an answer with the
exact clause it came from. Employees can also request leave in plain language. Nothing is submitted until
the right manager approves it, and every decision is recorded.

Built for the Field Ready Week 4 capstone. The company, policies and employees are synthetic
(Northwind Technologies is fictional).

## What it does

| User | Can do |
| --- | --- |
| Employee | Ask policy questions (employee policies only), check leave balance, request leave, see the outcome and the manager's reason, read notifications |
| Manager | Everything an employee can do, plus manager-only policies, and approve or reject leave of direct reports (a reason is required to reject) |
| HR admin | Manager-level policy access, and the decision log (audit trail) |

What it guarantees:

- **No leakage across roles.** A manager-only document is filtered out inside the database query, before the model sees anything.
- **Cited answers or an honest "not found".** Every answer names the policy, version and section. If the policies do not answer, it says so.
- **A human approves.** A leave request stays `pending` until the assigned manager decides. The assistant has no approve tool.
- **A full trail.** Creation, approval, rejection and refused attempts are written to the audit log by a database trigger.

## Architecture

![Architecture](docs/architecture.svg)

Source of the diagram: `docs/architecture.dot`. Redraw it with `dot -Tsvg docs/architecture.dot -o docs/architecture.svg`
(needs Graphviz).

### Which parts are LLM calls and which are plain code

| Step | LLM? |
| --- | --- |
| Who is calling, and their role | No. Read from the HR record, never from the request |
| Which policy chunks a role may read | No. SQL filter `access_level = ANY(...)` |
| Embedding the question | No generative model. A small local embedding model |
| Writing the answer from the allowed chunks | **Yes (call 1)**, JSON output |
| Checking the JSON, retrying once, checking citations | No |
| Understanding a leave request in plain words | **Yes (call 2)**, tool calling, with a calendar in the prompt |
| Policy rules and balance (notice, limits, probation) | No |
| Saving the request as pending | No. Only after the same dates were checked and shown in an earlier message |
| Approving or rejecting | No. A person, through the API |
| Notifying the manager, writing audit entries | No. n8n workflow and a database trigger |

### Where permissions are enforced

1. **Identity** (`app/api/deps.py`): the role comes from the HR record. A request cannot choose its own role.
2. **Retrieval** (`app/rag/retrieval.py`): the role's allowed access levels are part of the SQL query.
3. **API**: pending list, audit log and mock HR data check the role. Employees get 403.
4. **Approvals** (`app/leave/approvals.py`): only the assigned manager, once, with the row locked. Wrong attempts are refused and logged.
5. **Internal endpoints** (used by n8n): need a separate key, and can only write workflow actions to the audit log.

### Leave request flow

```mermaid
sequenceDiagram
    actor E as Employee
    participant UI as Web UI
    participant API as FastAPI
    participant L as LLM (leave agent)
    participant DB as PostgreSQL
    participant N as n8n
    actor M as Manager
    E->>UI: "3 days casual leave next week"
    UI->>API: POST /api/leave/chat
    API->>L: messages + tools + calendar
    L->>API: check_leave_request(casual, dates)
    API->>DB: balance and overlaps (nothing saved)
    API-->>L: summary with weekday names
    L-->>E: "Mon 7 Dec to Wed 9 Dec, 3 working days. Confirm?"
    E->>UI: "yes"
    L->>API: create_leave_request (allowed only after the earlier check)
    API->>DB: INSERT status = pending (trigger writes audit)
    API-)N: event: pending
    N->>API: notify manager + audit entry
    M->>UI: reject with a reason
    UI->>API: POST /api/approvals/{id}/decision
    API->>DB: UPDATE status = rejected (row lock, trigger writes audit)
    API-)N: event: decided
    N->>API: notify employee + audit entry
```

## Run it

You need Docker with Compose v2 (on Windows, use WSL) and an API key for an OpenAI-compatible LLM
(Groq is the default in `.env.example`).

### Option A: everything in Docker (clean clone)

```bash
git clone <repository-url> hr-policy-assistant
cd hr-policy-assistant
cp .env.example .env          # then open .env and set LLM_API_KEY
docker compose up -d --build
docker compose logs -f app    # wait for "Application startup complete"
```

Open http://localhost:8010 and pick a user in the top bar.

The first start downloads the embedding model (about 70 MB) and loads the 14 policies (82 chunks).
Later starts reuse them.

Ports: app 8010, database 5434, n8n 5679 (only with the workflow profile).

### Option B: run the app on your machine

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env          # then set LLM_API_KEY
docker compose up -d db       # database only
python scripts/prepare_database.py
uvicorn app.main:app --host 127.0.0.1 --port 8010
```

### n8n workflow (notify the manager, write the decision to the audit log)

The service works without n8n. With n8n, a manager gets a notification when a request is created, and the
employee gets one when it is decided. Both are also written to the audit log.

1. Create two secrets and put them in `.env` in place of the placeholders:

   ```bash
   python3 - << 'PY'
   import secrets
   print("N8N_WEBHOOK_SECRET=" + secrets.token_urlsafe(24))
   print("INTERNAL_API_KEY=" + secrets.token_urlsafe(24))
   PY
   ```

2. Start n8n with the compose profile: `docker compose --profile workflow up -d`, then open http://localhost:5679.
   (If you already run n8n yourself, set `DOCKER_N8N_BASE_URL=http://host.docker.internal:5679` in `.env`
   and import `n8n/hr_leave_workflow.local-dev.json` instead. If you run the app on your machine, use that file too.)
3. In n8n, create two **Header Auth** credentials:
   - `HR webhook secret`: header `X-Webhook-Secret`, value = `N8N_WEBHOOK_SECRET`
   - `HR internal key`: header `X-Internal-Key`, value = `INTERNAL_API_KEY`
4. Import `n8n/hr_leave_workflow.json`. Select `HR webhook secret` on the two webhook nodes and
   `HR internal key` on the four HTTP nodes. Switch the workflow to **Active**.
5. Restart the app so it reads the new `.env`: `docker compose up -d app`.

If n8n is down, leave requests still work. The notification is skipped and a warning is logged.

## Try it

Reset to a clean state first: `./scripts/reset_demo.sh`

| Who (user switcher) | Do this | You should see |
| --- | --- | --- |
| Karthik (E004, employee) | Policy questions: "How many days' notice do I need for earned leave?" | Correct answer with `Leave Policy v3, Section 4` |
| Karthik | "What are the stages of disciplinary action?" | Not found (the guide is manager-only) |
| Vikram (E002, manager) | Same question | Answer from `Disciplinary Procedure Guide v3` |
| Karthik | Leave assistant: "I need casual leave from Monday to Wednesday next week, family function" | A summary with weekdays and a request to confirm. After "yes": pending |
| Vikram | Notifications, then Approvals: reject with a reason | Request rejected |
| Karthik | My requests, Notifications | Rejected, with the manager's reason |
| Asha (E001, HR admin) | Audit log | Created, manager notified, rejected, decision logged |
| Imran (E020, on probation) | Leave assistant: earned leave | Refused: earned leave is not available during probation |

## Tests, lint and the golden set

```bash
pip install -r requirements-dev.txt
docker compose up -d db && python scripts/prepare_database.py   # the integration tests need the database
pytest -q
ruff check .
python scripts/run_eval.py                    # full golden set, calls the LLM
python scripts/run_eval.py --retrieval-only   # retrieval only, no LLM
```

- Tests that need the database or the LLM skip themselves when it is not available. The LLM and n8n are replaced by fakes in the unit tests.
- The golden set is `eval/golden_set.json`: 23 cases, including 5 negative cases where an employee asks for manager-only content and must be refused.
- Results are written to `eval/results/full.md` and `full.json`. A test checks that the golden set itself is sound (expected sections exist and contain the expected facts).
- Logs are JSON, one object per line.

## Project layout

```
app/
  main.py                  FastAPI app, security headers, request log
  config.py                settings from the environment
  api/                     routes, user dependency, request schemas, n8n callback routes
  agent/                   policy answers (LLM call 1), leave agent (LLM call 2), output validation
  rag/                     chunking, embeddings, access rules, retrieval
  leave/                   leave rules, requests, approvals, decision rules
  hr_api/                  mock HR system (reads data/seed/employees.json)
  audit.py, notify.py, notifications.py, evaluation.py, logging_config.py
  static/                  web UI (HTML, CSS, JS)
data/policies/             14 synthetic policies (4 manager-only)
data/seed/employees.json   20 employees with managers and leave balances
eval/                      golden set and results
n8n/                       workflow exports
scripts/                   database setup, ingest, command line tools, evaluation
sql/schema.sql             tables, audit trigger
tests/                     pytest
docs/                      architecture diagram, AI-use log
```

## API

| Method and path | Who |
| --- | --- |
| `GET /healthz`, `GET /api/users` | anyone (the user list has names and roles only) |
| `GET /api/me`, `POST /api/ask`, `POST /api/leave/chat`, `POST /api/leave/chat/reset` | signed-in user |
| `GET /api/leave/balance`, `GET /api/leave/requests` | signed-in user, own data only |
| `GET /api/notifications`, `POST /api/notifications/read` | signed-in user, own data only |
| `GET /api/approvals/pending` | manager, HR admin |
| `POST /api/approvals/{id}/decision` | any signed-in user may try; only the assigned manager succeeds |
| `GET /api/audit` | HR admin |
| `GET /mock-hr/employees` | HR admin |
| `GET /mock-hr/employees/{id}`, `/leave-balance` | the person, their manager, HR admin |
| `POST /internal/notifications`, `POST /internal/audit` | n8n only (internal key) |

Signed-in means the `X-User-Id` header carries an employee id from the mock HR data.

## Configuration

All settings are in `.env` (see `.env.example`).

| Setting | Meaning |
| --- | --- |
| `POSTGRES_PASSWORD`, `DATABASE_URL` | database access |
| `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL` | any OpenAI-compatible provider |
| `RETRIEVAL_TOP_K` | policy chunks sent to the model per question (default 6) |
| `QUERY_PREFIX` | optional text put before each question when it is embedded |
| `MIN_RETRIEVAL_SCORE` | drop weak matches (default 0, off) |
| `N8N_BASE_URL`, `DOCKER_N8N_BASE_URL` | where the service reaches n8n (on your machine, in Docker) |
| `N8N_WEBHOOK_SECRET` | secret the service sends to n8n |
| `INTERNAL_API_KEY` | key n8n must send back to the internal endpoints |

No secrets are committed. `.env` is ignored by git and a test checks that `.env.example` holds placeholders only.

## Known limitations and next steps

- **Sign-in is a demo.** The user switcher sends an employee id. A real deployment needs SSO or JWT. The rest of the access control already reads the role from the HR record.
- **Chat history is in memory** on one server process. It is lost on restart.
- **n8n events are best effort** (3 second timeout, no retry). A production version needs an outbox table and retries.
- **Working days** are Monday to Friday. There is no public holiday calendar.
- **The HR admin cannot upload or retire policies** in the UI. Policies are loaded from files by `scripts/ingest.py`. The decision log is available.
- The leave agent can still misread a date. This is why the request is checked first, shown with weekday names, and confirmed in a later message before it is saved.
- The golden set is small (23 cases). Search is vector only, with no keyword search or reranking.
- No rate limiting on the API.

## AI use

AI assistance (level L2) was used and is logged in `docs/ai-use-log.md`.
