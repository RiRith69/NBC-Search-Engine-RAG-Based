# Reproducing the pre-LLM baseline

Read the [evaluation report](pre-llm-evaluation.pdf) for results and formulas. The [summary](summary.json) contains the run configuration, first-pass chunk IDs, scores, resource measurements and timings. The [CSV](timings.csv) contains one row per measured search. Timing fields use milliseconds. A blank cell means the stage did not run.

## Run on Windows

Use the Python environment already configured for hybrid search. The command requires the existing database, the BGE-M3 weights, `SEARCH_MODE=hybrid` and `HYBRID_ENTRYPOINT=app.services.hybrid:search`. The benchmark uses the existing guarded read-only connection. It starts a temporary loopback server on an available port and shuts it down on exit. No frontend or separate API server is needed.

From the project root, the following PowerShell commands reproduce the cached-model run. Install the optional measurement packages only if they are missing. The application itself does not import them.

```powershell
Set-Location backend
python -m pip install psutil pywin32 httpx
$env:HF_HUB_OFFLINE = "1"
$env:TRANSFORMERS_OFFLINE = "1"
python -m app.benchmark --repeats 3
```

New runs write `backend/private-data/baseline/summary.json` and `timings.csv` by default. Choose a separate `--output` directory to retain multiple runs. On other operating systems omit pywin32. Missing GPU counters mean unavailable data, never assume zero.

## How to verify the measurements

- Each case ID is the split and one-based position in [development](../../backend/evaluation/hybrid.json), [validation](../../backend/evaluation/hybrid_validation.json) or [test](../../backend/evaluation/hybrid_test.json). Each file lists known relevant IDs. Empty labels mark unsupported questions.
- The [benchmark](../../backend/app/benchmark.py) times `POST /api/v1/search` with `top_k=5` and `include_context=true`. Startup and one priming search are reported separately. The same 46 search questions run in a deterministic shuffle seeded by the pass number. Each request finishes before the next begins. A separate group of 25 preset replies verifies that no retrieval ran.
- Score each case once. The [metrics code](../../backend/app/evaluate.py) compares labels with raw top-five IDs, the result list after the no-match check and the passages actually included in context. For context MRR, use position within the prepared evidence list. Citation labels still use original source ranks. The summary records any later passes whose IDs differed.
- The `retrieval` column includes embedding, vector, BM25 and RRF. The `http` column includes retrieval, intent, relevance, context when available, serialization and loopback HTTP overhead. Do not add nested timers or sum stage percentiles. For spreadsheet checks, use `AVERAGE` on the column and `SMALL(range,ROUNDUP(0.95*COUNT(range),0))` for nearest-rank P95.
- The [resource sampler](../../backend/app/benchmark_resources.py) measures the benchmark process, which includes the client, API and sampler. PostgreSQL runs separately. Machine-wide readings include other workloads and can vary between runs. Windows GPU counters aggregate per-process utilization by physical engine and report the busiest engine, following the [Microsoft description](https://devblogs.microsoft.com/directx/gpus-in-the-task-manager/). Memory is split into dedicated and shared allocations.
- Storage uses [PostgreSQL size functions](https://www.postgresql.org/docs/current/functions-admin.html). The relation size includes table storage and indexes and is part of the database total. Compare future runs using the same machine, corpus, model, top-k, request sequence and warm-up procedure.
