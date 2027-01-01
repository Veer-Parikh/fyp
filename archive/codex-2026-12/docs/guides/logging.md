# Logging

Use `docker compose logs --tail 100 backend` to inspect recent API events. Application events are one-line JSON written to stdout. Request events include `timestamp` in UTC, `level`, `service`, `event`, `request_id`, `method`, `route`, `status` and `duration_ms`. A route uses the matched template or `<unmatched>`. The API generates a new identifier for each request, which Next.js returns as `X-Request-ID`.

Health checks generate the same request event. Docker retains three files of up to 10 MB each per service. Keep input text, payloads, query strings, untrusted headers, credentials and exception details out of events. Later workers should attach job IDs, stage names, counts and sanitized error codes. Use [ADR 0002](../decisions/0002-observability.md) when extending the contract.
