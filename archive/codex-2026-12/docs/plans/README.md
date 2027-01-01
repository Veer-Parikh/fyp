# Revamp roadmap

Each phase delivers a testable increment. Keep phase checklists current and record the verification evidence in a dated audit. Resolve design choices before adding dependencies or moving user data.

| Phase | Implementation plan | Outcome |
| --- | --- | --- |
| 0 | [Docker foundation](phases/phase-0-foundation.md) | Source-built local stack, cross-agent docs, logging and tests |
| 1 | [Backend and jobs](phases/phase-1-backend-jobs.md) | Stable API contracts, durable jobs and artifact ownership |
| 2 | [IDS, data and XAI](phases/phase-2-ids-pipeline.md) | Reproducible capture-to-prediction workflow with verifiable explanations |
| 3 | [RAG knowledge pipeline](phases/phase-3-rag.md) | Versioned ingestion, retrieval, citations and quality evaluation |
| 4 | [Findings and remediation](phases/phase-4-findings.md) | Imported findings, review, evidence and reports |
| 5 | [Dashboard and user workflows](phases/phase-5-dashboard.md) | Consistent workflows backed by tested API contracts |
| 6 | [Production operations](phases/phase-6-production.md) | Staged deployment, observability, release gates and recovery |

Current implementation and remaining exit criteria are recorded in the [single-host release audit](../audits/2026-12-04-single-host-release.md). Open work and handoff live in [current state](../../memory/CURRENT_STATE.md).
