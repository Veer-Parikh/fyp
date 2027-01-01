# IDS XAI Suite

IDS XAI Suite is a defensive workspace for explainable intrusion detection, source-grounded security guidance and remediation review.

## Run the current stack

With Docker running in Linux container mode, start the stack from this folder.

```bash
docker compose up --build --wait
```

Open [IDS XAI Suite](http://127.0.0.1:3000). Use **IDS** to analyze classic Ethernet PCAPs with IPv4 or IPv6 TCP, **Findings** to import and triage SARIF 2.1.0, or **Assistant** to ask a defensive question and see the source. Local Compose starts without cloud keys. Capture results use a transparent SYN-ratio baseline.

**Findings** also accepts [saved Nmap and ZAP reports](docs/runbooks/import-analysis.md). **Live traffic** displays [metadata from a host-side capture](docs/runbooks/live-capture.md), including packet rates, protocols, top senders and connectivity signals.

Use the [local stack runbook](docs/runbooks/local-stack.md) for port overrides and troubleshooting, and the [testing guide](docs/guides/testing.md) to run the API and live stack tests.

The [production runbook](docs/runbooks/production.md) covers enrollment, HTTPS ingress, backup and recovery for a single Docker host.

## Project map

| Area | Contents |
| --- | --- |
| [`backend/`](backend/README.md) | FastAPI foundation, API tests and prototype migration sources |
| [`frontend/`](frontend/) | Next.js dashboard, same-origin API integration and archived UI references |
| [`infra/`](infra/README.md) | Dockerfiles and smoke checks |
| [`docs/`](docs/README.md) | Architecture, requirements, decision records, phase plans, audits and runbooks |
| [`memory/`](memory/README.md) | Current state and dated change history |

Start with [AGENTS.md](AGENTS.md) when contributing through Codex, Claude Code or Copilot. The [roadmap](docs/plans/README.md) covers backend and jobs, IDS and XAI, RAG, findings, UI and production operations. The [current state](memory/CURRENT_STATE.md) records completed work and the open decisions for the active phase.

Third-party components and datasets retain their respective terms. See the [Phase 0 audit](docs/audits/2026-12-04-foundation.md) for the artifact provenance work still required.
