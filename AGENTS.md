# Parallax contributor instructions

Parallax joins what is exposed on a system with what is attacking it, explains both, and ranks the fixes.

Before making changes, read the [current state](memory/CURRENT_STATE.md), the latest [change log](memory/changelog/), the [requirements](docs/product/BRD.md) and the [architecture](docs/architecture.md). The [decisions](docs/decisions/README.md) explain why things are the way they are.

- Use the root [Compose stack](compose.yaml) as the reference runtime. Test provider integrations with fixtures or fakes before adding optional live checks.
- Treat uploaded captures, reports, questions and credentials as sensitive. Exclude them from logs, Docker contexts, tests and commits. Use synthetic or cleared fixtures for repeatable tests.
- Never train on a real attack recording that is used for scoring. Freeze the model before a blind round, publish the result either way, and use new tools for the next round. See [evaluation](docs/guides/evaluation.md).
- Never invent a score or a finding. A step that failed says so.
- Keep interface wording plain. All attack sentences live in `backend/parallax/wording.py`.
- The practice lab stays on its sealed network and its target stays fixed in code.
- Record a durable design change as a decision. Record measured results in a dated audit. Update the current state when it changes.
- Append project changes, verification and blockers to `memory/changelog/YYYY-MM-DD.md` with the time in India Standard Time. Follow the [memory format](memory/README.md).

Run `bash scripts/check.sh stack` before calling work finished. The [testing guide](docs/guides/testing.md) explains each part.
