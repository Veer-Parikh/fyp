# Single-host release verification — 2026-12-04 IST

| Phase | Verified | Open scope |
| --- | --- | --- |
| 1 Backend | Versioned jobs, idempotency, expired-claim fencing, workspace isolation and successful artifact retrieval after a live backend restart. | Central identity and multiple hosts depend on the release environment. |
| 2 IDS | Linux processing of classic Ethernet PCAP with IPv4/TCP, golden feature values, bounded malformed input, explicit sample coverage and rules-based explanations. | Validate a maintained model against a cleared, labeled dataset. CICFlowMeter and DNN parity, IPv6 and PCAPNG remain open. |
| 3 Knowledge | Four versioned defensive references, deterministic ingestion, evidence-linked answers and abstention on a small labeled fixture set. | Evaluate a broader corpus, semantic retrieval and an optional generative provider before enabling any cloud-backed path. |
| 4 Findings | SARIF 2.1.0 import, stable deduplication, review transitions, mutation ownership and JSON export. | Additional import formats and production reporting requirements. |
| 5 Dashboard | Headless Chrome at 390 px and 1280 px completed capture upload, SARIF import and triage, evidence download and cited assistant queries. | Broader accessibility and end-user validation after rollout. |
| 6 Operations | Production overlay booted in a separate Compose project. Enrollment denial and success, Secure and HttpOnly cookie attributes, online backup and validation passed. A restored snapshot processed a fixture job in the Linux test suite. | Actual HTTPS ingress, host-specific load and monitoring, full target-host rollback drill and hosted CI. |

The Linux suite passed 13 tests. The full live Compose smoke passed through the Next.js bridge. The frontend production build type-checked, and its production dependency audit reported no advisories at check time.

The knowledge references were checked against OWASP's originals. [Broken Access Control](https://top10.owasp.org/2021/A01_2021-Broken_Access_Control/), [SQL Injection Prevention](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html), [Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html), [Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html).

The [production runbook](../runbooks/production.md) describes the target-host checks and snapshot procedure.
