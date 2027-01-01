# Open decisions

| Decide by | Question | Evidence to collect |
| --- | --- | --- |
| Release | Does the target need centrally managed identity, multiple hosts or a different retention period? | Target operator roles and backup requirements. The initial design is in [ADR 0004](0004-single-node-workspaces.md). |
| Phase 2 | Which flow extractor, feature schema and inference artifact should be maintained? | Compatibility, provenance, Linux support and offline evaluation |
| Phase 3 | Which source corpus, vector index, embedding and generation providers should be maintained? | Rights, privacy, grounding quality, latency and cost |
| Phase 4 | Which existing findings exports should be accepted first? | Available defensive fixtures and reporting requirements |
| Phase 6 | Where will the service run and which service levels apply? | Hosting budget, traffic and data residency expectations |
