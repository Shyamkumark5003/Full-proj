# AI-use log

AI level L2. Tool: Claude (chat). Every step below was read, run and tested by me. Claude could not run the
database, the LLM or n8n, so I ran those parts myself and recorded the result. I never pasted API keys into the chat.

| Step | What I asked for | What I used | What I checked and what I changed |
| --- | --- | --- | --- |
| 1. Project setup | Folder layout, `.gitignore`, seed script for 20 employees | The layout and `make_seed.py` | Copied the project into my WSL home. Seed data was regenerated later in step 5 |
| 2. Policies | 14 synthetic policies (10 employee, 4 manager-only) and a validator | The documents as generated | `validate_policies.py` printed 14 documents, 4 manager-only, all checks passed |
| 3. Search | Postgres with pgvector, chunking by section, local embeddings, role-filtered search | The code as generated | Ingest stored 82 chunks (59 employee, 23 manager). The pinned `fastembed` version did not install on my Python, so I switched to version ranges. Permission tests pass in pytest |
| 4. Answers with citations | LLM answer as JSON, one repair retry, citation check | The code as generated | Manual questions: 3 of 4 correct. A manager question on disciplinary stages cited Sections 4 and 5 instead of Section 3. I kept it as golden set case G13 and measured retrieval settings in step 9 |
| 5. Leave rules and agent | Leave rules from Leave Policy v3, pending requests, LLM tool calling | The code as generated | CLI scenarios matched the expected results. In a chat test the agent saved Friday to Sunday instead of Monday to Wednesday. I asked for a fix: calendar in the prompt, summary with weekday names, and a check-then-confirm step enforced in code |
| 6. Approvals | Approve and reject, reason required for reject, audit trail | The code as generated | Terminal scenario: wrong manager refused, reject without reason refused, second decision refused, days released after a reject |
| 7. API and UI | FastAPI routes, user switcher UI, mock HR API | The code as generated | `pytest` passed (106 tests). UI walkthrough: (write what you saw) |
| 8. n8n workflow | Workflow, internal endpoints, notifications tab | The code and a generated workflow file | (write: executions in n8n, notification badge, audit entries, n8n down test) |
| 9. Golden set | 23 cases, scoring, eval runner, JSON logging, ruff config | The code as generated | (write: test count, retrieval settings compared, full run result, ruff result, what failed and what I changed) |
| 10. Packaging | Docker Compose, README, architecture diagram, repo hygiene test | The files as generated | (write: clean clone test result) |

## Rules I followed

- I read the generated code before running it and kept the tests that prove the behaviour.
- Results are recorded from my own runs. Where Claude's own check was limited, the table says what I ran.
- Where my testing found a mistake (steps 3, 4 and 5), the mistake and the change are written down above.
