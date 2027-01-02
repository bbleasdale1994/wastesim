"""Level 4 - limit cases: switch a part off and the answer is known exactly.

Also checks that the model *reports* a bad design (overflow) instead of hiding it.
"""
import pytest

from harness import design, run_instrumented

pytestmark = pytest.mark.slow


def test_no_methane_potential_means_no_methane():
    p = design(days=150, steady_days=60, b0_feces=0.0, b0_algae=0.0, b0_cellulose=0.0, b0_pha=0.0)
    _, r, s = run_instrumented(p)
    assert s.cum["ch4_m3"] == pytest.approx(0.0, abs=1e-12)


def test_lights_off_means_no_algae_oxygen():
    p = design(days=150, steady_days=60, led_kw=0.0)
    _, r, s = run_instrumented(p)
    assert s.cum["o2_algae"] <= 0.0
    assert s.cum["biomass"] == 0.0
    assert s.biomass <= p.x_set * p.pbr_vol_L / 1000 + 1e-12


def test_overloaded_design_is_reported_not_hidden():
    """Double the crew without resizing: the model must show spills, blocking or shortfalls."""
    p = design(days=200, steady_days=60, crew=20)
    _, r, _ = run_instrumented(p)
    trouble = (r["overflow_L"] > 0 or r["urine_overflow_L"] > 0 or r["ad1_blocked_h"] > 0
               or r["water_short_L"] > 0 or r["o2_coverage"] < p.o2_target)
    assert trouble


def test_no_consumables_no_consumable_methane():
    p = design(days=150, steady_days=60, tp_kg_cmd=0.0, wipe_kg_cmd=0.0, pha_kg_cmd=0.0)
    _, r, _ = run_instrumented(p)
    assert r["ch4_cellulose_m3_d"] == 0 and r["ch4_pha_m3_d"] == 0
    assert r["cons_ad_kg_d"] == 0
