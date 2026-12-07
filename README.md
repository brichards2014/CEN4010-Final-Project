# Excess-Hours Appeal Briefing

A bounded prototype for CEN 4010 (Principles of Software Engineering). It helps a university office review excess-hours surcharge appeals (Fla. Stat. 1009.286) by turning a student's submission into a cited case brief. People review, map and decide. The software never recommends or decides an outcome.

- Repository: https://github.com/brichards2014/CEN4010-Final-Project
- Live demonstration: 

https://github.com/user-attachments/assets/9e64ecbc-a349-4616-98a0-81482a974d28


https://github.com/user-attachments/assets/6f7c34c8-16b7-43bf-8cfe-ab021f4060c9


https://github.com/user-attachments/assets/bdacf36d-be84-4718-8515-f16d9b75f420



https://github.com/user-attachments/assets/0e637554-2f5f-4e22-89db-c07fee345c8f



https://github.com/user-attachments/assets/d386e7b6-1f6c-40e7-bb0c-80717e1b66ce





All data in this repository is synthetic. The policy text in `knowledge_base.json` is a labeled placeholder. See [Limitations](docs/limitations.md).

## The problem

The FAU excess-hours appeal form has 8 fixed categories and no path for any other circumstance. This includes a registrar coding or calculation error. The Registrar's office confirmed the form is the only way to appeal. This prototype adds that path and keeps people in control of every decision.

## What it does

- A student picks one of the 8 listed categories or "other" and describes the circumstance. Attachments are optional.
- A listed category follows the existing Registrar process. The prototype records it and takes no further action.
- An "other" appeal is flagged as an exception and queued for a reviewer with a 5 business day target and an on-track, at-risk or overdue flag. It is never denied automatically.
- A student who alleges a calculation or coding error is routed to a records reviewer, who can look up the (synthetic) academic record.
- An extractor proposes facts and statute passages. A rules extractor works offline. An optional LLM extractor is used when an API key is set. Every item is labeled as an automated candidate.
- A Citation Check withholds and logs any item whose quote is not found in its source.
- A reviewer accepts, edits or rejects each item and personally enters the statutory basis and rationale.
- A fixed template builds the brief from accepted items only.
- A second person, the decision maker, sees only the brief and records the decision.
- If extraction fails or is turned off, the case still reaches the reviewer with the raw description and attachments.
- Every step is written to an append-only audit log. The registrar report separates listed-category and exception volume and shows the acceptance rate of extracted facts.

## Architecture

```
Student form -> Intake -> Case Status Tracker --listed category--> Existing process
                              |
                              +--other / calc error--> Extractor (rules or LLM) -> Citation Check
                                                                                       |
Knowledge store (statute and category passages) ------------------------------------> Reviewer workbench
                                                                                       |
Academic record (synthetic) -> Records reviewer lookup ------------------------------> Brief template
                                                                                       |
                                                                  Decision maker (brief only) -> Student notice
```

Code layout:

| Path | Purpose |
|---|---|
| `src/appeals/service.py` | Case rules, states, role checks |
| `src/appeals/extraction/` | Rules extractor, LLM extractor, passage retrieval |
| `src/appeals/citation.py` | Citation Check |
| `src/appeals/brief.py` | Brief template |
| `src/appeals/api.py` | HTTP API and static UI |
| `src/appeals/knowledge_base.json` | 8 categories and statute and policy passages (placeholder text) |
| `tests/` | 80 automated tests |
| `docs/` | Traceability, design changes, limitations, AI assistance log |

## Prerequisites

- Python 3.11 or newer
- No other services. SQLite is built in.

## Setup

```
git clone https://github.com/brichards2014/CEN4010-Final-Project.git
cd CEN4010-Final-Project
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
pip install -e .
```

## Configuration

Copy `.env.example` and export the variables you need. All are optional.

| Variable | Default | Meaning |
|---|---|---|
| `APPEALS_DB_PATH` | `appeals.db` | SQLite file |
| `APPEALS_SLA_BUSINESS_DAYS` | `5` | Review target |
| `APPEALS_AT_RISK_DAYS` | `2` | At-risk window before the due date |
| `APPEALS_CONTACT_ROLE` | placeholder role | Named contact shown to students |
| `APPEALS_EXTRACTION_ENABLED` | `1` | `0` turns extraction off (raw material path) |
| `APPEALS_DEMO_MODE` | `0` | `1` seeds synthetic users and shows demo logins |
| `ANTHROPIC_API_KEY` | unset | Enables the LLM extractor. Never commit this. |

## Run

```
python -m appeals --demo
```

Open http://127.0.0.1:8000 and sign in as each demo role from the drop-down.

Without a browser, run the scripted walkthrough:

```
python scripts/demo_walkthrough.py
```

## Test

```
python -m pytest -q
```

Tests cover normal paths, exception paths (bad input, wrong role, wrong state) and failure paths (extractor outage, fabricated quotes, unreadable files). No network access is needed.

## Data guidance

- Use synthetic data only. Do not commit student records, real documents or keys.
- Sample appeals are in [`data/sample/`](data/sample/README.md). Each file lists its expected result, and a test checks it.
- Demo tokens exist only when `APPEALS_DEMO_MODE=1`.
- The database file is git-ignored.

## Limitations

Summary: placeholder policy text, demo authentication, no PDF or image reading, no encryption at rest, single-process SQLite. Full list in [docs/limitations.md](docs/limitations.md).

## Project documents

- [Traceability matrix](docs/traceability.md)
- [Design changes from Assignment 2](docs/design-changes.md)
- [AI assistance log](docs/ai-assistance.md)
- [Validation results](docs/validation.md)
- [Demo script](docs/demo-script.md)

## License

MIT. See [LICENSE](LICENSE).
