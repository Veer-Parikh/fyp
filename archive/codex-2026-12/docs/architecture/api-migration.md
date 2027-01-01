# API migration inventory

This inventory records contracts found in source. The Phase 0 contracts are verified in Compose. Prototype contracts describe what the source expects and have no live compatibility guarantee.

## Active Compose contracts

| Endpoint | Consumer | Disposition |
| --- | --- | --- |
| `GET /health/live` | API operations | Preserve process health when adding dependencies. |
| `GET /health/ready` | Compose | Preserve the status contract. Future readiness checks must distinguish required dependencies from optional features. |
| `POST /api/chat` | Next.js server route and assistant | Preserve `response`, `category`, `context_used` and `source` during the preview migration. Add structured citations in the Phase 3 contract. |
| `GET /`, `/ids`, `/security` on Next.js | Browser | Keep routes navigable as features replace the status pages. |

See [current data contracts](data-contracts.md) for the active request and response formats.

## Prototype migration

| Operation | Existing caller and contract | Owner and disposition |
| --- | --- | --- |
| `GET /` on FastAPI | Old runbook. Returns a running status and version. | Phase 1 keeps operational health on the two dedicated routes. |
| `POST /ids/pcap` | Archived IDS page sends multipart `file`. It reads `flows_processed`, `predictions` and `xai`. | Phases 1–2 migrate to an upload and job lifecycle. The results contract should preserve those three concepts and define pagination or artifact access for full results. |
| `POST /ids/gemini-soc` | Archived IDS page sends JSON `xai` and `predictions`. The implementation uses `xai` and returns `soc_analysis`, `threat_score` and `severity`. | Phase 2 designs optional summaries from stored IDS evidence and distinguishes unavailable provider output from a real score. |
| `POST /api/chat` | Original assistant sends JSON `message`. Prototype returns `response`, `category` and `context_used`. | Phase 3 replaces the provider path after adding source citations, conversation isolation and quality checks. |
| Findings and report generation | Archived findings page consumes result metadata, graph output and downloadable reports. | Phase 4 migrates defensive triage and reporting to supplied evidence, with stable artifact references. Legacy scan and attack-path routes are excluded from the runtime. |
| Provider credential test | Prototype diagnostic route. No active UI consumer. | Phase 1 keeps provider health checks internal and returns only bounded status codes or labels. |

Source references are the [prototype FastAPI module](../../backend/app/main.py), [chat router](../../backend/app/chat_router.py) and [archived pages](../../frontend/legacy/). Phases 1–4 own schema and contract tests for their replacement APIs.
