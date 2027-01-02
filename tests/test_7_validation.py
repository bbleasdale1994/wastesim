"""Level 7 - validation: the model's numbers against published measurements.

Unlike levels 1-6 (is the code doing what we wrote?), these ask "is what we wrote true?".
A failure does not mean a coding bug; it means a model assumption disagrees with real data and the
design numbers that depend on it should not be trusted until it is fixed or explained.
Benchmarks live in benchmarks.py so validate.py reports exactly the same thing.
"""
import numpy as np
import pytest

import benchmarks as bm
import virtual_lab as vl

pytestmark = pytest.mark.validation


@pytest.fixture(scope="module")
def scorecard(base):
    return {r["key"]: r for r in bm.evaluate(base["res"], base["s"], base["p"], base["watch"].feed)}


@pytest.mark.parametrize("key", [b.key for b in bm.BENCHMARKS])
def test_benchmark(scorecard, key):
    r = scorecard[key]
    assert r["status"] != "FAIL", (
        f"{r['name']} = {r['value']:.3g} {r['unit']}; published: {r['published']}.\n"
        f"Meaning: {r['meaning']}.\nSource: {r['source']}")


@pytest.mark.slow
def test_virtual_reactor_matches_published_runs():
    """Run the model's own algae-growth code (Spirulina, published light law, on nitrate as in the
    experiments) at each of the 24 published Arthrospira runs with no dark zone (Cornet 2020, Table 2).
    The law is a maximum: the model may sit above weaker reactors but must not fall far below any run,
    and must match the best-run reactors closely."""
    df = vl.cornet_comparison()
    assert df["ratio"].min() >= 0.8, df.loc[df["ratio"].idxmin()].to_dict()
    best = df[df["reactor"].isin(["PBR3", "PBR5", "PBR7", "PBR8"])]
    med = float(np.median(best["ratio"]))
    assert 0.8 <= med <= 1.2, f"best reactors: model/measured median {med:.2f}"
    assert float(np.median(df["ratio"])) <= 1.5


@pytest.mark.slow
def test_virtual_chlorella_record():
    """Best-lab tier in the record reactor's conditions (14 mm panel, 2,100 umol/m2/s) should land near
    the measured 0.5 g/L/h = 12 g/L/d (Cuaresma et al. 2009)."""
    v = vl.virtual_pbr(a_light_m=1 / 0.014, pfd=2100, species="Chlorella", light_tier="best_lab")
    assert v["productivity_g_L_d"] == pytest.approx(12.0, rel=0.25)
