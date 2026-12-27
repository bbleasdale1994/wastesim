"""
M.A.R.S. (Microbial Assisted Recycling System) - lunar colony variant, Streamlit app
Run locally from the repository root:  streamlit run lunar/lunar_app.py
One module of the colony is simulated hour by hour (crops, waste loop, algae, power); the colony is that
module times the number of modules. See lunar/README_LUNAR.md for the model and its sources.
"""
import json
import os
import sys

import numpy as np
import pandas as pd
import streamlit as st

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

from app_core import DEFAULTS, DEFAULT_DIR, key, run_settings, est_seconds, load_default   # noqa: E402
from colony import summary_rows                                                            # noqa: E402
from crops import DEFAULT_DIET, DEFAULT_VEG_G_FRESH                                        # noqa: E402

st.set_page_config(page_title="M.A.R.S. Lunar Colony", layout="wide")
C = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
NICE = {"wheat": "Wheat", "white_potato": "Potato", "sweet_potato": "Sweet potato", "rice": "Rice",
        "soybean": "Soybean", "peanut": "Peanut", "dry_bean": "Dry bean", "lettuce": "Lettuce", "tomato": "Tomato"}
CH4_MODES = {"as_needed": "Burn only when crops need CO₂", "none": "Keep it all as fuel",
             "all": "Burn it all in a fuel cell"}
HAVE_DEFAULT = os.path.exists(os.path.join(DEFAULT_DIR, "results.json"))


@st.cache_data(show_spinner=False, max_entries=6)
def simulate(settings_key: str):
    return run_settings(json.loads(settings_key))


@st.cache_data(show_spinner=False)
def default_run():
    return load_default()


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
st.markdown("#### M.A.R.S. · Lunar Colony")
st.markdown("##### Microbial Assisted Recycling System · Shackleton rim")
st.caption("Crops, waste recycling, algae and power for a lunar colony. One module is simulated hour by hour "
           "for the run; the colony is that module times the number of modules. Results average the last "
           "simulated year.")

# Streamlit Cloud re-runs this file when it pulls new code but keeps the modules
# it imports, so a setting added in the same push is missing from DEFAULTS until
# the app is rebooted. Say so rather than failing with a bare KeyError.
_needed = ("regolith_share", "shallow_system")
_missing = [k for k in _needed if k not in DEFAULTS]
if _missing:
    st.error(
        "This app is running new code against an older copy of `app_core.py` still "
        f"held in memory, so {len(_missing)} setting(s) are missing: "
        f"`{'`, `'.join(_missing)}`.\n\n"
        "**Reboot the app to fix it:** Manage app (bottom right) \u2192 \u22ee \u2192 Reboot."
    )
    st.stop()

with st.sidebar:
    with st.form("settings"):
        st.markdown("**Colony**")
        pop = st.number_input("People", min_value=100, max_value=200000, value=DEFAULTS["pop"], step=500)
        module = st.select_slider("People per module", [20, 50, 100, 200, 250, 500], value=DEFAULTS["module"],
                                  help="One module (habitat + greenhouse + waste loop) is simulated in full. "
                                       "Bigger modules take longer to run; per-person results barely change.")
        years = st.select_slider("Years simulated", [1, 2, 3], value=DEFAULTS["years"],
                                 help="Crops reach steady harvests after about 5 months. Results average the last "
                                      "year (the last 6 months of a 1-year run, which still includes some start-up).")
        st.markdown("**Site & power**")
        lit = st.slider("Sunlit share of the year", 0.80, 0.95, DEFAULTS["site_lit_frac"], 0.01,
                        help="Best single point near Shackleton's rim: 86 %. Two linked points: 94 %.")
        night = st.slider("Longest night (hours)", 24, 150, int(DEFAULTS["site_max_night_h"]), 4,
                          help="NASA's BEACON study assumed 100 h; the best LOLA site is ~36 h.")
        start = st.radio("Start in", ["summer", "winter"], horizontal=True)
        nuc = st.slider("Fission share of average power", 0.0, 1.0, DEFAULTS["nuc_frac"], 0.05,
                        help="1.0 = nuclear only (no solar or battery). Fission never goes below the critical load.")
        bat = st.slider("Battery (hours of the solar share)", 0, 120, int(DEFAULTS["battery_h"]), 4)
        st.markdown("**Greenhouse**")
        ppe = st.slider("Grow-light efficacy (µmol/J)", 2.5, 4.0, DEFAULTS["gh_ppe"], 0.1,
                        help="Best fixtures today 3.4–3.7 µmol/J.")
        ppf = st.slider("Crop light level (× nominal)", 0.6, 1.3, DEFAULTS["gh_ppf_scale"], 0.05)
        co2 = st.slider("Greenhouse CO₂ (ppm)", 600, 1300, int(DEFAULTS["gh_co2_ppm"]), 50,
                        help="Crop model is calibrated at 1,200 ppm and valid from 330 to 1,300.")
        food = st.slider("Share of food grown here", 0.0, 1.0, DEFAULTS["crop_food_frac"], 0.05)
        shallow = st.selectbox(
            "Hydroponic method", ["nft", "dwc", "aeroponic", "deep_bed"],
            index=["nft", "dwc", "aeroponic", "deep_bed"].index(DEFAULTS["shallow_system"]),
            format_func=lambda k: {"nft": "NFT film channels (6 tiers)",
                                   "dwc": "Deep water culture (4 tiers)",
                                   "aeroponic": "Aeroponic mist (8 tiers)",
                                   "deep_bed": "Shallow substrate bed (2 tiers)"}[k],
            help="Used for grains, leaves and legumes. Potatoes, sweet potatoes and peanuts "
                 "always get a deep bed - they will not crop in a film channel.")
        reg = st.slider("Share of canopy in regolith beds", 0.0, 0.5,
                        DEFAULTS["regolith_share"], 0.01,
                        help="Flat field growing in processed regolith. The medium is made on "
                             "site so it launches almost nothing, but it is single-tier, "
                             "thirsty, and yields about a fifth less than hydroponics.")
        with st.expander("Diet: share of staple calories"):
            diet = {k: st.slider(NICE[k], 0.0, 0.6, float(v), 0.02, key=f"diet_{k}") for k, v in DEFAULT_DIET.items()}
            veg = {k: st.slider(f"{NICE[k]} (g fresh/person/day)", 0, 300, int(v), 10, key=f"veg_{k}")
                   for k, v in DEFAULT_VEG_G_FRESH.items()}
        st.markdown("**Carbon & algae**")
        ch4 = st.selectbox("Methane use", list(CH4_MODES), format_func=CH4_MODES.get)
        char = st.checkbox("Burn surplus biochar back to CO₂", value=True,
                           help="Carbon is scarce on the Moon; biochar the digesters don't need is burned to "
                                "feed the crops.")
        alg = st.slider("Algae LED power per person (kW)", 0.0, 2.0, DEFAULTS["algae_led_kw_per_person"], 0.1,
                        help="The algae now supply a protein supplement; crops make the O₂.")
        go = st.form_submit_button("Run simulation", type="primary", width="stretch")

if sum(diet.values()) <= 0:
    diet = dict(DEFAULT_DIET)
settings = dict(pop=int(pop), module=int(module), years=int(years), site_lit_frac=float(lit),
                site_max_night_h=float(night), season_start=start, nuc_frac=float(nuc), battery_h=float(bat),
                gh_ppe=float(ppe), gh_ppf_scale=float(ppf), gh_co2_ppm=float(co2), crop_food_frac=float(food),
                ch4_burn=ch4, char_burn_surplus=bool(char), algae_led_kw_per_person=float(alg),
                regolith_share=float(reg), shallow_system=shallow,
                diet={k: float(v) for k, v in diet.items()}, veg_g_fresh={k: float(v) for k, v in veg.items()})


if go:
    if key(settings) == key(DEFAULTS) and HAVE_DEFAULT:
        st.session_state["res"] = (*default_run(), settings)
    else:
        with st.spinner(f"Simulating a {module}-person module for {years} year(s), about "
                        f"{est_seconds(settings):.0f} s here (longer on a busy server)…"):
            try:
                st.session_state["res"] = (*simulate(key(settings)), settings)
            except Exception as e:                                  # show, don't crash the page
                st.error(f"The simulation stopped: {e}")
if "res" not in st.session_state:
    if HAVE_DEFAULT:
        st.session_state["res"] = (*default_run(), dict(DEFAULTS))
    else:
        st.info("Choose settings and press **Run simulation**.")
        st.stop()

out, db, dl, shown = st.session_state["res"]
c, m = out["colony"], out["module"]
if key(shown) != key(settings) and not go:
    st.warning("The sidebar has changed since this run. Press **Run simulation** to update the results.")

# ---------------------------------------------------------------------------
# Headline numbers
# ---------------------------------------------------------------------------
st.markdown(f"**{c['people']:,.0f} people** in {c['modules']:.0f} modules of {out['params']['module_crew']} · "
            f"methane use: {CH4_MODES[shown.get('ch4_burn', 'as_needed')].lower()}")
k = st.columns(6)
k[0].metric("Average power", f"{c['power_avg_mw']:,.0f} MW", help="All loads: grow lights, algae LEDs, cooling, waste loop.")
k[1].metric("Growing area", f"{c['growing_area_m2_per_person']:.0f} m²", help=f"Per person; {c['growing_area_m2']:,.0f} m² in total")
k[2].metric("Food grown here", f"{c['food_self_sufficiency']*100:.0f} %", help="Share of the crew's calories")
k[3].metric("O₂ from crops", f"{c['crop_o2_t_d']:.1f} t/day", help=f"Crew + nitrification use {c['o2_use_t_d']:.1f} t/day")
k[4].metric("Methane fuel left", f"{c['ch4_fuel_t_yr']:,.0f} t/yr",
            help=f"{c['ch4_made_t_yr']:,.0f} t/yr made; the rest burned so the crops have CO₂")
k[5].metric("CO₂ imported", f"{c['co2_import_t_d']:.2f} t/day",
            help="Carbon the loop could not supply. The Moon has almost no carbon, so this would come from Earth.")

tabs = st.tabs(["Summary", "Food & crops", "Gases & carbon", "Power", "Methane", "Water & nitrogen",
                "Module design", "About"])

# ---- summary --------------------------------------------------------------------------------------------
with tabs[0]:
    rows = summary_rows(out)
    tbl = pd.DataFrame(rows, columns=["", "Colony", "One module"])
    tbl[""] = tbl[""].str.replace("**", "", regex=False)
    st.dataframe(tbl, hide_index=True, width="stretch", height=min(40 * len(tbl), 1200))
    # compared with the 10-crew design multiplied up
    try:
        with open(os.path.join(ROOT, "best_design.json")) as f:
            ref = json.load(f)["results"]
        f10 = c["people"] / 10
        cmp_ = pd.DataFrame([
            ("Food", f"{ref['algae_eaten_g_cmd'] * c['people'] / 1e6:.1f} t/day algae (supplement)",
             f"{c['crop_food_t_d']:.1f} t/day crops + algae"),
            ("O₂ made", f"{ref['o2_algae_kg_d'] * f10 / 1000:.1f} t/day", f"{c['crop_o2_t_d'] + c['algae_o2_t_d']:.1f} t/day"),
            ("Methane made", f"{ref['ch4_m3_d'] * f10:,.0f} m³/day", f"{c['ch4_made_m3_d']:,.0f} m³/day"),
            ("Power", f"{ref['avg_kW'] * f10 / 1000:.0f} MW", f"{c['power_avg_mw']:.0f} MW"),
        ], columns=["", "10-crew ship design × " + f"{f10:,.0f}", "Lunar colony sim"])
        st.markdown("**Compared with the 10-crew ship design multiplied up**")
        st.dataframe(cmp_, hide_index=True, width="stretch")
    except (OSError, KeyError):
        pass
    st.download_button("Download all results (JSON)", json.dumps(out, indent=1, default=float),
                       file_name="lunar_results.json", mime="application/json")

# ---- food -------------------------------------------------------------------------------------------------
with tabs[1]:
    a, b = st.columns(2)
    areas = {NICE[k[5:-3]]: v / m["module_crew"] for k, v in m.items() if k.startswith("area_") and k.endswith("_m2")}
    with a:
        st.markdown("Growing area per person by crop (m²)")
        st.bar_chart(pd.Series(areas, name="m² per person"), color=C[2], horizontal=True)
    with b:
        dl2 = dl.copy()
        dl2["Grown (kcal/person/day)"] = dl2["cum_crop_kcal_eaten"].diff() / m["module_crew"]
        dl2["Shipped (kcal/person/day)"] = dl2["cum_food_import_kcal"].diff() / m["module_crew"]
        st.markdown("Crew calories: grown here vs shipped (start-up uses shipped food until harvests begin)")
        st.line_chart(dl2.iloc[1:], x="day", y=["Grown (kcal/person/day)", "Shipped (kcal/person/day)"], color=C[:2])
    st.markdown("##### How the growing area is built")
    g = st.columns(5)
    g[0].metric("Canopy", f"{m['gh_canopy_m2']:,.0f} m²")
    g[1].metric("Floor taken", f"{m['gh_floor_m2']:,.0f} m²", f"{m['gh_tiers_effective']:.2f} tiers")
    g[2].metric("Pressurised volume", f"{m['gh_volume_m3']:,.0f} m³")
    g[3].metric("Launched hardware", f"{m['mass_greenhouse_kg'] / 1000:,.1f} t")
    g[4].metric("Made on site", f"{m['mass_greenhouse_local_kg'] / 1000:,.1f} t",
                f"{m['gh_regolith_share'] * 100:.0f} % in regolith")
    st.caption(f"Stacked hydroponics put {m['gh_tiers_effective']:.2f} tiers of canopy over every "
               f"square metre of floor. Standing nutrient solution is "
               f"{m['gh_solution_L']:,.0f} L, and the circulation pumps, aerators and misters draw "
               f"{m['gh_aux_kw']:,.1f} kW on top of the grow lights. Regolith beds are single-tier "
               "and their medium is processed on site, so they trade floor area and yield for "
               "launch mass.")

    a, b = st.columns(2)
    with a:
        st.markdown("Crop food in store, module (kg dry)")
        st.line_chart(dl.rename(columns={"crop_food_kg": "kg dry"}), x="day", y="kg dry", color=C[0])
    with b:
        st.markdown("Standing crop biomass, module (kg dry)")
        st.line_chart(dl.rename(columns={"standing_crop_kg": "kg dry"}), x="day", y="kg dry", color=C[2])
    st.caption(f"Edible harvest {m['crop_edible_kg_d'] / m['module_crew'] * 1000:.0f} g dry/person/day; inedible "
               f"residue {m['crop_inedible_kg_d'] / m['module_crew'] * 1000:.0f} g/person/day goes to the digesters.")

# ---- gases ---------------------------------------------------------------------------------------------------
with tabs[2]:
    a, b = st.columns(2)
    g = dl.merge(db[["day", "o2_demand_kg_d", "o2_algae_kg_d"]], on="day", how="left")
    with a:
        st.markdown("O₂ made by crops vs used by crew and nitrification, module (kg/day)")
        st.line_chart(g.rename(columns={"crop_o2_kg_d": "Crops", "o2_demand_kg_d": "Crew + nitrification"}),
                      x="day", y=["Crops", "Crew + nitrification"], color=C[:2])
    with b:
        st.markdown("O₂ store, module (kg) — runs down in eclipses")
        st.line_chart(dl.rename(columns={"o2_store": "kg O₂"}), x="day", y="kg O₂", color=C[0])
    a, b = st.columns(2)
    with a:
        st.markdown("CO₂ store, module (kg)")
        st.line_chart(dl.rename(columns={"co2_store": "kg CO₂"}), x="day", y="kg CO₂", color=C[1])
    with b:
        st.markdown("CO₂ imported and methane burned for CO₂, module (running totals)")
        g2 = dl.rename(columns={"cum_co2_import": "CO₂ imported (kg)", "cum_ch4_burned": "Methane burned (m³)"})
        st.line_chart(g2, x="day", y=["CO₂ imported (kg)", "Methane burned (m³)"], color=C[2:4])
    st.caption("Crops fix about three times the CO₂ the crew breathes out (their inedible half has to grow too), so "
               "the colony runs short of carbon before it runs short of oxygen. Methane and biochar are its carbon "
               "store: methane sold or kept as fuel has to be replaced with imported carbon.")

# ---- power ---------------------------------------------------------------------------------------------------
with tabs[3]:
    a, b = st.columns(2)
    p2 = dl.rename(columns={"gen_kW": "Generation", "solar_kW": "Solar", "bat_out_kW": "From battery",
                            "spill_kW": "Spilled"})
    with a:
        st.markdown("Module power, daily average (kW)")
        st.line_chart(p2, x="day", y=["Generation", "Solar", "From battery", "Spilled"], color=C[:4])
    with b:
        st.markdown("Battery charge (daily mean and lowest)")
        st.line_chart(dl.rename(columns={"soc": "Mean", "soc_min": "Lowest"}), x="day", y=["Mean", "Lowest"],
                      color=C[:2])
    a, b = st.columns(2)
    with a:
        st.markdown("Sunlight on the arrays (share of each day)")
        st.area_chart(dl.rename(columns={"sun": "sunlit share"}), x="day", y="sunlit share", color=C[3])
    with b:
        st.markdown("Grow light and algae light delivered (share of full)")
        st.line_chart(dl.rename(columns={"f_crop": "Grow lights", "f_alg": "Algae LEDs"}), x="day",
                      y=["Grow lights", "Algae LEDs"], color=C[2:4])
    st.caption(f"Fission {c['nuclear_mw']:.0f} MW, solar {c['solar_mw']:.0f} MW, battery {c['battery_mwh']:,.0f} MWh "
               f"for the colony. Grow lights got {c['crop_light_delivered']*100:.0f} % of full light; they were "
               f"dimmed in {c['crop_dim_hours_frac']*100:.0f} % of hours, all in eclipses.")

# ---- methane --------------------------------------------------------------------------------------------------
with tabs[4]:
    a, b = st.columns(2)
    src = pd.Series({"Crop residue": c["ch4_residue_m3_d"], "PHA containers": c["ch4_pha_m3_d"],
                     "Paper & wipes": c["ch4_paper_m3_d"], "Feces": c["ch4_feces_m3_d"],
                     "Food waste": c["ch4_food_waste_m3_d"], "Algae": c["ch4_algae_m3_d"]}, name="m³/day")
    with a:
        st.markdown("Colony methane by source (m³/day)")
        st.bar_chart(src, color=C[0], horizontal=True)
    with b:
        st.markdown("Module methane made per day (m³)")
        st.line_chart(db.rename(columns={"ch4_m3_d": "m³/day"}), x="day", y="m³/day", color=C[1])
    st.caption(f"{c['ch4_made_t_yr']:,.0f} t/yr made, {c['ch4_burned_for_co2_m3_d']:,.0f} m³/day burned to give the "
               f"crops CO₂, {c['ch4_fuel_t_yr']:,.0f} t/yr left as fuel ({c['ch4_fuel_liquid_L_d']:,.0f} L/day as liquid).")

# ---- water & N ----------------------------------------------------------------------------------------------------
with tabs[5]:
    a, b = st.columns(2)
    with a:
        st.markdown("Crop transpiration, module (L/day) — recovered by the dehumidifiers")
        st.line_chart(dl.rename(columns={"transp_L_d": "L/day"}), x="day", y="L/day", color=C[0])
    with b:
        st.markdown("Nitrogen in the hydroponic solution (g/L)")
        st.line_chart(dl.rename(columns={"hydro_N_g_L": "g N/L"}), x="day", y="g N/L", color=C[2])
    st.markdown("**Other elements**")
    st.caption("Sodium, potassium, phosphorus, sulfur and the trace metals are tracked through the "
               "whole loop. Per module, per day.")
    e1, e2, e3 = st.columns(3)
    e1.metric("Fertilizer N-P-K", m["fert_NPK"], help="grams per day of each element")
    e2.metric("H₂S in the biogas", f"{m['h2s_biogas_ppm']:,.0f} ppm",
              help="A fuel cell needs single-digit ppm, so the biogas would need scrubbing before it "
                   "could be burned for power.")
    e3.metric("Sodium in the culture", f"{m['pbr_Na_mg_L']:,.0f} mg/L",
              help="Sodium has no biological sink, so it concentrates until the brine processor purges it.")
    el = pd.DataFrame([(n, m[f"pbr_{k}_mg_L"] if u == "mg/L" else m[f"pbr_{k}_ug_L"], u,
                        m[f"{e}_supplement_g_d"] * c["modules"])
                       for n, k, u, e in [("Phosphate (as P)", "P", "mg/L", "p"),
                                          ("Potassium", "K", "mg/L", "k"),
                                          ("Sulfate (as S)", "S", "mg/L", "s"),
                                          ("Sodium", "Na", "mg/L", "na"),
                                          ("Iron", "Fe", "mg/L", "fe"),
                                          ("Molybdenum", "Mo", "µg/L", "mo")]
                       if f"{e}_supplement_g_d" in m],
                      columns=["Element", "In the algae tank", "Unit", "Colony must carry, g/day"])
    st.dataframe(el.round(3), hide_index=True, width="stretch")

    st.caption(f"Water make-up {c['water_makeup_m3_d']:.0f} m³/day in, surplus {c['water_out_m3_d']:.0f} m³/day out; "
               f"fresh food carries {c['food_water_m3_d']:.0f} m³/day to the crew. Crops take up "
               f"{c['crop_n_kg_d']:,.0f} kg N/day, recycled from urine and digested residue; "
               f"{c['n_lost_kg_d']:.1f} kg N/day is lost (mostly in biochar), which is the long-run fertilizer need.")

# ---- module design --------------------------------------------------------------------------------------------------
with tabs[6]:
    d = [("Urine hold", m["design_urine_vol"], "L"), ("Nitrification (each of 2)", m["design_nit_vol"], "L"),
         ("Digester stage 1 (each of 2)", m["design_ad1_vol"], "L"), ("Digester stage 2 (each of 2)", m["design_ad2_vol"], "L"),
         ("Recombination", m["design_rec_vol"], "L"), ("Hydroponic solution", m["design_hydro_L"], "L"),
         ("Algae culture", m["design_pbr_vol_L"], "L"), ("Algae LEDs", m["design_led_kw"], "kW"),
         ("Grow lights (at full light)", m["gh_led_kw"], "kW"), ("CO₂ store", m["design_co2_store_max_kg"], "kg"),
         ("O₂ store", m["design_o2_store_max_kg"], "kg"), ("Fission", m["nuclear_kw"], "kW"),
         ("Solar arrays", m["solar_kw"], "kW"), ("Battery", m["battery_kwh"], "kWh")]
    st.markdown(f"One module of {m['module_crew']} people")
    st.dataframe(pd.DataFrame([(a_, f"{v:,.0f} {u}") for a_, v, u in d], columns=["Part", "Size"]),
                 hide_index=True, width="stretch")
    st.caption("Tanks are the optimised 10-crew design scaled to the module's flows.")

# ---- about ------------------------------------------------------------------------------------------------------------
with tabs[7]:
    st.markdown("""
**How it works.** The 10-crew waste loop runs unchanged: urine nitrification, two-stage digestion, biochar and
the algae reactor. A greenhouse, a crew diet and a lunar power plant are added around it.

- **Crops** use NASA's Modified Energy Cascade model (BVAD Rev 2, 2022). Each crop is scaled once to NASA's
  nominal yields; the model then sets how growth responds to light, CO₂ and crop age.
- **Crop residue** goes to the digesters. Nitrogen comes back to the crops through the hydroponic solution.
- **Power** is fission + vertical solar + battery, run against an hourly Shackleton-rim sunlight pattern
  (86 % lit, 240-day summer, nights up to 100 h). Grow lights and algae LEDs dim when power runs short.
- **Carbon.** Methane is kept as fuel or burned so the crops have CO₂, depending on the setting. Surplus
  biochar and pyrolysis gas are burned back to CO₂. Any CO₂ still short is imported and counted.

**Not modelled yet:** phosphorus, potassium and sodium in the hydroponics; the crew's own drinking and
humidity water; 1/6 g effects; cheaper hardware at larger scale. O₂ runs short in eclipses and in surplus
when sunlit; a bigger O₂ store or O₂ from lunar soil would cover it.

Full model notes and sources: `lunar/README_LUNAR.md` in the repository.
""")
