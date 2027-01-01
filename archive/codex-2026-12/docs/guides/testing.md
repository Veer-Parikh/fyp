# Testing

From the project root, run the following with the Docker engine running.

```bash
docker compose --profile test config --quiet
docker compose --profile test build
docker compose --profile test run --rm api-test
docker compose up --wait --wait-timeout 90
docker compose --profile test run --rm smoke
```

The API test image runs `unittest` without a network. It verifies matching and abstention, input validation, health, structured logging fields and privacy. The frontend build runs the TypeScript check. The live smoke runs against the production containers through the frontend service and includes negative cases for invalid media, oversized requests and unavailable legacy routes.

The [CI workflow](../../.github/workflows/ci.yml) runs these same steps. Use fixtures for stable tests and report live-provider verification separately. Keep test artifacts small and remove real addresses, credentials and capture payloads from anything shared.
