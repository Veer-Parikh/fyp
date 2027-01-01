# Phase 6 implementation plan — Production operations

**Depends on** Phases 1–5. **Requirements** N1–N3.

**Verified increment** The [single-host overlays](../../runbooks/production.md) passed trusted HTTPS, gated enrollment, a bounded concurrent load sample, online backup and restoration into a new volume. Private job metrics are available. See the [rehearsal audit](../../audits/2026-12-04-release-rehearsal.md) for target-environment checks.

- [ ] Select the hosting topology and operational targets. Document identity, traffic, latency, data residency and retention assumptions. Produce a staging configuration with managed secrets and network boundaries.
- [ ] Add image and dependency provenance, vulnerability gates, CI test matrices and staged release approval. Tag release artifacts and document which schema versions each release supports.
- [ ] Add service metrics, job latency, error rates, queue depth and provider readiness. Test alerts against controlled failures and publish operational thresholds.
- [ ] Exercise authentication, load budgets, retention and backup restoration with synthetic evidence. Verify rollout and rollback across migrations before exposing the service.
- [ ] Produce final readiness and recovery runbooks with a named owner and dated staging evidence.

**Exit criteria** Staging passes deployment, rollback, load and restore drills. Security and privacy obligations have owners and evidence. The release audit records residual issues and shipping criteria.
