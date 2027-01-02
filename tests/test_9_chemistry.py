"""Level 9: the elemental chemistry - Na, K, P, S and the trace metals.

The nitrogen audit already proves the loop conserves nitrogen. These do the same for every other
element, and check that the new mechanisms behave the way the published chemistry says they should.
"""
import math
from dataclasses import replace

import numpy as np
import pytest

import waste_sim as ws
from harness import design, run_instrumented

ELS = ("p", "k", "s", "na", "fe", "ni", "co", "mo")


@pytest.fixture(scope="module")
def run():
    return run_instrumented(replace(design(), days=200, steady_days=60))


# ---- conservation ---------------------------------------------------------------------------
@pytest.mark.parametrize("el", ELS)
def test_element_balance_closes(run, el):
    """Every atom that entered is still in a tank, in the crop, eaten, exported, lost or vented."""
    _, _, s = run
    a = ws.element_audit(s)
    assert abs(a[f"{el}_error_frac"]) < 1e-9, f"{el}: {a[f'{el}_error_frac']:.2e}"


@pytest.mark.parametrize("el", ELS)
def test_something_of_each_element_entered(run, el):
    _, _, s = run
    assert ws.element_audit(s)[f"{el}_in_kg"] > 0


def test_streams_add_up_to_their_dry_mass():
    """Carving named elements out of ash and volatile solids must not create or destroy mass."""
    p = design()
    s = ws.System(__import__("simpy").Environment(), p)
    minerals = (ws.NA, ws.POT, ws.PO4, ws.ORGP, ws.SO4, ws.SULF, ws.ORGS) + ws.METALS
    f = s.feces_event(p.feces_wet_kg_cmd)
    assert ws.vol_of(f) == pytest.approx(p.feces_wet_kg_cmd)
    assert sum(f[i] for i in (ws.VSD, ws.VSI, ws.ASH)) + sum(f[i] for i in minerals) \
        == pytest.approx(p.feces_ts_kg_cmd)
    u = s.urine_event(p.urine_kg_cmd)
    assert ws.vol_of(u) == pytest.approx(p.urine_kg_cmd)
    a = s.algae_stream(1.0, 3.0)
    assert sum(a[i] for i in (ws.VSDA, ws.VSI, ws.ASH)) + sum(a[i] for i in minerals) == pytest.approx(1.0)


# ---- speciation -----------------------------------------------------------------------------
def test_h2s_and_nh3_fractions_follow_their_pka():
    """Half the sulfide is un-ionised at pKa1 = 7.05, and free ammonia rises tenfold per pH unit."""
    assert ws.h2s_fraction(7.05) == pytest.approx(0.5, abs=1e-6)
    assert ws.h2s_fraction(6.05) > 0.9 and ws.h2s_fraction(8.05) < 0.1
    # close to tenfold per pH unit, a little under because the fraction is no longer tiny at pH 8
    assert 8.5 < ws.nh3_fraction(8.0) / ws.nh3_fraction(7.0) < 10.0
    assert 0.0 < ws.nh3_fraction(7.2) < 0.05          # a few per cent at digester pH


# ---- sulfur ----------------------------------------------------------------------------------
def test_sulfur_enters_at_the_published_rate(run):
    """Rose et al. 2015: urine sulfate 1.34-1.63 g SO4 (0.45-0.54 g S) and feces 0.16 g S per
    person per day, so a crew excretes about 0.65 g S each before any algae are recycled."""
    _, r, s = run
    per_person = r["s_in_g_d"] / s.p.crew
    assert 0.5 < per_person < 1.0


def test_biogas_carries_hydrogen_sulfide(run):
    """Biogas H2S runs 100-10,000 ppmv depending on feedstock sulfur (Bioresource Technology 2021
    review). It must be well above a fuel cell's single-digit ppm tolerance."""
    _, r, _ = run
    assert 100 < r["h2s_biogas_ppm"] < 10000
    assert r["h2s_needs_scrubber"] is True


def test_sulfate_reducers_take_methane_away():
    """Sulfate reducers compete with methanogens for the same VFA, so turning them off must not
    lower methane."""
    p = replace(design(), days=150, steady_days=40)
    with_srb = run_instrumented(p)[1]
    without = run_instrumented(replace(p, sulfate_reduction=False))[1]
    # Assert on the mission cumulative, not on ch4_m3_d. In steady state this digester is
    # feed-limited rather than kinetics-limited: it converts essentially all the VFA it is
    # fed whatever the rate constant, so slowing methanogenesis changes the standing VFA
    # inventory and not the steady rate. The steady-window figure then moves by under
    # 0.05 %, set by where the batch tanks happen to sit, and its sign is meaningless.
    # The cumulative responds properly, because a slower reactor ramps up more slowly.
    assert without["ch4_total_m3"] >= with_srb["ch4_total_m3"] * (1 - 1e-6)
    assert with_srb["s_reduced_g_d"] > 0 and without["s_reduced_g_d"] == 0


def test_more_sulfide_means_less_methane():
    """A tighter inhibition constant must reduce methane, never raise it."""
    p = replace(design(), days=150, steady_days=40)
    loose = run_instrumented(replace(p, ki_h2s_mg_L=1e9))[1]
    tight = run_instrumented(replace(p, ki_h2s_mg_L=1.0))[1]
    # Assert on the mission cumulative, not on ch4_m3_d. In steady state this digester is
    # feed-limited rather than kinetics-limited: it converts essentially all the VFA it is
    # fed whatever the rate constant, so slowing methanogenesis changes the standing VFA
    # inventory and not the steady rate. The steady-window figure then moves by under
    # 0.05 %, set by where the batch tanks happen to sit, and its sign is meaningless.
    # The cumulative responds properly, because a slower reactor ramps up more slowly.
    assert tight["ch4_total_m3"] <= loose["ch4_total_m3"] * (1 + 1e-6)


# ---- sodium ----------------------------------------------------------------------------------
def test_sodium_builds_up_because_nothing_consumes_it(run):
    """Sodium is the one element with no biological sink: the crew excrete it and neither the
    algae nor the digesters want it, so it concentrates until the brine processor purges it."""
    _, r, s = run
    assert r["pbr_Na_mg_L"] > 500
    # it must be going somewhere other than into biomass
    assert s.cum["na_excreted"] > 0
    assert "na" not in {f for _, f in ws.ELEMENTS.values() if f}


# ---- phosphorus and potassium -----------------------------------------------------------------
def test_fertilizer_is_reported_as_npk(run):
    _, r, _ = run
    assert r["fert_NPK"].count("-") == 2
    assert r["fert_N_g_d"] >= 0 and r["fert_P_g_d"] >= 0 and r["fert_K_g_d"] >= 0


@pytest.mark.parametrize("el,conc,setp", [("p", "pbr_P_mg_L", "pbr_p_set"),
                                          ("fe", "pbr_Fe_mg_L", "pbr_fe_set")])
def test_culture_is_held_at_setpoint_or_the_shortfall_is_booked(run, el, conc, setp):
    """The dosing step keeps the culture at its setpoint while the loop can supply the element.
    Once it cannot, the gap has to be made up from stores, and that is recorded as a supplement
    rather than quietly clipped - so one of the two must always be true."""
    _, r, s = run
    held = r[conc] >= 0.5 * getattr(s.p, setp)
    booked = r[f"{el}_supplement_g_d"] > 0
    assert held or booked, f"{el}: culture at {r[conc]:.3g} with no supplement recorded"


def test_the_loop_cannot_supply_all_its_own_phosphorus(run):
    """Phosphorus leaves faster than the crew excrete it, mostly in the exported fertilizer and in
    the algae the crew eat, so a mission has to carry some."""
    _, r, _ = run
    assert r["p_supplement_g_d"] > 0


def test_nutrient_limits_can_be_switched_on_and_only_slow_growth():
    """With the limits on, growth can only fall, never rise."""
    p = replace(design(), days=150, steady_days=40)
    off = run_instrumented(p)[1]
    on = run_instrumented(replace(p, nutrient_limits_algae=True))[1]
    assert on["biomass_kg_d"] <= off["biomass_kg_d"] + 1e-9


# ---- trace metals ------------------------------------------------------------------------------
def test_sulfide_reduces_metal_availability():
    """Sulfide precipitates Fe, Ni and Co, so the free share must fall as sulfide rises."""
    p = design()
    s = ws.System(__import__("simpy").Environment(), p)
    c = np.zeros(ws.NC)
    c[ws.W] = 1000.0
    c[ws.FE] = c[ws.NI] = c[ws.CO] = 1e-3
    clean = s.metal_free(c, 1000.0)["ni"]
    c[ws.SULF] = 1.0                                   # 1 g/L sulfide
    dirty = s.metal_free(c, 1000.0)["ni"]
    assert dirty < clean / 2


def test_metal_limitation_can_only_reduce_methane():
    p = replace(design(), days=150, steady_days=40)
    off = run_instrumented(p)[1]
    on = run_instrumented(replace(p, metal_limits_meth=True))[1]
    assert on["ch4_m3_d"] <= off["ch4_m3_d"] + 1e-9
    assert 0.0 <= on["metal_limit_factor"] <= 1.0


def test_molybdenum_gates_nitrate_use():
    """Nitrate reductase is a molybdoenzyme. With the limits on and no molybdenum, the algae can
    only use ammonium, so growth must not be higher than with molybdenum present."""
    p = replace(design(), days=150, steady_days=40, nutrient_limits_algae=True)
    with_mo = run_instrumented(p)[1]
    without = run_instrumented(replace(p, medium_mo_ug_L=0.0, urine_mo_mg=0.0, feces_mo_mg=0.0,
                                       algae_mo_for_no3=True))[1]
    assert without["biomass_kg_d"] <= with_mo["biomass_kg_d"] + 1e-9
