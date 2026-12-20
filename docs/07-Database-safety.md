# 07 · Inspect the existing database safely

**No database setup is needed for the sample.** No Docker or SQL migration files are included. This workspace had no connection to the original Docker service. No database command was executed against it.

## Before activating hybrid search

1. Inspect the existing repository, README, Docker Compose configuration and environment variable names locally. Compare the effective container and published ports. With the original stack already running, `docker compose ps` shows published addresses without starting anything.
2. Determine where FastAPI runs. A host process uses the published host port. A process in the same Docker network typically uses the configured service name and container port. Do not guess a mapping.
3. Use a PostgreSQL role that already has read-only access to the required data. Keep credentials in `backend/.env` or private process settings. Never paste them into a notebook, a frontend file or this archive.
4. In `backend/.env` set `SEARCH_MODE=hybrid` and your existing psycopg-compatible `DATABASE_URL`. Leave `HYBRID_ENTRYPOINT` unset during initial inspection.
5. From `backend` with the virtual environment active, run `python -m app.database.inspect`. It uses a read-only transaction to report pgvector availability, accessible relations named `chunks`, and relations with vector columns. It reads catalog metadata only. A missing relation may mean permissions or a different schema.
6. Compare column names, data types, dimension, metric, source joins, chunk identity and ordering with the original retrieval code. Resolve any disagreement before enabling the adapter.
7. After inspection, add the reviewed function described in [section 06](06-Search-API.md), install only its actual dependencies, restart the API and check health. Confirm a real query with the comparison procedure.

The application requests a read-only session and verifies `transaction_read_only`. Database privileges remain the primary control. Do not give it an owner or superuser login. The optional inspection command never installs extensions or initializes a schema.

## Integrity check

With an authorized read-only account, use the original project's existing checks to record counts, stable identifiers and content/embedding checksums before and after validation against the same static dataset. Check for concurrent ingestion before interpreting differences. A row count by itself cannot verify embeddings. Do not infer that this check passed from mocked tests.

No schema, migration, new volume, container restart or vector regeneration is required by the delivered application. If an integration requires one, pause for review.
