"""The lunar Streamlit app: it loads, runs, and the numbers on the page match the simulation."""
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
LUNAR = os.path.dirname(HERE)
sys.path.insert(0, LUNAR)
sys.path.insert(0, os.path.dirname(LUNAR))

from app_core import DEFAULTS, DEFAULT_DIR, key, load_default, run_settings   # noqa: E402

APP = os.path.join(LUNAR, "lunar_app.py")
st_testing = pytest.importorskip("streamlit.testing.v1")
AppTest = st_testing.AppTest


def _metrics(at):
    return {m.label: m.value for m in at.metric}


@pytest.fixture(scope="module")
def loaded():
    at = AppTest.from_file(APP, default_timeout=900).run()
    return at


def test_app_loads_without_error(loaded):
    assert not loaded.exception
    assert not loaded.error
    assert len(loaded.tabs) == 8


def test_default_run_is_stored_and_current():
    """The saved default must match today's model, or the app would open with stale numbers."""
    assert os.path.exists(os.path.join(DEFAULT_DIR, "results.json"))
    out, _, _ = load_default()
    assert key(out["settings"]) == key(DEFAULTS)
    fresh, _, _ = run_settings(DEFAULTS)
    for k in ("power_avg_mw", "ch4_fuel_t_yr", "crop_o2_t_d", "growing_area_m2", "co2_import_t_d"):
        assert out["colony"][k] == pytest.approx(fresh["colony"][k], rel=1e-6), k


def test_headline_numbers_match_the_simulation(loaded):
    out, _, _ = load_default()
    c = out["colony"]
    mt = _metrics(loaded)
    assert mt["Average power"] == f"{c['power_avg_mw']:,.0f} MW"
    assert mt["Methane fuel left"] == f"{c['ch4_fuel_t_yr']:,.0f} t/yr"
    assert mt["O₂ from crops"] == f"{c['crop_o2_t_d']:.1f} t/day"


def test_changing_settings_reruns_and_changes_results():
    at = AppTest.from_file(APP, default_timeout=900).run()
    before = _metrics(at)["Methane fuel left"]
    sliders = {s.label: s for s in at.select_slider}
    sliders["People per module"].set_value(20)
    sliders["Years simulated"].set_value(1)
    # by label, not by index: the sidebar gains selectboxes over time
    {s.label: s for s in at.selectbox}["Methane use"].set_value("none")
    at.button[0].click().run()
    assert not at.exception and not at.error
    assert _metrics(at)["Methane fuel left"] != before


def test_one_year_run_does_not_ask_for_more_days_than_it_has():
    s = dict(DEFAULTS, years=1, module=20, pop=200)
    out, db, dl = run_settings(s)
    assert out["colony"]["power_avg_mw"] > 0
    assert len(dl) >= 360
