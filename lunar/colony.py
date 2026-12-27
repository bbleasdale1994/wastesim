"""
colony.py - run one module and scale it to the whole colony
=============================================================
    python colony.py                          10,000 people in modules of 100 (default)
    python colony.py --pop 5000 --module 250  other sizes
    python colony.py --set ch4_burn=none --set site_lit_frac=0.94    change any LunarParams field

Writes lunar_results.json (every number) and lunar_report.md (the summary table) next to this file.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np                                            # noqa: E402
from lunar_sim import run_module, CH4_KG_PER_M3, LCH4_KG_PER_L   # noqa: E402
from lunar_params import base_from_reference                  # noqa: E402


def _coerce(v: str):
    for f in (int, float):
        try:
            return f(v)
        except ValueError:
            pass
    return {"true": True, "false": False}.get(v.lower(), v)


def run_colony(pop=10000, module_crew=100, **over):
    p = base_from_reference(colony_pop=pop, module_crew=module_crew, **over)
    t0 = time.time()
    df, lf, r = run_module(p)
    k = pop / module_crew                                     # modules (fractional, so totals match pop)
    col = colony_totals(r, k, pop)
    return dict(params=dict(colony_pop=pop, module_crew=module_crew, **over), module=_clean(r),
                colony=col, run_s=time.time() - t0), df, lf


def _clean(r):
    return {k: (float(v) if isinstance(v, (np.floating, np.integer, float, int)) and not isinstance(v, bool) else v)
            for k, v in r.items() if not isinstance(v, (dict, list))}


def colony_totals(r, k, pop):
    g = lambda key: float(r[key]) * k
    ch4_fuel_kg_d = g("ch4_fuel_kg_d")
    return dict(
        people=pop, modules=k,
        growing_area_m2=g("gh_area_m2"), growing_area_m2_per_person=float(r["gh_area_m2_per_person"]),
        food_self_sufficiency=float(r["food_self_sufficiency"]),
        crop_food_t_d=g("crop_edible_kg_d") / 1000, crop_residue_t_d=g("crop_inedible_kg_d") / 1000,
        shipped_food_t_d=g("shipped_food_kg_d") / 1000,
        crop_o2_t_d=g("crop_o2_kg_d") / 1000, algae_o2_t_d=g("o2_algae_kg_d") / 1000,
        o2_use_t_d=g("o2_demand_kg_d") / 1000,
        o2_surplus_t_d=g("o2_surplus_kg_d") / 1000, o2_shortfall_t_d=g("o2_shortfall_kg_d") / 1000,
        co2_import_t_d=g("co2_import_kg_d") / 1000,
        ch4_made_m3_d=g("ch4_made_m3_d"), ch4_made_t_yr=g("ch4_made_m3_d") * CH4_KG_PER_M3 * 365 / 1000,
        ch4_burned_for_co2_m3_d=g("ch4_burned_m3_d"),
        ch4_fuel_t_yr=ch4_fuel_kg_d * 365 / 1000, ch4_fuel_liquid_L_d=ch4_fuel_kg_d / LCH4_KG_PER_L,
        ch4_residue_m3_d=g("ch4_crop_residue_m3_d"), ch4_feces_m3_d=g("ch4_feces_m3_d"),
        ch4_paper_m3_d=g("ch4_paper_wipes_m3_d"), ch4_pha_m3_d=g("ch4_pha_m3_d"),
        ch4_food_waste_m3_d=g("ch4_food_waste_m3_d"), ch4_algae_m3_d=g("ch4_algae_m3_d"),
        transpiration_m3_d=g("transpiration_L_d") / 1000,
        water_makeup_m3_d=g("water_makeup_L_d") / 1000, water_out_m3_d=g("water_out_L_d") / 1000,
        food_water_m3_d=g("food_water_to_crew_L_d") / 1000,
        crop_n_kg_d=g("crop_n_uptake_kg_d"), n_import_kg_d=g("n_import_kg_d"), n_lost_kg_d=g("n_lost_g_d") / 1000,
        biochar_burned_t_d=g("char_burned_kg_d") / 1000,
        power_avg_mw=g("gen_kw") / 1000, nuclear_mw=g("nuclear_kw") / 1000, solar_mw=g("solar_kw") / 1000,
        battery_mwh=g("battery_kwh") / 1000, grow_light_mw=g("gh_led_kw") / 1000, algae_led_mw=g("algae_led_kw") / 1000,
        solar_spilled_mw=g("spill_kw") / 1000, unmet_mw=g("unmet_kw") / 1000,
        crop_light_delivered=float(r["crop_light_delivered"]), crop_dim_hours_frac=float(r["crop_dim_hours_frac"]),
        sunlit_frac=float(r["sunlit_frac"]),
        heat_reject_mw=g("heat_reject_kw") / 1000,
        mass_power_plant_t=g("mass_power_plant_kg") / 1000, mass_nuclear_t=g("mass_nuclear_kg") / 1000,
        mass_solar_t=g("mass_solar_kg") / 1000, mass_battery_t=g("mass_battery_kg") / 1000,
        mass_greenhouse_t=g("mass_greenhouse_kg") / 1000, mass_gh_volume_t=g("mass_gh_volume_kg") / 1000,
        mass_radiators_t=g("mass_radiators_kg") / 1000, mass_waste_loop_esm_t=g("esm_kg") / 1000,
    )


def summary_rows(out) -> list:
    """(label, colony value, one-module value) rows for the report and the app."""
    c, m = out["colony"], out["module"]
    rows = [
        ("**Food**", "", ""),
        ("Growing area (canopy)", f"{c['growing_area_m2']:,.0f} m² ({c['growing_area_m2_per_person']:.0f} m²/person)", f"{m['gh_area_m2']:,.0f} m²"),
        ("Floor it stands on",
         f"{m['gh_floor_m2'] * c['modules']:,.0f} m² "
         f"({m['gh_floor_m2'] * c['modules'] / c['people']:.0f} m²/person, "
         f"{m['gh_tiers_effective']:.2f} tiers)",
         f"{m['gh_floor_m2']:,.0f} m²"),
        ("Growing volume", f"{m['gh_volume_m3'] * c['modules']:,.0f} m³",
         f"{m['gh_volume_m3']:,.0f} m³"),
        ("Greenhouse hardware: launched / made on site",
         f"{m['mass_greenhouse_kg'] * c['modules'] / 1e6:,.1f} / "
         f"{m['mass_greenhouse_local_kg'] * c['modules'] / 1e6:,.1f} kt",
         f"{m['mass_greenhouse_kg'] / 1000:,.0f} / {m['mass_greenhouse_local_kg'] / 1000:,.0f} t"),
        ("Food grown here (share of calories)", f"{c['food_self_sufficiency']*100:.0f} %", ""),
        ("Edible crops / crop residue", f"{c['crop_food_t_d']:.1f} / {c['crop_residue_t_d']:.1f} t dry/day",
         f"{m['crop_edible_kg_d']:.0f} / {m['crop_inedible_kg_d']:.0f} kg/day"),
        ("**Oxygen**", "", ""),
        ("Made by crops / algae", f"{c['crop_o2_t_d']:.1f} / {c['algae_o2_t_d']:.2f} t/day", f"{m['crop_o2_kg_d']:.0f} / {m['o2_algae_kg_d']:.1f} kg/day"),
        ("Used by crew + nitrification", f"{c['o2_use_t_d']:.1f} t/day", f"{m['o2_demand_kg_d']:.0f} kg/day"),
        ("Surplus (sunlit) / shortfall (eclipses)", f"{c['o2_surplus_t_d']:.1f} / {c['o2_shortfall_t_d']:.1f} t/day",
         f"{m['o2_surplus_kg_d']:.0f} / {m['o2_shortfall_kg_d']:.0f} kg/day"),
        ("**Carbon**", "", ""),
        ("Methane made", f"{c['ch4_made_m3_d']:,.0f} m³/day ({c['ch4_made_t_yr']:,.0f} t/yr)", f"{m['ch4_made_m3_d']:.1f} m³/day"),
        ("  burned to give crops CO₂", f"{c['ch4_burned_for_co2_m3_d']:,.0f} m³/day", f"{m['ch4_burned_m3_d']:.1f} m³/day"),
        ("  left as fuel", f"{c['ch4_fuel_t_yr']:,.0f} t/yr ({c['ch4_fuel_liquid_L_d']:,.0f} L/day liquid)", f"{m['ch4_fuel_kg_d']:.1f} kg/day"),
        ("Methane by source: crop residue / PHA / paper / feces / food waste / algae",
         f"{c['ch4_residue_m3_d']:,.0f} / {c['ch4_pha_m3_d']:,.0f} / {c['ch4_paper_m3_d']:,.0f} / {c['ch4_feces_m3_d']:,.0f} / "
         f"{c['ch4_food_waste_m3_d']:,.0f} / {c['ch4_algae_m3_d']:,.0f} m³/day", ""),
        ("Surplus biochar burned to CO₂", f"{c['biochar_burned_t_d']:.1f} t/day", f"{m['char_burned_kg_d']:.0f} kg/day"),
        ("CO₂ imported", f"{c['co2_import_t_d']:.2f} t/day", f"{m['co2_import_kg_d']:.1f} kg/day"),
        ("**Water**", "", ""),
        ("Crop transpiration (recovered)", f"{c['transpiration_m3_d']:,.0f} m³/day", f"{m['transpiration_L_d']/1000:.0f} m³/day"),
        ("Make-up in / surplus out", f"{c['water_makeup_m3_d']:.0f} / {c['water_out_m3_d']:.0f} m³/day",
         f"{m['water_makeup_L_d']:.0f} / {m['water_out_L_d']:.0f} L/day"),
        ("Water in fresh food to crew", f"{c['food_water_m3_d']:.0f} m³/day", f"{m['food_water_to_crew_L_d']:.0f} L/day"),
        ("**Nitrogen**", "", ""),
        ("Crop uptake / imported / lost", f"{c['crop_n_kg_d']:,.0f} / {c['n_import_kg_d']:.1f} / {c['n_lost_kg_d']:.1f} kg N/day",
         f"{m['crop_n_uptake_kg_d']:.1f} / {m['n_import_kg_d']:.2f} / {m['n_lost_g_d']/1000:.2f} kg/day"),
        ("**Power (Shackleton rim)**", "", ""),
        ("Average generation", f"{c['power_avg_mw']:.0f} MW", f"{m['gen_kw']:,.0f} kW"),
        ("  grow lights / algae LEDs (at full light)", f"{c['grow_light_mw']:.0f} / {c['algae_led_mw']:.1f} MW", ""),
        ("Fission / solar / battery", f"{c['nuclear_mw']:.0f} MW / {c['solar_mw']:.0f} MW / {c['battery_mwh']:,.0f} MWh",
         f"{m['nuclear_kw']:.0f} kW / {m['solar_kw']:.0f} kW / {m['battery_kwh']:,.0f} kWh"),
        ("Site sunlit share", f"{c['sunlit_frac']*100:.0f} %", ""),
        ("Grow light delivered (hours dimmed)", f"{c['crop_light_delivered']*100:.0f} % ({c['crop_dim_hours_frac']*100:.0f} % of hours)", ""),
        ("Solar spilled (batteries full)", f"{c['solar_spilled_mw']:.0f} MW avg", ""),
        ("Heat to reject", f"{c['heat_reject_mw']:.0f} MW", ""),
        ("**Mass (t)**", "", ""),
        ("Power plant: fission / solar / battery", f"{c['mass_nuclear_t']:,.0f} / {c['mass_solar_t']:,.0f} / {c['mass_battery_t']:,.0f}", ""),
        ("Radiators", f"{c['mass_radiators_t']:,.0f}", ""),
        ("Greenhouse hardware / its pressurized volume", f"{c['mass_greenhouse_t']:,.0f} / {c['mass_gh_volume_t']:,.0f}", ""),
        ("Waste loop (tanks, algae reactor, liquids, volume)", f"{c['mass_waste_loop_esm_t']:,.0f}", ""),
    ]
    return rows


def report_md(out) -> str:
    c = out["colony"]
    pop = c["people"]
    rows = summary_rows(out)
    lines = [f"# Lunar colony: {pop:,} people in {c['modules']:.0f} modules of {out['params']['module_crew']}",
             "", "Steady state over the last simulated year.", "",
             "| | Colony | One module |", "|---|---|---|"]
    lines += [f"| {a} | {b} | {d} |" for a, b, d in rows]
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pop", type=int, default=10000)
    ap.add_argument("--module", type=int, default=100)
    ap.add_argument("--set", action="append", default=[], help="field=value (any LunarParams field)")
    ap.add_argument("--out", default=HERE)
    a = ap.parse_args()
    over = {}
    for kv in a.set:
        k, v = kv.split("=", 1)
        over[k] = _coerce(v)
    out, df, lf = run_colony(a.pop, a.module, **over)
    with open(os.path.join(a.out, "lunar_results.json"), "w") as f:
        json.dump(out, f, indent=1, default=float)
    md = report_md(out)
    with open(os.path.join(a.out, "lunar_report.md"), "w") as f:
        f.write(md)
    print(md)
    print(f"(module run took {out['run_s']:.0f} s)")


if __name__ == "__main__":
    main()
