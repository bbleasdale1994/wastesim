"""pytest fixtures shared by the test suite.

The expensive full-plant run of the current design is done once per test session and reused.
"""
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

from harness import Watcher, design, run_instrumented  # noqa: E402


@pytest.fixture(scope="session")
def base():
    """One instrumented run of the current optimized design, as stored (730 days, last 180 averaged)."""
    p = design()
    w = Watcher(p)
    df, res, s = run_instrumented(p, on_hour=w.on_hour, on_feed=w.on_feed)
    return dict(p=p, df=df, res=res, s=s, watch=w)
