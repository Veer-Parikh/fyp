# Data contracts

## In use

| Interface | Contract |
| --- | --- |
| `GET /health/live` | `200` with `{"status":"ok"}` |
| `GET /health/ready` | `200` when the bundled knowledge is loaded. An unreadable or empty source fails startup. |
| `POST /api/chat` | JSON `message`, trimmed length 1–2000. JSON output contains `response`, `category`, `context_used` and nullable `source`. |
| Browser-facing `POST /api/chat` | JSON media type, at most 32 KiB, five-second upstream timeout and `X-Request-ID` on forwarded responses. Returns `413` for oversized bodies, `415` for other media types and `502` on upstream connection failure. |

API validation errors use a generic `detail` string. Questions are handled independently. The preview has no server-side conversation history or persistent storage.

## Workspace API

| Route | Contract |
| --- | --- |
| `POST /api/v1/sessions` | Issues an opaque bearer. The production overlay requires an enrollment key. Next.js uses an HttpOnly workspace cookie. |
| `POST /api/v1/jobs/{kind}` | Raw input up to 8 MiB and an idempotency key. Dashboard kinds are `capture` and `findings`. Returns a job ID. |
| `GET /api/v1/jobs/{id}` | Owner-scoped status, attempt count and bounded failure code. |
| `GET /api/v1/jobs/recent/{kind}` | Up to 20 recent jobs of a supported kind, scoped to the current workspace. |
| `GET /api/v1/artifacts/{id}` | Owner-scoped JSON evidence. Jobs expire seven days after their terminal or review update. |
| `PATCH /api/v1/artifacts/{id}/findings/{finding}` | Change a review state with an optional note and record the transition. |
| `POST /api/v1/live/start` | Authenticate the browser workspace and issue a short-lived write-only collector key. |
| `POST /api/v1/live/ingest` | Require the collector key. Accept up to 128 validated packet summaries per batch, or an empty heartbeat. |
| `GET /api/v1/live/snapshot` | Return the current owner-scoped status, rolling counters and bounded packet sample. |
| `POST /api/v1/live/stop` | Clear the owner's live data and revoke the key. |

The Next.js bridge exposes allowlisted paths under `/api/workspace/`. Chat citations include a revision, source URL and content digest. Each chat `sections` entry contains `text`, a `citation_id` from the response and the selected `chunk_ids`. `response` remains the concatenated text for existing callers.

## Extensions

- **Job** — owner, job ID, input digest, schema version, timestamps, state, attempt count and sanitized failure code.
- **IDS result** — extractor and model version, ordered feature schema, prediction, explanation, timings and artifact references. An unavailable explanation stays distinct from a successful prediction.
- **Knowledge evidence** — document and chunk IDs, revision, section, source locator and retrieval score. Answers cite records that were actually retrieved.
- **Finding** — external finding identity, rule, asset, severity, evidence reference and triage state. Reports attach to an immutable review snapshot.

These proposed field groups guide planning. Set the exact schemas and migration rules in the phase that introduces each interface.
