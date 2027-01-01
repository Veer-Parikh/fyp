# Backend

`app.foundation:app` is the FastAPI entry point used by root Compose. It provides health checks and a credential-free access-control preview. See the [API contract](../docs/architecture/data-contracts.md) and [test commands](../docs/guides/testing.md).

`app/main.py`, `requirements.txt`, `ingest.py` and the prior Docker recipe represent the prototype. Its provider integrations and processing pipelines are migration inputs for later phases. The previous browser pages are under [`frontend/legacy/`](../frontend/legacy/). Use root Compose for current development.
