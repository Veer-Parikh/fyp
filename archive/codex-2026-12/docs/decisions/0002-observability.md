# ADR 0002 — Structured stdout logs

**Accepted 2026-12-03**

Use one-line JSON events for app request logs, with UTC timestamps and server-issued request IDs. Docker owns bounded log retention. For requests, record route template, method, status and duration. Infrastructure errors may add a class name without recording exception text.

Separate file logs would require mounted storage and rotation on each machine. Free-form access logs include raw paths and are harder to correlate. Structured stdout provides enough context for local triage and can later be shipped to a collector. Add stage and job identifiers as those contracts become available.
