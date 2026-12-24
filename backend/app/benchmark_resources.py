"""Local benchmark measurements. Imported only by the benchmark command."""

from collections import defaultdict
from contextlib import contextmanager
from statistics import mean
from threading import Event, Thread
from time import perf_counter, process_time

import psutil

from .database.connection import read_only

MIB = 1024**2


def storage(settings):
    with read_only(settings) as conn:
        return conn.execute("""
            SELECT count(*) AS chunks, count(DISTINCT document_id) AS documents,
                   min(vector_dims(embedding)) AS dimensions,
                   pg_database_size(current_database()) AS database_bytes,
                   pg_table_size('chunks') AS table_bytes,
                   pg_indexes_size('chunks') AS index_bytes,
                   pg_total_relation_size('chunks') AS total_relation_bytes,
                   (SELECT array_agg(amname ORDER BY amname)
                    FROM pg_index i JOIN pg_class x ON x.oid = i.indexrelid
                    JOIN pg_am a ON a.oid = x.relam
                    WHERE i.indrelid = 'chunks'::regclass) AS index_methods
            FROM chunks
        """).fetchone()


def busiest_engine(values):
    # Windows exposes a separate instance for every process on an engine.
    totals = defaultdict(float)
    for name, percent in values.items():
        _, sep, engine = name.partition("_luid_")
        if sep:
            totals[engine] += percent
    return max(totals.values(), default=None)


@contextmanager
def gpu_reader():
    try:
        import win32pdh as pdh
    except ImportError:
        yield None
        return

    query = pdh.OpenQuery()
    try:
        def read():
            pdh.CollectQueryData(query)
            engine, dedicated, shared = [
                pdh.GetFormattedCounterArray(h, pdh.PDH_FMT_DOUBLE) for h in handles
            ]
            if not (engine and dedicated and shared):
                return {}
            return {
                "host_gpu_busiest_pct": busiest_engine(engine),
                "host_gpu_dedicated_mib": sum(dedicated.values()) / MIB,
                "host_gpu_shared_mib": sum(shared.values()) / MIB,
            }

        try:
            handles = [pdh.AddCounter(query, path) for path in (
                r"\GPU Engine(*)\Utilization Percentage",
                r"\GPU Adapter Memory(*)\Dedicated Usage",
                r"\GPU Adapter Memory(*)\Shared Usage",
            )]
            pdh.CollectQueryData(query)
        except pdh.error:
            yield None
            return

        def sample():
            try:
                return read()
            except pdh.error:
                return {}  # A missing counter is not a zero measurement.

        yield sample
    finally:
        pdh.CloseQuery(query)


def summarize_samples(samples):
    groups = defaultdict(list)
    for row in samples:
        for name, value in row.items():
            if value is not None:
                groups[name].append(value)
    return {
        name: {"n": len(values), "mean": mean(values), "peak": max(values)}
        for name, values in groups.items()
    }


@contextmanager
def monitor(interval=0.5):
    """Sample host counters and process RSS only during the serial request loop."""
    proc = psutil.Process()
    ready, stop = Event(), Event()
    samples, errors = [], []
    result = {"logical_cpus": psutil.cpu_count(), "interval_s": interval}

    def collect():
        try:
            with gpu_reader() as gpu:
                psutil.cpu_percent()  # Discard the initial reading on this thread.
                ready.set()
                while not stop.wait(interval):
                    vm = psutil.virtual_memory()
                    row = {
                        "process_rss_mib": proc.memory_info().rss / MIB,
                        "host_ram_used_mib": (vm.total - vm.available) / MIB,
                        "host_cpu_pct": psutil.cpu_percent(),
                    }
                    if gpu:
                        row.update(gpu())
                    samples.append(row)
        except Exception as exc:
            errors.append(exc)
            ready.set()

    worker = Thread(target=collect, daemon=True)
    worker.start()
    ready.wait()
    start = perf_counter()
    cpu = process_time()
    try:
        yield result
    finally:
        cpu = process_time() - cpu
        elapsed = perf_counter() - start
        stop.set()
        worker.join()
        if errors:
            raise errors[0]
        result.update(
            wall_s=elapsed,
            cpu_s=cpu,
            process_cpu_pct=100 * cpu / (elapsed * result["logical_cpus"]),
            host_ram_total_mib=psutil.virtual_memory().total / MIB,
            samples=summarize_samples(samples),
        )
