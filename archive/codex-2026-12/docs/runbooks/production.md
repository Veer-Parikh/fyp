# Single-host release and recovery

The production overlay requires an enrollment key and sets Secure, HttpOnly, SameSite workspace cookies. Use the bundled Caddy ingress to terminate HTTPS and publish only the gateway. It enforces an 8 MiB request limit, upstream timeouts and baseline security headers. Apply operator-network restrictions and throttling at the deployment perimeter.

Create a random enrollment secret of at least 24 bytes outside the project and make it readable by the API user (UID 10001). Set `IDS_ENROLLMENT_SOURCE` to the secret file path. Start from the project root.

```bash
docker compose -f compose.yaml -f infra/docker/compose.production.yaml -f infra/docker/compose.ingress.yaml up --build --wait
```

Set `IDS_DOMAIN` to the release host name. The gateway defaults to loopback. Set `IDS_HTTPS_BIND` to the authorized interface and provision DNS and port 443 for public-certificate automation when needed. Leave `IDS_CADDY_TLS_DIRECTIVE` unset for public certificates. A host-managed HTTPS proxy can also use the production overlay alone.

Rehearse HTTPS, backup and restore locally with `pwsh -NoProfile -File infra/scripts/rehearse-release.ps1`. The script uses two unique Compose projects, its own temporary CA, bounded synthetic requests and isolated volumes. It removes its temporary projects at exit.

## Online backup

```bash
docker compose exec -T backend python -m app.backup create /var/lib/ids/snapshot.sqlite
docker compose cp backend:/var/lib/ids/snapshot.sqlite ./snapshot.sqlite
docker compose exec -T backend python -m app.backup check /var/lib/ids/snapshot.sqlite
docker compose exec -T backend rm /var/lib/ids/snapshot.sqlite
```

Use the same production Compose options for each command when operating a production service. Store the copy off-host in access-controlled encrypted storage. It contains workspace evidence and metadata.

## Restore and rollback

Restore into a **new project volume**. With the recovery project's API stopped, run a one-shot API container and mount the trusted snapshot read-only. The restore command refuses an existing destination, preserving the original volume for rollback.

```bash
docker compose -p ids-recovery -f compose.yaml -f infra/docker/compose.production.yaml run --rm --no-deps \
  --volume /absolute/path/snapshot.sqlite:/snapshot.sqlite:ro backend python -m app.backup restore /snapshot.sqlite
```

Start the recovery stack, check readiness, and verify known artifacts and workspace access before switching traffic. Preserve the original project and volume until rollback is no longer required.

For application rollback, select the previous verified images and review database compatibility. Record ingress checks, target load, backup retention, restore duration and rollback outcome before releasing on the target host.

For internal monitoring, scrape `GET /health/metrics` on the private backend network. It exposes retained job counts by state without workspace identifiers. Monitor readiness, rising queue depth and failed jobs alongside container resource consumption. Caddy is configured without request access logging so sensitive URL data is excluded by default.
