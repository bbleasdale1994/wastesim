"""Level 8 - regression: catch unintended changes.

tests/reference/golden_results.json holds the key results of the current design from the last
time someone checked them and accepted them. Any later code change that moves these numbers fails
here, so a change is never silent. If the change was intended, accept it with:

    python validate.py --update-golden
"""
import json
import os

import pytest

from harness import GOLDEN_FILE

KEYS = ["o2_coverage", "o2_algae_kg_d", "ch4_m3_d", "ch4_total_m3", "biomass_kg_d", "algae_eaten_g_cmd",
        "water_out_L_d", "ad_feed_cn", "ad2_free_tan_g_L", "char_cake_g_d", "fert_N_g_d", "avg_kW",
        "esm_kg", "peak_liquid_L", "ch4_feces_m3_d", "ch4_algae_m3_d", "ch4_cellulose_m3_d", "ch4_pha_m3_d",
        "ch4_biochar_m3_d", "n_error_frac"]


def test_matches_golden(base):
    if not os.path.exists(GOLDEN_FILE):
        pytest.skip("no golden results yet: run  python validate.py --update-golden")
    gold = json.load(open(GOLDEN_FILE))["results"]
    r = base["res"]
    moved = {k: (gold[k], r[k]) for k in KEYS if k in gold
             and abs(r[k] - gold[k]) > 1e-6 * max(1.0, abs(gold[k]))}
    assert not moved, ("results changed since the golden file was accepted "
                       "(old, new):\n" + "\n".join(f"  {k}: {a:.6g} -> {b:.6g}" for k, (a, b) in moved.items()))
