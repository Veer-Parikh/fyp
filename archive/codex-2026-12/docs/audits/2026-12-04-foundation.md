# Baseline audit and Phase 0 verification — 2026-12-04 IST

## Scope

Inspected the original project layout, its FastAPI and Next.js entry points, Docker settings, provider dependencies and Tremor's documentation conventions. Verified the new Linux containers on Docker Desktop for Windows with Docker Engine 29.9.3 and Compose 5.7.0.

## Baseline findings

| Finding | Phase 0 treatment and remaining work |
| --- | --- |
| Prior Docker setup pulled a prebuilt backend and published a scanner with access controls disabled. | Source-built images run as non-root. The frontend binds to loopback and the API port stays private. Active scanning is outside this runtime. |
| Legacy startup depended on cloud configuration and embedding initialization. Browser requests assumed the API ran on laptop port 9000. | The offline access-control preview uses only the bundled corpus. Browser traffic reaches it through a same-origin route. Phase 3 owns provider migration and evaluation. |
| The prototype printed a provider key and chat history was process-wide. | Removed the direct key print. The preview is stateless server-side. If the old code ran with a real key, review historical logs and rotate the affected key. Phase 3 owns user-scoped conversations. |
| IDS preprocessing, prediction and explanations were tightly coupled to platform assumptions and a remote model. | Phase 2 will establish extraction portability, feature parity, model provenance and truthful degraded states. |
| A capture dataset, packet files, native binaries and local logs were colocated with source. | Existing assets stay available locally for provenance assessment. Captures, CSVs and tool assets are excluded from container contexts. Establish rights and retain only cleared fixtures for CI. |
| The folder had no Git checkout, automated test gate or shared onboarding source. | Added Docker test images, a GitHub Actions workflow and Tremor-style docs and memory. Commands were run locally. GitHub-hosted execution awaits a repository checkout. |

## Verification

| Check | Result |
| --- | --- |
| Root and compatibility Compose validation | Passed. |
| Source builds | Passed for backend, frontend, API test and smoke images. The production Next.js build compiled and type-checked with TypeScript errors enabled. |
| API contract tests | 5 passed in the isolated Linux test container. Validated health, matched and unmatched answers, bounded errors, exclusion of raw request data and absent legacy scan routes. |
| Live Compose and host smoke | All three UI routes served successfully. Chat returned source details and a request ID on matched input, abstained on unsupported input, and returned bounded validation errors. Both containers were healthy and non-root. Only UI port 3000 was published, on loopback. |
| Fresh boot and degraded response | A separate Compose project booted with a loopback port override and no `.env`. After its backend stopped, chat returned a bounded `502` error. The temporary project was removed. |
| Package checks | `pip check` passed in the API image. `npm audit --omit=dev --audit-level=high` reported zero advisories for the frontend lockfile at check time. |
| Browser interaction | Headless Chrome passed at 390 px and 1280 px. Verified keyboard submission, source display, abstention, clearing, Escape dismissal, focus restoration and Findings navigation. The first run found a drawer visibility issue. The rebuilt UI passed after the drawer was hidden on close and focus returned to its toggle. |

## Remaining release work

The verified stack is a local foundation. Identity, durability, capture and model processing, provider-backed RAG, findings imports and production controls are tracked in the [roadmap](../plans/README.md). The original backend and UI references are available for migration. Phase 1 starts from the [API inventory](../architecture/api-migration.md) and [open architecture decisions](../decisions/open-decisions.md).
