"""
app_core.py - the parts of the lunar app that do not need Streamlit (so they can be tested and used to
pre-compute the default run):  python lunar/app_core.py   writes lunar/default_run/
"""
import json
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

import waste_sim as ws                                      # noqa: E402
from colony import run_colony                               # noqa: E402
from crops import (DEFAULT_DIET, DEFAULT_VEG_G_FRESH, GROW_SYSTEMS,   # noqa: E402
                   CROP_SYSTEM)

DEFAULT_DIR = os.path.join(HERE, "default_run")
DEFAULTS = dict(pop=10000, module=100, years=2, site_lit_frac=0.86, site_max_night_h=100.0, season_start="summer",
                nuc_frac=0.5, battery_h=24.0, gh_ppe=3.0, gh_ppf_scale=1.0, gh_co2_ppm=1200.0, crop_food_frac=1.0,
                ch4_burn="as_needed", char_burn_surplus=True, algae_led_kw_per_person=0.6,
                regolith_share=0.12, shallow_system="nft",
                diet={k: float(v) for k, v in DEFAULT_DIET.items()},
                veg_g_fresh={k: float(v) for k, v in DEFAULT_VEG_G_FRESH.items()})


def key(s: dict) -> str:
    """Canonical text of a settings dict (numbers as floats), for caching and comparison."""
    def norm(v):
        if isinstance(v, dict):
            return {k: norm(x) for k, x in v.items()}
        if isinstance(v, bool) or isinstance(v, str):
            return v
        return round(float(v), 6)
    return json.dumps({k: norm(v) for k, v in s.items()}, sort_keys=True)


def daily_lunar(lf: pd.DataFrame) -> pd.DataFrame:
    d = lf.copy()
    d["d"] = d["day"].astype(int)
    agg = {c: "last" for c in lf.columns if c != "day"}
    for c in ["gen_kW", "solar_kW", "bat_out_kW", "bat_in_kW", "spill_kW", "unmet_kW", "soc", "f_crop", "f_alg",
              "crit_kW", "sun"]:
        agg[c] = "mean"
    for c in ["crop_co2_kg_h", "crop_o2_kg_h", "transp_L_h", "crop_n_kg_h"]:
        agg[c] = "sum"
    out = d.groupby("d").agg(agg).reset_index().rename(columns={
        "d": "day", "crop_co2_kg_h": "crop_co2_kg_d", "crop_o2_kg_h": "crop_o2_kg_d", "transp_L_h": "transp_L_d",
        "crop_n_kg_h": "crop_n_kg_d"})
    out["soc_min"] = d.groupby("d")["soc"].min().values
    return out


def run_settings(s: dict):
    """Run the colony for app settings; returns (results dict, daily waste-loop table, daily lunar table)."""
    over = {k: v for k, v in s.items()
            if k not in ("pop", "module", "years", "shallow_system")}
    # one choice of hydroponic method for every crop that does not need a deep bed;
    # potatoes, sweet potatoes and peanuts keep their deep bed whatever is picked.
    pick = s.get("shallow_system")
    if pick:
        assign = {}
        for crop, default in CROP_SYSTEM.items():
            needs_depth = GROW_SYSTEMS[default]["deep"] or GROW_SYSTEMS[pick]["deep"]
            assign[crop] = default if needs_depth else pick
        over["grow_system"] = assign
    over["days"] = int(s["years"] * 365)
    over["steady_days"] = 365 if s["years"] >= 2 else 180          # 1-year runs: average the second half
    out, df, lf = run_colony(int(s["pop"]), int(s["module"]), **over)
    out["settings"] = s
    return out, ws.daily(df), daily_lunar(lf)


def est_seconds(s: dict) -> float:
    """Rough run time on this kind of machine (100-person module, 2 years ~35 s)."""
    return 35 * s["years"] / 2 * (0.25 + 0.75 * s["module"] / 100)


def save_default():
    out, db, dl = run_settings(DEFAULTS)
    os.makedirs(DEFAULT_DIR, exist_ok=True)
    with open(os.path.join(DEFAULT_DIR, "results.json"), "w") as f:
        json.dump(out, f, indent=1, default=float)
    db.drop(columns=["limit"], errors="ignore").to_csv(os.path.join(DEFAULT_DIR, "daily_waste_loop.csv.gz"),
                                                       index=False, float_format="%.6g")
    dl.to_csv(os.path.join(DEFAULT_DIR, "daily_lunar.csv.gz"), index=False, float_format="%.6g")


def load_default():
    with open(os.path.join(DEFAULT_DIR, "results.json")) as f:
        out = json.load(f)
    db = pd.read_csv(os.path.join(DEFAULT_DIR, "daily_waste_loop.csv.gz"))
    dl = pd.read_csv(os.path.join(DEFAULT_DIR, "daily_lunar.csv.gz"))
    return out, db, dl


if __name__ == "__main__":
    save_default()
    print("wrote", DEFAULT_DIR)
