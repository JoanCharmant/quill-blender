from collections import defaultdict
from contextlib import contextmanager
from time import perf_counter

timings = defaultdict(float)


@contextmanager
def profile(name):
    start = perf_counter()
    try:
        yield
    finally:
        timings[name] += perf_counter() - start