# Architecture and repository layout

## Phase 0 runtime

```mermaid
flowchart LR
    browser[Browser on the host] --> web[Next.js on loopback port 3000]
    web -->|POST /api/chat on the private network| api[FastAPI]
    api --> sample[Bundled OWASP sample]
    api --> log[Structured events on stdout]
```

The browser uses a same-origin API route. Next.js forwards that one operation to FastAPI and returns its generated request ID. FastAPI listens only on the Compose application network. The Docker image contains a curated dependency set and an offline knowledge preview with one supported topic. The preview uses fixed text and the bundled source. The earlier provider-backed RAG and detection features await migration.

| Path | Ownership |
| --- | --- |
| `backend/app/foundation.py` | Active ASGI entry point, readiness and preview contract |
| `backend/app/observability.py` | Active API log formatting |
| `backend/tests/` | Offline API contract and privacy tests |
| `frontend/app/`, `frontend/components/` | Next.js routes, server-side chat integration and UI |
| `compose.yaml`, `infra/` | Runtime topology, container recipes and live verification |
| `backend/app/main.py`, other prototype modules, `frontend/legacy/` | Source references for incremental migration |
| `cicflowmeter/`, capture and dataset files | Existing research assets awaiting provenance and portability checks |
| `docs/`, `memory/` | Architecture, operational knowledge and revision history |

## Current service extensions

The Compose stack adds a bounded SQLite job and artifact store on a named volume, passive classic PCAP analysis, local knowledge retrieval and imported SARIF review. The [production runbook](../runbooks/production.md) covers the single-host overlay and recovery.

## Target boundaries

The API owns validation, authorization, stable response contracts and job submission. Workers own long-running, bounded processing, including flow extraction, inference, corpus ingestion and report generation. Persistent job and artifact stores hold status and evidence by owner. Provider adapters own timeouts, dependency health and version IDs for model, embeddings and generation. Next.js owns interactions and presentation. Storage, hosting, identity and provider choices remain in the [decision log](../decisions/open-decisions.md) until their phases resolve them.

See [data contracts](data-contracts.md) for present and proposed interfaces and the [API migration inventory](api-migration.md) for consumers and transition plans.
