# Phase 1 implementation plan — Backend and jobs

**Depends on** Phase 0. **Requirements** F2, N1, N2.

- [x] Inventory active and legacy API contracts. Record endpoint, request/response shape, consumer, migration owner and disposition in the [API migration inventory](../../architecture/api-migration.md).
- [x] Choose identity, job execution, database and artifact storage through [ADR 0004](../../decisions/0004-single-node-workspaces.md).
- [x] Separate route, persistence and worker responsibilities. Initialize dependencies in the API lifespan.
- [x] Add versioned job submission and status contracts, retry, idempotency and claim fencing.
- [x] Add owner-scoped artifacts, expiration and structured job events with sanitized failure codes.

**Exit criteria** A fixture job survives service restart and reaches a truthful terminal state. Retrying the same submission gives one logical job. Concurrent workers cannot finalize the same job twice. A second identity cannot read the first identity's jobs or artifacts. Compose smoke still passes.
