# ADR 0004 — Durable single-node workspaces

Use SQLite WAL on a named local volume for bounded job inputs, state and JSON artifacts. Use opaque workspace bearer credentials and scope reads to their SHA-256 digest. An enrollment key can restrict new workspace creation. A transactional queue with expiring claims and attempt fencing allows retry after restart. Retain terminal jobs for seven days.

An external database and broker would enable multi-host scaling but add independent persistence and recovery requirements. This deployment targets one Docker host and low concurrency. Multi-host scheduling, delegated identity, recovery and user administration require a separate design.
