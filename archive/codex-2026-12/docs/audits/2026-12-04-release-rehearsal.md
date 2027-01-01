# HTTPS, recovery and evaluation rehearsal — 2026-12-04 IST

| Check | Evidence |
| --- | --- |
| HTTPS and isolation | Docker Desktop ran the full stack with the pinned Caddy image. A Node client trusted the temporary internal CA and completed the full workflow smoke over HTTPS. Only the gateway published a port. |
| Local load sample | 24 of 24 requests passed at concurrency six with 219 ms p95 on this workstation. This sample exercises the route and provides a repeatable local reference. |
| Online backup and recovery | The first restore exposed a WAL sidecar dependency. Export now writes a standalone SQLite snapshot. The next rehearsal restored the read-only archive into a fresh Compose volume, reached readiness and recovered both successful fixture jobs. |
| IDS | Linux tests passed classic Ethernet IPv4/TCP and VLAN-tagged IPv6/TCP with an extension header, malformed records and the capture evaluation command. Synthetic data tests scoring behavior. The existing aggregate CSV cannot validate SYN-only scoring. |
| Knowledge | The regression fixture resolved 16 of 16 cases, including four abstentions. It covers six curated reference topics. The result measures regression coverage on this fixture. |
| Workspace UI | A fresh browser session submitted a report, reloaded, opened its owner-scoped recent job and read the evidence at 390 px without horizontal overflow. |
| Full regression | 16 Linux tests passed. The Next.js production build and live workflow smoke passed. |

The [release runbook](../runbooks/production.md) documents the reproducible rehearsal and deployment options. Record public DNS and certificate issuance, site-level access policy, alert routing, capacity and rollback on the real host before first release. Hosted CI requires a Git checkout. [Caddy TLS](https://caddyserver.com/docs/caddyfile/directives/tls), [Caddy request limits](https://caddyserver.com/docs/caddyfile/directives/request_body).

The rules-based IDS and curated retrieval are the shipped modes. A validated learned IDS needs compatible independent evaluation captures and a maintained model. Broader semantic or generative performance needs independently authored questions and provider evaluation. See the [evaluation guide](../guides/evaluation.md).
