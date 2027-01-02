"""Level 2 - conservation: over a full plant run nothing is created or lost without being counted.

Each audit is: what was there at the start + what came in = what is there at the end + what left.
Failures here mean bookkeeping errors (a flow that is not recorded), not wrong biology.
"""
import numpy as np
import pytest

from harness import ch4_inventory, design, run_instrumented, water_audit, ws


def test_nitrogen_closes(base):
    assert abs(base["res"]["n_error_frac"]) < 1e-9


def test_water_closes(base):
    a = water_audit(base["s"])
    assert abs(a["water_error_frac"]) < 1e-9, (
        f"{a['water_error_kg']:.1f} kg of water unaccounted for over {base['p'].days} days")


def test_methane_not_more_than_potential_released(base):
    """Every m3 of methane must come from methane potential released by breakdown of solids."""
    s = base["s"]
    released = sum(s.cum_ch4p.values())
    assert s.cum["ch4_m3"] <= released + s._ch4_0 + 1e-9


@pytest.mark.slow
def test_methane_not_more_than_potential_fed_without_biochar():
    """With the biochar effect off, methane made <= methane potential fed (B0 x VS)."""
    p = design(days=400, steady_days=120, char_effect=0.0)
    fed = np.zeros(ws.NC)
    _, _, s = run_instrumented(p, on_feed=lambda c: fed.__iadd__(c))
    pot = sum(fed[i] for i in ws.CH4P_POOLS)
    assert s.cum["ch4_m3"] <= pot + s._ch4_0 + 1e-9
    assert s.cum["ch4_m3"] + ch4_inventory(s) <= pot + s._ch4_0 + 1e-6


def test_methane_by_source_adds_up(base):
    r = base["res"]
    parts = sum(r[f"ch4_{k}_m3_d"] for k in ("feces", "algae", "cellulose", "pha", "biochar"))
    assert parts == pytest.approx(r["ch4_m3_d"], rel=1e-9)


def test_feces_methane_within_feces_potential(base):
    """Methane credited to feces cannot exceed what the feces could ever give (B0 x VS).
    Methane is shared between sources in proportion to the potential each released, so allow 5 %."""
    p, r = base["p"], base["res"]
    ceiling = p.crew * p.feces_ts_kg_cmd * p.feces_vs_of_ts * p.b0_feces
    assert r["ch4_feces_m3_d"] <= ceiling * 1.05


def test_methane_running_total_matches_hourly_sum(base):
    df, r = base["df"], base["res"]
    assert r["ch4_total_m3"] == pytest.approx(df["ch4_m3_h"].sum(), rel=1e-9)
    assert r["ch4_total_kg"] == pytest.approx(r["ch4_total_m3"] * 0.717, rel=1e-9)
    assert np.all(np.diff(df["cum_ch4_m3"]) >= -1e-12), "running total went down"


def test_oxygen_stoichiometry(base):
    """Algae cannot release more O2 than the O2/CO2 ratio allows (at most pq_no3 mol O2 per mol CO2)."""
    s, p = base["s"], base["p"]
    o2_gross_max = s.cum["co2_fixed"] * 32 / 44 * p.pq_no3
    assert s.cum["o2_algae"] <= o2_gross_max + 1e-9


def test_power_parts_non_negative_and_add_up(base):
    df = base["df"]
    parts = [c for c in df.columns if c.startswith("kW_")]
    assert (df[parts] >= -1e-12).all().all()
    assert np.allclose(df[parts].sum(axis=1), df["kW"], atol=1e-9)
    assert (df["cool_kW"] <= df["kW"] + 1e-9).all(), "more heat rejected than power used"
