"""Level 3 - invariants: things that must be true at every simulated hour.

The Watcher in conftest.py checks every tank, store and culture after each hour of the run.
"""
import numpy as np


def test_no_breaches_during_run(base):
    w = base["watch"]
    assert w.hours == base["p"].days * 24
    msg = "\n".join(f"  {k}: worst {v[0]:.4g} on day {v[1]:.1f}" for k, v in w.breaches.items())
    assert not w.breaches, "physical limits broken during the run:\n" + msg


def test_results_are_finite(base):
    bad = [k for k, v in base["res"].items() if isinstance(v, float) and not np.isfinite(v)
           and k not in ("ch4_mission_m3", "ad2_mean_residence_d")]
    assert not bad, f"non-finite results: {bad}"


def test_design_runs_clean(base):
    """The optimized design should not spill, block or run short of water once settled."""
    r = base["res"]
    assert r["overflow_steady_L"] == 0
    assert r["urine_overflow_steady_L"] == 0
    assert r["water_short_steady_L"] == 0
    assert r["o2_coverage"] >= base["p"].o2_target * 0.98
