"""Concurrent B2 reads for listings that need one object per row.

The Dataset library reads one run.json per run and one _SUCCESS.json per
release. Each read is a HEAD plus a GET round trip to B2, so reading them one
after another made the library wait seconds. boto3 clients are thread-safe;
the worker count stays under botocore's default pool of 10 connections.
"""

from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor

MAX_WORKERS = 8


def parallel_map[T, R](fn: Callable[[T], R], items: Iterable[T]) -> list[R]:
    """`[fn(x) for x in items]`, run concurrently, results in input order."""
    items = list(items)
    if len(items) < 2:
        return [fn(x) for x in items]
    with ThreadPoolExecutor(max_workers=min(MAX_WORKERS, len(items))) as pool:
        return list(pool.map(fn, items))
