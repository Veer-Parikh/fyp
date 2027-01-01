# ADR 0007 — Saved tool reports and host-side live metadata

Import saved Nmap XML, ZAP JSON/XML, earlier combined JSON and SARIF offline. Keep service inventory and finding review distinct. Ignore report-supplied network destinations.

Live packet analysis uses a host process on an explicitly chosen interface. Selected metadata crosses the app boundary through a short-lived, write-only key. Owner-scoped reads and stop require the workspace cookie. The app keeps a bounded in-memory window so the web services need no adapter privileges. The design assumes the current single-process backend.
