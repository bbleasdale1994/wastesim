"""Tests for the lunar colony sim. Run from the lunar folder:  python -m pytest tests -q"""
import math
import os
import sys

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from crops import CROPS, cycle_stats, size_areas, Greenhouse          # noqa: E402
from power import sunlight_series, PowerPlant, DRACONIC_H              # noqa: E402
from lunar_params import base_from_reference                           # noqa: E402
from lunar_sim import run_module                                       # noqa: E402


# ---- crop model --------------------------------------------------------------------------------
@pytest.mark.parametrize("name", list(CROPS))
def test_crop_matches_bvad_nominal(name):
    """Calibrated MEC reproduces BVAD Table 4-91 biomass and water; O2 and harvest index are not
    fitted, so they are an independent check."""
    c, s = CROPS[name], cycle_stats(name)
    assert s["total_g_m2_d"] == pytest.approx(c["bvad_total"], rel=1e-6)
    assert s["h2o_L_m2_d"] == pytest.approx(c["bvad_h2o"], rel=1e-6)
    assert s["o2_g_m2_d"] == pytest.approx(c["bvad_o2"], rel=0.20)
    assert abs(s["harvest_index"] - c["bvad_hi"]) < (0.21 if name == "sweet_potato" else 0.10)


def test_crop_calibration_factors_reasonable():
    """MEC shape needed less than a 2x nudge to hit NASA's nominal yields."""
    for name, c in CROPS.items():
        assert 0.5 < c["cal"] < 2.0, name


def test_less_light_less_growth():
    """Half light all cycle: less growth. Lettuce falls furthest (its canopy no longer closes before
    harvest; BVAD's lettuce model is only valid from 200 umol, half light is 148)."""
    for name in CROPS:
        hi = cycle_stats(name)["total_g_m2_d"]
        lo = cycle_stats(name, ppf=CROPS[name]["ppf"] * 0.5)["total_g_m2_d"]
        assert (0.1 if name == "lettuce" else 0.3) * hi < lo < hi, name


def test_growing_area_per_person_in_published_range():
    """NASA: ~50 m2/person for calories (Wheeler); optimised menu 453 m2 for 6 crew = 75 m2/person."""
    a = size_areas(1, 2900.0)
    assert 40 < sum(a.values()) < 80


def test_greenhouse_dark_burns_biomass():
    gh = Greenhouse({"wheat": 100.0}, warm_start=True)
    before = gh.standing_dry_kg()
    out = gh.hour(0.0, 1e9, 1e9)
    assert out["co2_up"] < 0 and gh.standing_dry_kg() < before


# ---- site and power ---------------------------------------------------------------------------
@pytest.mark.parametrize("lit,night", [(0.86, 100), (0.94, 100), (0.86, 36)])
def test_sunlight_matches_site_figures(lit, night):
    s = sunlight_series(int(DRACONIC_H * 3), lit, 240, night)
    assert s.mean() == pytest.approx(lit, abs=0.01)
    d = np.diff(np.concatenate([[1], s, [1]]))
    lengths = np.where(d == 1)[0] - np.where(d == -1)[0]
    assert lengths.max() <= night
    assert s[: 239 * 24].min() == 1.0                     # summer start: continuously lit


def test_dispatch_conserves_energy():
    rng = np.random.default_rng(3)
    pp = PowerPlant(nuclear_kw=50, solar_kw=120, battery_kwh=400)
    for _ in range(2000):
        soc0 = pp.soc
        crit, crop, alg = rng.uniform(10, 60), rng.uniform(0, 150), rng.uniform(0, 30)
        d = pp.dispatch(float(rng.random() < 0.8), crit, crop, alg)
        used = (crit - d["unmet_kw"]) + crop * d["f_crop"] + alg * d["f_alg"]
        assert d["gen_kw"] + d["from_bat_kw"] == pytest.approx(used + d["charge_kw"] + d["spill_kw"], abs=1e-6)
        e = math.sqrt(pp.eff_rt)
        assert pp.soc - soc0 == pytest.approx(d["charge_kw"] * e - d["from_bat_kw"] / e, abs=1e-6)
        assert -1e-9 <= pp.soc <= pp.battery_kwh + 1e-9


def test_critical_load_before_lights():
    pp = PowerPlant(nuclear_kw=30, solar_kw=0, battery_kwh=0)
    d = pp.dispatch(0.0, 25, 100, 10)
    assert d["unmet_kw"] == 0 and d["f_crop"] == pytest.approx(5 / 100)


# ---- whole module ---------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def small_run():
    p = base_from_reference(module_crew=20, days=300, steady_days=90)
    return run_module(p, return_system=True)


def test_module_nitrogen_balance_closes(small_run):
    df, lf, r, s = small_run
    assert abs(r["n_error_frac"]) < 1e-8


def test_module_no_overflow_and_fed(small_run):
    df, lf, r, s = small_run
    assert r["overflow_L"] == 0
    assert r["food_self_sufficiency"] > 0.95                # crops feed the crew by year end
    assert r["unmet_kw"] == 0


def test_module_crops_make_more_o2_than_crew_needs(small_run):
    """65 m2/person of food crops is ~3x the 20-25 m2/person NASA quotes for one person's O2."""
    df, lf, r, s = small_run
    assert 2.0 < r["crop_o2_kg_d"] / (r["module_crew"] * 0.82) < 4.0


def test_module_stores_never_negative(small_run):
    df, lf, r, s = small_run
    assert (lf["co2_store"] >= -1e-9).all() and (lf["o2_store"] >= -1e-9).all()
    assert (lf["ch4_store_m3"] >= -1e-9).all()
    assert s.hydro.vol > 0 and s.hydro.c.min() >= -1e-9


def test_no_burn_mode_keeps_all_methane():
    p = base_from_reference(module_crew=20, days=240, steady_days=60, ch4_burn="none")
    _, _, r = run_module(p)
    assert r["ch4_burned_m3_d"] == 0
    assert r["ch4_fuel_m3_d"] == pytest.approx(r["ch4_made_m3_d"], rel=1e-9)
