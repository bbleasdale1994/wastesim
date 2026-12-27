"""
lunar_params.py - settings for the lunar colony sim (everything the 10-crew Params has, plus more)
===================================================================================================
One "module" is simulated hour by hour: a habitat of module_crew people with its own greenhouse,
waste loop and share of the colony power plant. The colony is n_modules identical modules.
(est.) marks engineering estimates; other numbers give their source.
"""
from __future__ import annotations

import json
import math
import os
import sys
from dataclasses import dataclass, field, fields, replace, asdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from params import Params  # noqa: E402

from crops import DEFAULT_DIET, DEFAULT_VEG_G_FRESH  # noqa: E402


@dataclass
class LunarParams(Params):
    # --- colony -------------------------------------------------------------------------------
    colony_pop: int = 10000
    module_crew: int = 100              # people per simulated module (one plant; colony = many modules)
    days: int = 730                     # 2 years: crops reach steady harvests by ~day 150
    steady_days: int = 365              # results averaged over the last lunar year-ish (includes a winter)
    mission_days: int = 365

    # --- greenhouse ------------------------------------------------------------------------------
    crop_food_frac: float = 1.0         # share of the non-algae diet grown here (rest is shipped food)
    diet: dict = field(default_factory=lambda: dict(DEFAULT_DIET))         # staple calorie shares
    veg_g_fresh: dict = field(default_factory=lambda: dict(DEFAULT_VEG_G_FRESH))
    area_margin: float = 0.10           # growing area above the exact calorie need
    gh_area: dict = field(default_factory=dict)   # m2 per crop; empty = sized from the diet
    gh_co2_ppm: float = 1200.0          # greenhouse CO2 setpoint (the MEC calibration point)
    gh_rh: float = 0.70
    gh_stagger_d: float = 7.0           # a new planting of each crop every N days
    gh_ppe: float = 3.0                 # grow-light efficacy, umol/J (best fixtures 3.4-3.7; Kusuma 2020)
    gh_delivery: float = 0.90           # share of LED photons reaching the canopy (est.)
    gh_ppf_scale: float = 1.0           # all crop light levels x this
    gh_aux_frac: float = 0.05           # fans, pumps, controls as a share of LED power (est.)
    gh_cool_cop: float = 5.0            # heat pump moving greenhouse heat to the radiators (est.)
    dark_resp_frac: float = 0.5         # share of crop respiration that continues with lights off (est.)
    gh_warm_start: bool = False         # start with crops at all ages (skips the start-up gap)
    condensate_recovery: float = 0.998  # transpired water recovered by the dehumidifiers (est.)
    regolith_share: float = 0.12        # share of the canopy grown in single-layer regolith beds
                                        # rather than stacked hydroponics. Regolith-based agriculture
                                        # is a secondary approach to hydroponics in the literature:
                                        # the substrate is free on site and supplies some iron,
                                        # potassium and magnesium, but it yields less and cannot stack.
    grow_system: dict = field(default_factory=dict)   # crop -> system override; empty uses CROP_SYSTEM
    hydro_n_set_g_L: float = 0.15       # nitrogen kept in the hydroponic solution, g N/L (~ 1/2 Hoagland)
    hydro_L_per_m2: float = -1.0        # < 0 = take it from the growing systems in use
    hydro_tds_max: float = 3.0          # salt limit in the nutrient solution, g/L (blowdown above) (est.)
    n_makeup: bool = True               # import N fertilizer when recycled N falls short (else crops N-limit)

    # --- crop residue and food waste -----------------------------------------------------------
    residue_to_ad: float = 1.0          # share of inedible biomass digested (rest dried and charred)
    residue_fast_frac: float = 0.30     # share of digestible residue that breaks down fast (sugars, protein) (est.)
    residue_hold_d: float = 3.0         # residue is shredded and fed over ~3 days (smooths harvest slugs)
    residue_char_yield: float = 0.30    # char per kg dry residue if pyrolysed (est.)
    foodwaste_b0: float = 0.40          # m3 CH4 / kg VS, food scraps (BMP ~0.4-0.45)
    foodwaste_vs: float = 0.92
    crop_food_buffer_d: float = 30.0    # stored food kept per crop; surplus beyond this goes to AD

    # --- algae -----------------------------------------------------------------------------------
    algae_led_kw_per_person: float = 0.6   # protein supplement only: crops make the O2 and most food

    # --- carbon & oxygen -----------------------------------------------------------------------------
    ch4_burn: str = "as_needed"         # "none" keep all methane; "as_needed" burn to hold the CO2
                                        # greenhouse supply; "all" burn everything (fuel cell)
    fc_eff: float = 0.50                # solid-oxide fuel cell electrical efficiency on methane (est.)
    pyro_gas_burn: bool = True          # pyrolysis gases burned in an afterburner -> CO2 for crops
    co2_makeup: bool = True             # import CO2 if burning methane cannot cover the crops (counts it)
    co2_buffer_d: float = 5.0           # CO2 store as days of crop uptake (compressed CO2 tank; avoids venting
                                        # CO2 during eclipses and importing it afterwards)
    co2_hold_frac: float = 0.5          # keep the CO2 store at least this full (burn methane / import to refill)
    char_burn_surplus: bool = True      # carbon is scarce on the Moon: biochar beyond the digester dose is
                                        # burned back to CO2 for the crops (O2 from the cabin / regolith ISRU)
    char_keep_d: float = 60.0           # biochar kept in store, as days of digester dosing
    char_c_frac: float = 0.75           # carbon in biochar (est.)
    water_hold_frac: float = 0.5        # internal water store kept at least this full by make-up from the
                                        # habitat water system / ice ISRU (counted)
    o2_store_max_kg: float = 30.0       # set by design_module from o2_buffer_d (the 10-crew web sim has no O2
    o2_store_init_kg: float = 15.0      # store; the lunar module keeps its own cabin + tank O2 buffer)
    o2_buffer_d: float = 7.0            # O2 store as days of crew use; above it O2 is surplus product
    burn_o2_reserve: float = 0.5        # never burn methane/char/pyrolysis gas below this share of the O2 store
    fiber_fermented: float = 0.60       # share of dietary fibre fermented in the gut (rest leaves in feces) (est.)
    fiber_feces_water: float = 3.0      # kg water carried per kg extra fecal fibre (est.)

    # --- site & power ---------------------------------------------------------------------------------
    site_lit_frac: float = 0.86         # Bussey 2010: best point at Shackleton rim; 0.94 for two linked sites
    site_summer_days: float = 240.0     # Mazarico 2011: continuous light ~240 d/yr at a rim location
    site_max_night_h: float = 100.0     # BEACON (NASA 2024) design assumption; Mazarico best site ~36 h
    season_start: str = "summer"        # "winter" to start at the hardest time
    nuclear_kw: float = -1.0            # < 0 = size automatically (per module)
    solar_kw: float = -1.0
    battery_kwh: float = -1.0
    nuc_frac: float = 0.50              # fission share of average load when sizing
    battery_h: float = 24.0             # battery holds this many hours of the solar share
    bat_eff_rt: float = 0.90
    bat_c_rate: float = 0.5
    bat_reserve: float = 0.20
    light_priority: str = "crops"       # which lights stay on first when power is short
    habitat_kw_per_person: float = 0.0  # other habitat loads (not this system) if you want them counted
    # masses
    nuc_kg_per_kw: float = 150.0        # NASA Fission Surface Power spec: under 6 t for 40 kWe
    solar_kg_per_kw: float = 25.0       # vertical array + mast (est.; VSAT-class)
    bat_kg_per_kwh: float = 5.0         # ~200 Wh/kg at pack level (est.)
    # hardware mass and pressurized volume now come from the growing systems (crops.GROW_SYSTEMS):
    # stacked hydroponics needs a fraction of the floor area a single flat layer would
    radiator_kg_per_kw: float = 102.0   # BVAD lunar thermal-control equivalency (ICES-2022-417 Table 1)

    @property
    def n_modules(self) -> int:
        return max(1, math.ceil(self.colony_pop / self.module_crew))


REF_DESIGN = os.path.join(os.path.dirname(HERE), "best_design.json")


def base_from_reference(**over) -> LunarParams:
    """Start from the optimised 10-crew design (tank sizes, reactor, digestion settings)."""
    with open(REF_DESIGN) as f:
        ref = json.load(f)["params"]
    names = {f.name for f in fields(LunarParams)}
    p = LunarParams(**{k: v for k, v in ref.items() if k in names})
    # lunar defaults that differ from the 10-crew design:
    #  - Chlorella methane yield 0.26 and no biochar 'extra methane' (the methane check found both too high)
    p = replace(p, days=730, steady_days=365, mission_days=365, b0_algae=0.26, char_inert_degrade=0.0)
    return replace(p, **over) if over else p
