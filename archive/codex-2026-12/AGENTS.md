# IDS XAI Suite contributor instructions

IDS XAI Suite is a defensive platform for network evidence, explainable intrusion detection, source-grounded security guidance and remediation review.

Before making changes, read [current state](memory/CURRENT_STATE.md), the latest [dated change log](memory/changelog/), the active [phase plan](docs/plans/README.md), and the [decision index](docs/decisions/README.md). Use the [architecture map](docs/architecture/overview.md) to find the right runtime boundary.

- Use the root [Compose stack](compose.yaml) as the reference runtime. Test provider integrations with fixtures or fakes before adding optional live checks.
- Treat uploaded captures, reports, questions and credentials as sensitive. Exclude them from logs, Docker contexts, tests and commits. Use synthetic or cleared fixtures for repeatable tests.
- Record a durable design change in an ADR. Record findings and measured results in a dated audit. Update the phase checklist and current state when their status changes.
- Append project changes, verification and blockers to `memory/changelog/YYYY-MM-DD.md` with the time in India Standard Time. Follow the [memory format](memory/README.md).

Run the checks in the [testing guide](docs/guides/testing.md) before closing a phase.
