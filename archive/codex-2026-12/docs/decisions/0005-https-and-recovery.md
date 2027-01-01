# ADR 0005 — Bundled HTTPS ingress and isolated restore

The single-host release uses a pinned, non-root Caddy gateway in its own Compose overlay. It is the only service that publishes a port when enabled. A separate production overlay supplies the workspace enrollment secret and resource bounds and can also be used behind an existing host proxy.

Choosing automatic TLS avoids distributing private keys or requiring operators to assemble the proxy. Deployment still supplies the hostname, interface, DNS, and access policy. Local release rehearsal trusts a temporary internal CA in the test client only.

SQLite exports are self-contained database files. Restore creates a new database in a new named volume and refuses to overwrite an existing destination. That keeps the original stack available for rollback.
