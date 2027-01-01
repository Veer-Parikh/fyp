# Phase 2 implementation plan — IDS, data and XAI

**Depends on** Phase 1. **Requirements** F3, N1, N2.

The [live analysis runbook](../../runbooks/live-capture.md) covers the verified passive metadata stream and its separate capture workflow.

**Verified increment** Bounded classic PCAP processing with versioned IPv4 and IPv6 TCP flow extraction and a transparent offline scoring baseline. The [evaluation guide](../../guides/evaluation.md) documents compatible manifests and the local dataset's schema mismatch. Model validation and legacy parity remain open.

- [ ] Catalog captures, the feature dataset, binaries and model artifacts. Record origin, rights, digest, platform, feature version and whether an artifact contains sensitive data. Select cleared or synthetic fixtures for CI.
- [ ] Define capture validation, job limits and a safe scratch lifecycle. Evaluate the vendored extractor against a reproducible Linux alternative using golden feature rows. Record the selected extractor and a schema version.
- [ ] Move feature cleanup and inference into worker stages. Pin feature order and types. Preserve model and preprocessing provenance with each result. Add provider timeouts and explicit unavailable states for missing predictions or explanations.
- [ ] Build a repeatable offline model evaluation command. Split by capture or collection time, compare to a simple baseline, and record class-wise detection, false positives, explainability checks and latency. Keep external SOC summaries optional and sanitized.
- [ ] Verify the upload-to-result flow through Compose on controlled fixtures. Report extraction limits, failures and timing without logging payload data.

**Exit criteria** A known benign fixture yields reproducible ordered features, a prediction and a versioned explanation. Invalid, oversized and interrupted inputs terminate cleanly. Model-service failure stays distinguishable from successful detection.
