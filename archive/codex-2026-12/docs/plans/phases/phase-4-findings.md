# Phase 4 implementation plan — Findings and remediation

The [import runbook](../../runbooks/import-analysis.md) covers SARIF, Nmap, ZAP and saved combined results from the earlier app.

**Depends on** Phase 1. **Requirements** F5, N1, N2.

- [x] Support SARIF 2.1.0 and verify representative defensive fixtures.
- [x] Normalize bounded findings, record the input digest and deduplicate repeated browser imports with a content-based idempotency key.
- [x] Add owner-scoped triage, optional verification notes and recorded state transitions.
- [x] Export the current review snapshot as downloadable JSON and verify the export in a browser.

**Exit criteria** An approved sample imports twice without duplicate findings. A reviewer can triage and export the same versioned evidence. Access controls and parser limits pass tests. This workflow consumes supplied findings and remediation evidence.
