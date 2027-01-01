# ADR 0001 — Root Compose and a credential-free baseline

**Accepted 2026-12-03**

The existing backend-only Compose file depended on a prebuilt app image. The local setup coupled API startup to browser tools, provider keys and model initialization.

Build Next.js and FastAPI from this checkout using pinned Linux bases. Put Dockerfiles under `infra/docker/` and use root `compose.yaml` for service wiring. Keep the backend on an internal network and use a server-side Next.js route for phase-ready API calls. The baseline answers one topic using the existing local corpus. The two prior functional pages and original backend recipe are retained as migration references.

Keeping the previous container recipe would retain machine-specific and provider dependencies. A full rewrite would change the API, models and UI before their behavior had regression coverage. Incremental migration lets each system ship behind an explicit contract. In the interim the dashboard exposes phase status for IDS and findings.

The startup dependency uses [Compose health checks](https://docs.docker.com/compose/how-tos/startup-order/). Packaging uses [Compose build contexts](https://docs.docker.com/reference/compose-file/build/) and a [supported Next.js release line](https://nextjs.org/support-policy).
