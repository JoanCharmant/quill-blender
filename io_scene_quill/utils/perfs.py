from collections import defaultdict
from contextlib import contextmanager
from functools import wraps
from time import perf_counter

timings = defaultdict(float)
total_timings = defaultdict(float)


@contextmanager
def profile(name):
    start = perf_counter()
    try:
        yield
    finally:
        elapsed = perf_counter() - start
        timings[name] += elapsed
        total_timings[name] += elapsed


def profiled(name):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            with profile(name):
                return func(*args, **kwargs)

        return wrapper

    return decorator



def reset_timings():
    timings.clear()
    total_timings.clear()


def print_summary(total_time):
    print("\nImport profiling summary")
    print("-" * 50)

    for name, elapsed in sorted(
        total_timings.items(),
        key=lambda item: item[1],
        reverse=True,
    ):
        percentage = 100 * elapsed / total_time
        print(f"{name:25} {elapsed:8.4f}s ({percentage:5.1f}%)")

    print("-" * 50)
    print(f"{'Total import':25} {total_time:8.4f}s")