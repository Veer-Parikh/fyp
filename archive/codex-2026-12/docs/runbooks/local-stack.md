# Start and troubleshoot the local stack

Run these commands from the project root. Start Docker Desktop in Linux container mode on Windows or use a Linux Docker engine. Use Compose 2.20 or later for the compatibility entry point. The first build downloads pinned images and dependencies.

```bash
docker compose up --build --wait
docker compose ps
```

Open `http://127.0.0.1:3000`. Open **Assistant** and ask “What is least privilege?” A grounded answer includes the local OWASP source. The IDS and Findings pages show their implementation status. Phase 0 starts without credentials or an `.env` file.

| Symptom | Action |
| --- | --- |
| Docker command cannot reach the engine | Start the engine and use `docker info` to confirm it responds. |
| Port 3000 is in use | Copy the root `.env.example` to `.env` and set `WEB_PORT` to a free port. |
| Service is unhealthy | Use `docker compose ps` and `docker compose logs --tail 100 backend frontend`. |
| Chat is unavailable | Check backend health. Use the returned `X-Request-ID` to match a forwarded response to its API event. |

After edits, rebuild with `docker compose up --build --wait`. Run the [test commands](../guides/testing.md) to verify the stack. `docker compose down` removes the local containers and networks.
