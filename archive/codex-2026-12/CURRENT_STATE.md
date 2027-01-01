# Current state

**Updated 2026-12-08 IST**

The single-host release candidate implements durable jobs, explainable PCAP analysis, source-linked local knowledge, SARIF findings review and the dashboard. Local Compose is running on 127.0.0.1:3000.

- [Release verification](../docs/audits/2026-12-04-single-host-release.md) records evidence and remaining work by phase.
- [Production operations](../docs/runbooks/production.md) documents the bundled HTTPS ingress, enrollment, monitoring and restore. The [local rehearsal](../docs/audits/2026-12-04-release-rehearsal.md) passed HTTPS, a small load sample and restore into a separate volume. Target DNS, certificate issuance, access policy, alert routing, capacity and hosted CI remain open.
- IDS uses versioned rules-based IPv4 and IPv6 TCP analysis. A learned IDS requires compatible labeled captures and a maintained model artifact.
- The redesigned frontend includes the overview, IDS, findings and a full-page assistant. Ranked retrieval uses ten sources, evidence chunks and multi-source citations. The [interface and retrieval audit](../docs/audits/2026-12-04-interface-and-retrieval.md) records comparative results and browser coverage.
- Findings imports saved Nmap, ZAP, legacy combined JSON and SARIF. [Live traffic](../docs/runbooks/live-capture.md) pairs a host-side collector to a private, rolling metadata workspace. The Windows host requires working Wireshark capture tools and Npcap for a real adapter feed.
- Read the [roadmap](../docs/plans/README.md) and [dated changelog](changelog/) when continuing work.
