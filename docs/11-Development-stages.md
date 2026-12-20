# 11 · Development workflow

The brief has 12 numbered sections. This section contains five development stages. The ZIP separates the new app from the original notebook so the standalone work can run before the database review.

| Stage | Delivered | Work still dependent on the original project |
| --- | --- | --- |
| 1. Repository inspection | Notebook findings, reusable functions, project boundaries, configuration risks and file map | Read the actual NBC README, Compose mapping, connection logic, hybrid evaluation and schema |
| 2. Backend | FastAPI, typed requests, health, BM25 retrieval, optional adapter, read-only session and tests | Connect and compare the actual BGE-M3, pgvector, BM25 and RRF pipeline |
| 3. Frontend | Responsive search, example questions, history, settings, passage cards and source links | Check the source fields against the live project |
| 4. Integration | Production build, desktop and mobile checks, live browser-to-sample API test and baseline comparison utility | Test original ordering, citations and database integrity with a read-only account |
| 5. Documentation | New standalone README, source register, setup, API contract, tests and limitations | Merge verified details into the original repository after review |

## Safe continuation sequence

1. Review the files listed in [section 12](12-Delivery-and-sources.md).
2. Confirm the exact parameters, ranking unit, duplicate handling, tie ordering, candidate limits and metadata. Document any required differences before proceeding.
3. Inspect the existing read-only connection with [section 07](07-Database-safety.md).
4. Connect the original retrieval function with [section 06](06-Search-API.md). Check the real output using [section 09](09-Tests.md).
5. Update the existing README with confirmed commands and settings. Keep the original notebook and old experiment outputs untouched.
