# Phase 0 implementation plan — Docker foundation

**Goal**  Start a usable local stack from this folder with Docker as the only host runtime requirement.

**Architecture**  Next.js serves the dashboard and a same-origin chat route. FastAPI serves health and a small offline knowledge preview on the Compose network. The legacy backend remains available as migration source.

**Stack**  Docker Compose, Node.js 24, npm, Python 3.12 and FastAPI.

- [x] Record repository ownership, runtime boundaries, a baseline audit and the roadmap.
- [x] Add an offline API contract with liveness, readiness and a grounded access-control response. Validate request bodies and return a clear reply outside the bundled topic.
- [x] Log bounded JSON events to stdout with generated request IDs. Test that logs exclude input, query strings and unknown path segments.
- [x] Build both services from repository source, run both images as non-root, and bind the frontend to loopback. Keep the API private to Compose.
- [x] Wire the browser to the same-origin chat route. Show phase status on the IDS and findings pages.
- [x] Add deterministic API contract tests, a production frontend build check and a live Compose smoke test. Use the same commands in CI.
- [x] Record verification results and outstanding work in the audit and current state.

## Exit criteria

From the project root, `docker compose up --build --wait` starts the services with no `.env` file or cloud keys. `docker compose --profile test run --rm api-test` passes. `docker compose --profile test run --rm smoke` checks the UI pages, matched and unmatched chat requests and request ID forwarding through Next.js, plus the absence of an active scan route in the public app.

**Completed 2026-12-04 IST.** See the [verification audit](../../audits/2026-12-04-foundation.md).
