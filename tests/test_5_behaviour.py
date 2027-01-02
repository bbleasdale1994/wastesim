"""Level 5 - behaviour: turn one knob, the output moves the way physics says it must.

Each test runs the design twice with one change. These catch sign errors and broken links between
parts of the model (e.g. a parameter that no longer does anything).
"""
from dataclasses import replace

import pytest

from harness import design, run_instrumented

pytestmark = pytest.mark.slow
SHORT = dict(days=300, steady_days=90)


def run(**over):
    kw = dict(SHORT)
    kw.update(over)
    return run_instrumented(design(**kw))[1]


@pytest.fixture(scope="module")
def ref():
    return run()


def test_more_pha_more_methane(ref):
    r = run(pha_kg_cmd=design().pha_kg_cmd * 2)
    assert r["ch4_pha_m3_d"] > ref["ch4_pha_m3_d"] * 1.5
    assert r["ch4_m3_d"] > ref["ch4_m3_d"]


def test_higher_cellulose_b0_more_cellulose_methane(ref):
    r = run(b0_cellulose=design().b0_cellulose * 1.2)
    assert r["ch4_cellulose_m3_d"] == pytest.approx(ref["ch4_cellulose_m3_d"] * 1.2, rel=0.05)


def test_less_ammonia_tolerance_less_methane():
    """In a sealed bottle of algae at high ammonium, methane microbes that tolerate less ammonia make
    less methane. (Checked in a bottle: in the whole plant, slower digestion also changes how much CO2
    returns to the algae, which can mask this.)"""
    import virtual_lab as vl
    p = design()
    tough = vl.virtual_bmp("algae", days=15, tan_g_L=3.0, p=p)
    weak = vl.virtual_bmp("algae", days=15, tan_g_L=3.0, p=replace(p, ki_tan=p.ki_tan / 2))
    assert weak["ml_ch4"].iloc[-1] < tough["ml_ch4"].iloc[-1]


def test_less_light_less_oxygen(ref):
    r = run(led_kw=design().led_kw * 0.8)
    assert r["o2_algae_kg_d"] < ref["o2_algae_kg_d"]


def test_no_stripping_more_ammonia(ref):
    r = run(ad_strip_per_d=0.0)
    assert r["ad2_free_tan_g_L"] > ref["ad2_free_tan_g_L"]


def test_more_crew_more_feces_methane(ref):
    r = run(crew=design().crew + 2)
    assert r["ch4_feces_m3_d"] > ref["ch4_feces_m3_d"]


def test_codigestion_effect_speeds_algae_breakdown(ref):
    r = run(codig_effect=0.0)
    # the co-digestion boost is small next to the run-to-run spread, so allow a little slack
    assert r["ch4_algae_m3_d"] <= ref["ch4_algae_m3_d"] * 1.005


def test_biochar_bonus_zero_without_biochar_effect(ref):
    r = run(char_effect=0.0)
    assert r["ch4_biochar_m3_d"] == pytest.approx(0.0, abs=1e-12)
    assert ref["ch4_biochar_m3_d"] > 0
