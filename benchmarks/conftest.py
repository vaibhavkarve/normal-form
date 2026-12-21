"""Pytest configuration for the benchmarks."""

import os

import normal_form


def pytest_report_header() -> list[str]:
    """Show which copy of the library is timed, and the hash seed.

    Set orders depend on string hashing, and some reductions take very different
    times for different set orders. Runs are comparable only with the same seed,
    so `just bench` and `just bench-compare` set ``PYTHONHASHSEED=0``.
    """
    return [
        f"benchmarking normal_form from {normal_form.__path__[0]}",
        f"PYTHONHASHSEED={os.environ.get('PYTHONHASHSEED', 'random')}",
    ]
