# Infrastructure

The root [Compose file](../compose.yaml) defines the development runtime. `docker/` contains the service Dockerfiles. `scripts/` contains the live stack checks. GitHub's workflow entry point lives in [`.github/workflows/ci.yml`](../.github/workflows/ci.yml), where Actions discovers it.

Use the [local stack runbook](../docs/runbooks/local-stack.md) to build, start, inspect and stop the services. Release infrastructure is planned in [Phase 6](../docs/plans/phases/phase-6-production.md).

The production and ingress overlays live in `docker/`. The [production runbook](../docs/runbooks/production.md) covers public certificates, enrollment, monitoring and recovery. `scripts/rehearse-release.ps1` tests trusted HTTPS, a small concurrent workload, snapshot export and restore into a fresh stack.
