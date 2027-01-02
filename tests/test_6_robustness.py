"""Level 6 - numerical robustness: answers must not depend on luck or on how long you run.

* Random toilet timing (seed) should barely change the averages.
* The 'steady state' averages should not change if the run is made longer.
"""
from dataclasses import replace

import numpy as np
import pytest

from harness import design, run_instrumented

pytestmark = pytest.mark.slow
KEYS = ["o2_coverage", "ch4_m3_d", "biomass_kg_d", "water_out_L_d", "ad_feed_cn"]


def test_random_seed_changes_little():
    runs = [run_instrumented(design(seed=s))[1] for s in (1, 2, 3, 4)]
    for k in KEYS:
        v = np.array([r[k] for r in runs])
        # water_out is the surplus left over after every demand is met - roughly
        # 13 L/d out of several hundred L/d moving through the loop. Being a
        # difference of large numbers it carries a few percent of scatter even
        # when every flow that feeds it is steady to well under 1 %.
        tol = 0.06 if k == "water_out_L_d" else 0.02
        assert v.std() / abs(v.mean()) < tol, f"{k} varies {v.std()/abs(v.mean())*100:.1f} % across seeds"
    for r in runs:
        assert r["overflow_steady_L"] == 0, "a different seed made the design spill once settled"


def test_steady_state_reached():
    """Averages over the last 180 days must not move if the run is made longer. Water to the crew comes in
    lumps (tank batches, fertilizer draw-offs): 100-day averages swing between about 11 and 17 L/day with
    no trend, so it gets a wide band. Sodium widens it further: it has no biological sink, so it climbs
    for roughly 600 days before the culture is salty enough for the brine processor to start purging it,
    and water recovery shifts while that settles. Everything else must still be flat to 3 %."""
    p = design()
    short = run_instrumented(p)[1]
    long_ = run_instrumented(replace(p, days=p.days + 300))[1]
    for k in KEYS:
        tol = 0.45 if k == "water_out_L_d" else 0.03
        assert long_[k] == pytest.approx(short[k], rel=tol), f"{k} still drifting after {p.days} days"


def test_culture_salt_settles(base):
    """Salt in the algae culture builds up until the brine bleed starts. Salt only changes brine losses in
    the model, so a slow final approach is tolerated: it may still move up to 10 % across the averaging
    window (validate.py reports the day it settles)."""
    d = base["df"]
    p = base["p"]
    start = p.days - p.steady_days
    tds_start = d.loc[d["day"].between(start - 1, start), "pbr_tds_g_L"].mean()
    tds_end = d.loc[d["day"] >= p.days - 1, "pbr_tds_g_L"].mean()
    assert tds_start == pytest.approx(tds_end, rel=0.10), (
        f"culture salt {tds_start:.1f} g/L at the start of the averaging window, {tds_end:.1f} g/L at the end")
