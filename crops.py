"""
crops.py - greenhouse crop model for the lunar colony sim
==========================================================
Crop growth follows NASA's Modified Energy Cascade (MEC) model as published in the Life Support
Baseline Values and Assumptions Document (BVAD, NASA/TP-2015-218570 Rev 2, Feb 2022, section 4.14):

    A     canopy light absorption  = AMAX * (t / tA)^n  until canopy closure tA, then AMAX (0.93)
    CQY   canopy quantum yield     = CQYMAX(CO2, PPF) until tQ, then falls linearly to CQYMIN at tM
    CUE   carbon use efficiency    = CUEMAX (legumes fall to CUEMIN from tQ to tM)
    DCG   daily carbon gain        = 0.0036 * H * CUE * A * CQY * PPF        mol C / m2 / d
    DOP   daily O2 production      = OPF * DCG                               mol O2 / m2 / d
    CGR   crop growth rate         = 12.011 * DCG / BCF                      g dry / m2 / d
    edible share of growth         = XFRT after tE (0 before)
    transpiration (Eq 4-26..4-29)  canopy conductance from net photosynthesis, VPD and CO2

CQYMAX and tA are 5x5 polynomials in CO2 (umol/mol) and PPF (umol/m2/s); their coefficients are
BVAD Tables 4-101..4-109 and 4-114..4-122. Every number below that is not from BVAD is marked (est.)
or given its own source.

Inside the colony sim the model runs hourly: each hour gets 1/24 of the day's MEC carbon gain at
that hour's delivered light (lights are staggered across the growing area, so the lit share is
always H/24). Hours with lights dimmed for lack of power lose growth, and the part of respiration
that does not stop in the dark (maintenance, est. half of it) still burns biomass.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

MWC = 12.011          # g/mol carbon
AMAX = 0.93           # BVAD Eq 4-14
MWW, RHO_W = 18.015, 998.23


def _poly(coef, c, p):
    """BVAD 5x5 polynomial: rows are CO2 powers (1/C, 1, C, C^2, C^3), columns PPF powers (1/P, 1, P, P^2, P^3)."""
    cp = (1 / c, 1.0, c, c * c, c ** 3)
    pp = (1 / p, 1.0, p, p * p, p ** 3)
    return sum(coef[i][j] * cp[i] * pp[j] for i in range(5) for j in range(5) if coef[i][j])


Z = [0, 0, 0, 0, 0]

# ---------------------------------------------------------------------------
# Crop data
# ---------------------------------------------------------------------------
# MEC constants: BVAD Tables 4-97 (n), 4-99, 4-111..4-113. H0 = photoperiod the model was fitted at.
# ppf: lamp light at the canopy, chosen so the daily light integral matches BVAD Table 4-89.
#      Wheat's row is unreadable in the source, so its PPF (932 umol at 20 h, 67 mol/d) is the light at
#      which MEC gives BVAD's nominal 50 g/m2/d (est.).
# bvad_total / bvad_o2 / bvad_h2o / bvad_hi: BVAD Table 4-91 nominal total dry biomass, O2, water uptake
#      (g or kg per m2 per day) and harvest index (Table 4-90). After the MEC shape is computed, each crop's
#      carbon gain and transpiration are scaled once (cal, tcal below) so a full cycle at nominal light
#      reproduces these NASA nominal values; MEC still sets the response to light, CO2 and crop age.
# food: USDA FoodData Central (SR Legacy) raw values converted to a dry basis:
#      kcal per g dry and protein share of dry mass (approximate, rounded).
# edible water: BVAD Table 4-90. Inedible biomass is 90 % water (BVAD Table 4-90 note).
# residue (inedible biomass) for the digesters, (est.) unless noted:
#      n: N share of dry residue (hydroponic residues run high in N); vs: VS/TS;
#      deg: share of residue VS that digests; b0: m3 CH4 per kg residue VS.
#      Wheat straw b0 0.24: untreated straw ~237 NmL/g VS (Victorin et al. 2020, BioEnergy Res 13).
# waste: share of the edible harvest lost in processing (peels, hulls, trim) -> digester as food waste (est.)
# fiber: dietary fibre share of edible dry mass (USDA, approximate); edible_c: carbon share of edible dry
#      mass from its starch/protein/fat make-up (est.). Used for the crew's fibre-rich feces and breath CO2.
CROPS = {
    "wheat": dict(
        n=1.0, H0=20, T=23, xfrt=1.00, tE=34, tQ=33, tM=62, bcf=0.44, opf=1.07, cqy_min=0.01,
        cue_max=0.64, cue_min=None, erect=True, ppf=932.0,
        cqy=[Z, [0, 4.4793e-2, -5.1946e-6, 0, 0], [0, 5.1583e-5, 0, -4.9303e-12, 0],
             [0, -2.0724e-8, 0, 2.2255e-15, 0], Z],
        ta=[[9.5488e4, 0, 0.3419, -1.9076e-4, 0], [1.0686e3, 15.977, 1.9733e-4, 0, 0], Z, Z, Z],
        kcal=3.77, protein=0.177, edible_water=0.12,
        res_n=0.015, res_vs=0.90, res_deg=0.55, res_b0=0.24, waste=0.0,
        fiber=0.14, edible_c=0.46,
        bvad_total=50.0, bvad_o2=56.0, bvad_h2o=11.79, bvad_hi=0.40),
    "white_potato": dict(
        n=2.0, H0=12, T=18, xfrt=1.00, tE=45, tQ=75, tM=138, harvest=132, bcf=0.41, opf=1.02,
        cqy_min=0.02, cue_max=0.625, cue_min=None, erect=False, ppf=648.0,
        cqy=[Z, [0, 4.6929e-2, 0, 0, -1.9602e-11], [0, 5.0910e-5, 0, -1.5272e-11, 0],
             [0, -2.1878e-8, 0, 0, 0], [0, 0, 4.3976e-15, 0, 0]],
        ta=[[6.5773e5, 0, 0, 0, 0], [8.5626e3, 0, 0.042749, -1.7905e-5, 0], [0, 0, 8.8437e-7, 0, 0], Z, Z],
        kcal=3.72, protein=0.097, edible_water=0.80,
        res_n=0.035, res_vs=0.82, res_deg=0.65, res_b0=0.28, waste=0.10,
        fiber=0.1, edible_c=0.44,
        bvad_total=30.08, bvad_o2=32.23, bvad_h2o=4.00, bvad_hi=0.70),
    "soybean": dict(
        n=1.5, H0=12, T=24, xfrt=0.95, tE=46, tQ=48, tM=86, bcf=0.46, opf=1.16, cqy_min=0.02,
        cue_max=0.65, cue_min=0.30, erect=False, ppf=648.0,
        cqy=[Z, [0, 4.1513e-2, 0, -2.1582e-8, 0], [0, 5.1157e-5, 4.0864e-8, -1.0468e-10, 4.8541e-14],
             [0, -2.0992e-8, 0, 0, 0], [0, 0, 0, 0, 3.9259e-21]],
        ta=[[6.7978e6, -4.326e4, 112.63, -0.13637, 6.6918e-5], [-4.3658e3, 33.959, 0, 0, -2.1367e-8],
            [1.5573, 0, 0, 0, 1.5467e-11], [0, 0, -4.911e-9, 0, 0], Z],
        kcal=4.87, protein=0.399, edible_water=0.10,
        res_n=0.020, res_vs=0.90, res_deg=0.55, res_b0=0.22, waste=0.08,
        fiber=0.1, edible_c=0.52,
        bvad_total=11.34, bvad_o2=13.91, bvad_h2o=4.70, bvad_hi=0.40),
    "sweet_potato": dict(
        n=1.5, H0=18, T=25, xfrt=1.00, tE=33, tQ=None, tM=120, bcf=0.44, opf=1.02, cqy_min=None,
        cue_max=0.625, cue_min=None, erect=False, ppf=432.0,
        cqy=[Z, [0, 3.9317e-2, -1.3836e-5, 0, 0], [0, 5.6741e-5, -6.3397e-9, -1.3464e-11, 0],
             [0, -2.1797e-8, 0, 7.7362e-15, 0], Z],
        ta=[[1.2070e6, 0, 0, 0, 4.0109e-7], [4.9484e3, 4.2978, 0, 0, 0], [0, 0, 0, 0, 2.0193e-12], Z, Z],
        kcal=3.79, protein=0.070, edible_water=0.71,
        res_n=0.030, res_vs=0.85, res_deg=0.65, res_b0=0.28, waste=0.10,
        fiber=0.13, edible_c=0.44,
        bvad_total=37.50, bvad_o2=41.12, bvad_h2o=2.88, bvad_hi=0.60),
    "lettuce": dict(
        n=2.5, H0=16, T=23, xfrt=0.95, tE=1, tQ=None, tM=30, bcf=0.40, opf=1.08, cqy_min=None,
        cue_max=0.625, cue_min=None, erect=False, ppf=295.0,
        cqy=[Z, [0, 4.4763e-2, -1.1701e-5, 0, 0], [0, 5.163e-5, 0, -1.9731e-11, 0],
             [0, -2.075e-8, 0, 8.9265e-15, 0], Z],
        ta=[[0, 0, 1.8760, 0, 0], [1.0289e4, 1.7571, 0, 0, 0], [-3.7018, 0, 0, 0, 0],
            [0, 2.3127e-6, 0, 0, 0], [3.6648e-7, 0, 0, 0, 0]],
        kcal=2.99, protein=0.27, edible_water=0.95,
        res_n=0.040, res_vs=0.80, res_deg=0.75, res_b0=0.30, waste=0.10,
        fiber=0.26, edible_c=0.42,
        bvad_total=7.30, bvad_o2=7.78, bvad_h2o=2.10, bvad_hi=0.90),
    "peanut": dict(
        n=2.0, H0=12, T=24, xfrt=0.49, tE=49, tQ=65, tM=110, bcf=0.50, opf=1.19, cqy_min=0.02,
        cue_max=0.65, cue_min=0.30, erect=False, ppf=625.0,
        cqy=[Z, [0, 4.1513e-2, 0, -2.1582e-8, 0], [0, 5.1157e-5, 4.0864e-8, -1.0468e-10, 4.8541e-14],
             [0, -2.0992e-8, 0, 0, 0], [0, 0, 0, 0, 3.9259e-21]],
        ta=[[3.7487e6, -1.8840e4, 51.256, -0.05963, 2.5969e-5], [2.9200e3, 23.912, 0, 5.5180e-6, 0],
            Z, Z, [9.4008e-8, 0, 0, 0, 0]],
        kcal=6.06, protein=0.276, edible_water=0.056,
        res_n=0.020, res_vs=0.92, res_deg=0.45, res_b0=0.18, waste=0.0,
        fiber=0.09, edible_c=0.6,
        bvad_total=22.50, bvad_o2=35.84, bvad_h2o=2.77, bvad_hi=0.25),
    "rice": dict(
        n=1.5, H0=12, T=25, xfrt=0.98, tE=57, tQ=61, tM=88, bcf=0.44, opf=1.08, cqy_min=0.01,
        cue_max=0.64, cue_min=None, erect=True, ppf=764.0,
        cqy=[Z, [0, 3.6186e-2, 0, -2.6712e-9, 0], [0, 6.1457e-5, -9.1477e-9, 0, 0],
             [0, -2.4322e-8, 3.889e-12, 0, 0], Z],
        ta=[[6.5914e6, -3.748e3, 0, 0, 0], [2.5776e4, 0, 0, 4.5207e-6, 0], [0, -0.043378, 4.562e-5, -1.4936e-8, 0],
            [6.4532e-3, 0, 0, 0, 0], Z],
        kcal=4.13, protein=0.088, edible_water=0.12,
        res_n=0.010, res_vs=0.82, res_deg=0.55, res_b0=0.24, waste=0.20,
        fiber=0.02, edible_c=0.44,
        bvad_total=30.23, bvad_o2=36.55, bvad_h2o=3.43, bvad_hi=0.30),
    "dry_bean": dict(
        n=2.0, H0=12, T=24, xfrt=0.97, tE=40, tQ=42, tM=63, bcf=0.45, opf=1.10, cqy_min=0.02,
        cue_max=0.65, cue_min=0.50, erect=False, ppf=556.0,
        cqy=[Z, [0, 4.191e-2, -1.238e-5, 0, 0], [0, 5.3852e-5, 0, -1.544e-11, 0],
             [0, -2.1275e-8, 0, 6.469e-15, 0], Z],
        ta=[[2.9041e5, 0, 0, 0, 0], [1.5594e3, 15.840, 6.1120e-3, 0, 0], [0, 0, 0, -3.7409e-9, 0], Z,
            [0, 0, 0, 0, 9.6484e-19]],
        kcal=3.78, protein=0.268, edible_water=0.10,
        res_n=0.020, res_vs=0.90, res_deg=0.55, res_b0=0.22, waste=0.0,
        fiber=0.17, edible_c=0.45,
        bvad_total=25.00, bvad_o2=30.67, bvad_h2o=2.53, bvad_hi=0.40),
    "tomato": dict(
        n=2.5, H0=12, T=24, xfrt=0.70, tE=41, tQ=56, tM=80, bcf=0.42, opf=1.09, cqy_min=0.01,
        cue_max=0.65, cue_min=None, erect=False, ppf=625.0,
        cqy=[Z, [0, 4.0061e-2, 0, -7.1241e-9, 0], [0, 5.688e-5, -1.182e-8, 0, 0],
             [0, -2.2598e-8, 5.0264e-12, 0, 0], Z],
        ta=[[6.2774e5, 0, 0.44686, 0, 0], [3.1724e3, 24.281, 5.6276e-3, -3.0690e-6, 0], Z, Z, Z],
        kcal=3.27, protein=0.16, edible_water=0.94,
        res_n=0.030, res_vs=0.85, res_deg=0.55, res_b0=0.22, waste=0.05,
        fiber=0.22, edible_c=0.43,
        bvad_total=23.17, bvad_o2=26.36, bvad_h2o=2.77, bvad_hi=0.45),
}
INEDIBLE_WATER = 0.90

# ---------------------------------------------------------------------------
# Growing systems
# ---------------------------------------------------------------------------
# How the crop is actually grown, which decides floor area, water inventory, hardware mass and a
# small yield difference. Hydroponic systems stack in tiers, so a given canopy area needs a fraction
# of the floor; a regolith bed is a single layer on the ground.
#
# Commercial vertical farms run 4-16+ tiers and use up to 95 % less water than field growing, with
# 10-100x the yield per unit floor area (Agritecture, vertical-farming overview). NFT holds a film
# only about 5 mm deep (Resh 2022), DWC a full reservoir, aeroponics almost none.
# Regolith-based agriculture is treated in the literature as a secondary approach to hydroponics,
# because lunar regolith is mechanically and chemically awkward as a substrate (Global Space
# Review 2026), but it needs no launched growing medium and supplies some iron, potassium and
# magnesium itself.
#
#   tiers        stacked growing layers (canopy m2 per floor m2)
#   pitch_m      vertical spacing between tiers
#   head_m       headroom above the top tier for access and air handling
#   water_L_m2   standing solution or substrate water per m2 of canopy
#   kg_m2        hardware per m2 of canopy: trays, racks, pumps, lights, plumbing (est.)
#   local_mass   true when the growing medium is gathered on site, so it costs no launch mass
#   yield_f      yield relative to the BVAD nominal, which was measured in solution culture (est.)
#   aux_kw_m2    pumping, misting and aeration per m2 of canopy, on top of the lights (est.)
#   deep         true when the system can take root and tuber crops
GROW_SYSTEMS = {
    "nft": dict(name="NFT (thin-film troughs)", tiers=6, pitch_m=0.40, head_m=0.8, water_L_m2=5.0,
                kg_m2=25.0, local_mass=False, yield_f=1.00, aux_kw_m2=0.004, deep=False),
    "dwc": dict(name="Deep water culture", tiers=4, pitch_m=0.45, head_m=0.8, water_L_m2=30.0,
                kg_m2=40.0, local_mass=False, yield_f=1.02, aux_kw_m2=0.005, deep=False),
    "aeroponic": dict(name="Aeroponic", tiers=8, pitch_m=0.35, head_m=0.8, water_L_m2=3.0,
                      kg_m2=30.0, local_mass=False, yield_f=1.05, aux_kw_m2=0.012, deep=False),
    "deep_bed": dict(name="Deep substrate bed", tiers=2, pitch_m=0.65, head_m=0.8, water_L_m2=60.0,
                     kg_m2=90.0, local_mass=False, yield_f=0.97, aux_kw_m2=0.004, deep=True),
    "regolith": dict(name="Regolith field bed", tiers=1, pitch_m=0.9, head_m=1.0, water_L_m2=150.0,
                     kg_m2=420.0, local_mass=True, yield_f=0.80, aux_kw_m2=0.002, deep=True),
}

# Which system each crop goes in by default. Tubers and groundnuts need depth; grains and leafy
# crops run in thin film; fruiting crops want a bigger root volume.
CROP_SYSTEM = {
    "wheat": "nft", "rice": "nft", "lettuce": "nft", "soybean": "dwc", "dry_bean": "dwc",
    "tomato": "dwc", "white_potato": "deep_bed", "sweet_potato": "deep_bed", "peanut": "deep_bed",
}


def system_of(crop: str, assign: dict | None = None) -> str:
    return (assign or {}).get(crop, CROP_SYSTEM.get(crop, "nft"))


def layout(areas: dict, assign: dict | None = None, regolith_share: float = 0.0) -> dict:
    """Turn canopy areas into floor area, volume, water inventory and hardware mass.

    regolith_share moves that fraction of every crop able to take it (the deep-rooted ones, and
    anything if the share is high) onto single-layer regolith beds."""
    rows, tot = [], dict(canopy_m2=0.0, floor_m2=0.0, volume_m3=0.0, water_L=0.0,
                         launch_kg=0.0, local_kg=0.0, aux_kw=0.0)
    for crop, a in areas.items():
        if a <= 0:
            continue
        parts = [(system_of(crop, assign), a * (1 - regolith_share))]
        if regolith_share > 0:
            parts.append(("regolith", a * regolith_share))
        for sysname, ca in parts:
            if ca <= 0:
                continue
            g = GROW_SYSTEMS[sysname]
            floor = ca / g["tiers"]
            vol = floor * (g["tiers"] * g["pitch_m"] + g["head_m"])
            mass = ca * g["kg_m2"]
            rows.append(dict(crop=crop, system=sysname, system_name=g["name"], canopy_m2=ca,
                             tiers=g["tiers"], floor_m2=floor, volume_m3=vol,
                             water_L=ca * g["water_L_m2"], mass_kg=mass, local=g["local_mass"],
                             aux_kw=ca * g["aux_kw_m2"]))
            tot["canopy_m2"] += ca; tot["floor_m2"] += floor; tot["volume_m3"] += vol
            tot["water_L"] += ca * g["water_L_m2"]; tot["aux_kw"] += ca * g["aux_kw_m2"]
            tot["local_kg" if g["local_mass"] else "launch_kg"] += mass
    tot["tiers_effective"] = tot["canopy_m2"] / tot["floor_m2"] if tot["floor_m2"] else 0.0
    return dict(rows=rows, totals=tot)


def yield_factor(crop: str, assign: dict | None = None, regolith_share: float = 0.0) -> float:
    """Canopy-weighted yield multiplier for a crop given how it is grown."""
    g = GROW_SYSTEMS[system_of(crop, assign)]["yield_f"]
    r = GROW_SYSTEMS["regolith"]["yield_f"]
    return g * (1 - regolith_share) + r * regolith_share


def crop(name):
    return CROPS[name]


def harvest_day(c) -> int:
    return int(c.get("harvest", c["tM"]))


def cqy_max(c, co2, ppf):
    ppf = min(max(ppf, 1.0), 2000.0)
    return max(0.0, _poly(c["cqy"], co2, ppf))


def t_a(c, co2, ppf, H):
    """Canopy closure time (days). BVAD Eq 4-30 uses the effective PPF scaled to the fitting photoperiod."""
    ppfe = max(ppf * H / c["H0"], 1.0)
    return max(1.0, _poly(c["ta"], co2, ppfe))


def cqy_at(c, t, co2, ppf):
    q = cqy_max(c, co2, ppf)
    if c["tQ"] is None or c["cqy_min"] is None or t <= c["tQ"]:
        return q
    tm = c["tM"]
    return q - (q - c["cqy_min"]) * min(1.0, (t - c["tQ"]) / (tm - c["tQ"]))


def cue_at(c, t):
    if c["cue_min"] is None or c["tQ"] is None or t <= c["tQ"]:
        return c["cue_max"]
    return c["cue_max"] - (c["cue_max"] - c["cue_min"]) * min(1.0, (t - c["tQ"]) / (c["tM"] - c["tQ"]))


def absorption(c, t, ta):
    return AMAX * (t / ta) ** c["n"] if t < ta else AMAX


def dcg(c, t, co2, ppf, H, ta=None):
    """Daily carbon gain (mol C/m2/d) for a canopy t days after planting at light ppf for H h/day."""
    if ppf <= 0:
        return 0.0
    ta = ta if ta is not None else t_a(c, co2, ppf, H)
    return c.get("cal", 1.0) * 0.0036 * H * cue_at(c, t) * absorption(c, t, ta) * cqy_at(c, t, co2, ppf) * ppf


def transpiration_L_m2_d(c, t, co2, ppf, H, rh=0.70, temp=None, p_atm=101.0, ta=None):
    """Daily canopy transpiration (L/m2/d), BVAD Eqs 4-23 and 4-26..4-29."""
    if ppf <= 0:
        return 0.0
    temp = c["T"] if temp is None else temp
    ta = ta if ta is not None else t_a(c, co2, ppf, H)
    A = absorption(c, t, ta)
    cqy = cqy_at(c, t, co2, ppf)
    cue = cue_at(c, t)
    beta = A * cqy
    pnet = (H * cue * beta / 24 + beta * (24 - H) / 24) * ppf      # umol C/m2/s (PMC7308940 Eq 9)
    vpsat = 0.611 * math.exp(17.4 * temp / (temp + 239))
    vpd = vpsat * (1 - rh)
    if c["erect"]:
        gs = 0.1389 + 15.32 * rh * pnet / co2
        ga = 5.5
    else:
        gs = (1.717 * temp - 19.96 - 10.54 * vpd) * pnet / co2
        ga = 2.5
    gs = max(gs, 1e-6)
    gc = gs * ga / (gs + ga)
    return c.get("tcal", 1.0) * 3600 * H * (MWW / RHO_W) * gc * vpd / p_atm


def cycle_stats(name, co2=1200.0, ppf=None, H=None):
    """One planting from seed to harvest at constant light: totals and per-day averages per m2."""
    return _cycle(name, co2, ppf, H)


def _calibrate(co2=1200.0):
    """Scale each crop's carbon gain and transpiration so a nominal cycle matches BVAD Table 4-91."""
    for name, c in CROPS.items():
        c["cal"], c["tcal"] = 1.0, 1.0
        s = _cycle(name, co2, None, None)
        c["cal"] = c["bvad_total"] / s["total_g_m2_d"]
        c["tcal"] = c["bvad_h2o"] / s["h2o_L_m2_d"]      # transpiration does not depend on cal (own PN)


def _cycle(name, co2=1200.0, ppf=None, H=None):
    c = CROPS[name]
    ppf = c["ppf"] if ppf is None else ppf
    H = c["H0"] if H is None else H
    ta = t_a(c, co2, ppf, H)
    tot = edi = o2 = h2o = 0.0
    hd = harvest_day(c)
    for t in range(hd):
        tt = t + 0.5
        d = dcg(c, tt, co2, ppf, H, ta)
        g = MWC * d / c["bcf"]
        tot += g
        if tt >= c["tE"]:
            edi += c["xfrt"] * g
        o2 += c["opf"] * d * 32.0
        h2o += transpiration_L_m2_d(c, tt, co2, ppf, H, ta=ta)
    return dict(days=hd, total_g_m2=tot, edible_g_m2=edi, total_g_m2_d=tot / hd, edible_g_m2_d=edi / hd,
                o2_g_m2_d=o2 / hd, h2o_L_m2_d=h2o / hd, harvest_index=edi / tot if tot else 0.0, t_a=ta,
                dli_mol=ppf * H * 3600e-6)


CO2_DESIGN_PPM = 1200.0     # greenhouse CO2 the calibration and the sim use (typical crop-chamber setpoint)
_calibrate(CO2_DESIGN_PPM)


# ---------------------------------------------------------------------------
# A planted growing area: staggered cohorts of every crop
# ---------------------------------------------------------------------------
@dataclass
class Cohort:
    crop: str
    area: float               # m2
    age: float = 0.0          # days since planting
    total: float = 0.0        # g dry biomass standing
    edible: float = 0.0       # g dry edible biomass standing
    ta: float | None = None


class Greenhouse:
    """All growing area. Each crop's area is split into cohorts planted stagger_d days apart so harvests
    (and light load) are steady. Call hour() every hour with the delivered light fraction; it returns
    the hour's gas, water and nutrient exchange and any harvest."""

    def __init__(self, areas: dict, co2_ppm=1200.0, stagger_d=7.0, rh=0.70, dark_resp_frac=0.5,
                 warm_start=False, ppf_scale=1.0, yields: dict | None = None):
        self.areas = dict(areas)
        self.co2 = co2_ppm
        self.rh = rh
        self.dark_resp_frac = dark_resp_frac
        self.ppf_scale = ppf_scale
        self.yields = dict(yields or {})      # crop -> yield multiplier for how it is grown
        self.cohorts: list[Cohort] = []
        for name, a in self.areas.items():
            if a <= 0:
                continue
            c = CROPS[name]
            hd = harvest_day(c)
            st = min(stagger_d, hd / 2)
            n = max(1, int(round(hd / st)))
            for k in range(n):
                age = (k * hd / n) if warm_start else -k * hd / n     # cold start: plant one cohort per stagger
                self.cohorts.append(Cohort(name, a / n, age=age))
        # nominal daily carbon gain at full light of a mature canopy, for the dark-respiration rate
        self._nominal_gross = {}
        for name in self.areas:
            c = CROPS[name]
            ppf = c["ppf"] * ppf_scale
            ta = t_a(c, co2_ppm, ppf, c["H0"])
            d = 0.0036 * c["H0"] * AMAX * cqy_max(c, co2_ppm, ppf) * ppf       # gross, mol C/m2/d
            self._nominal_gross[name] = d
        if warm_start:
            # grow warm-started cohorts to their age at full light (biomass that already exists at t=0)
            for co in self.cohorts:
                c = CROPS[co.crop]
                ppf = c["ppf"] * ppf_scale
                co.ta = t_a(c, co2_ppm, ppf, c["H0"])
                for t in range(int(co.age)):
                    g = MWC * dcg(c, t + 0.5, co2_ppm, ppf, c["H0"], co.ta) / c["bcf"] * co.area
                    co.total += g
                    if t + 0.5 >= c["tE"]:
                        co.edible += c["xfrt"] * g

    def lit_kw(self, ppe=3.0, delivery=0.9):
        """Average LED electrical power (kW) at full light: area x PPF x photoperiod share / efficacy."""
        kw = 0.0
        for name, a in self.areas.items():
            c = CROPS[name]
            kw += a * c["ppf"] * self.ppf_scale * c["H0"] / 24 / (ppe * delivery) / 1000
        return kw

    def standing_n(self):
        """kg N held in standing crops (for the N audit)."""
        n = 0.0
        for co in self.cohorts:
            if co.age <= 0:
                continue
            c = CROPS[co.crop]
            n += (co.edible * c["protein"] / 6.25 + (co.total - co.edible) * c["res_n"]) / 1000
        return n

    def standing_dry_kg(self):
        return sum(co.total for co in self.cohorts) / 1000

    def hour(self, light_frac: float, co2_avail_kg: float, n_avail_kg: float):
        """Advance one hour. light_frac: share of design light delivered this hour (0..1).
        co2_avail_kg / n_avail_kg: what the crops may take this hour. Returns a dict of exchanges (kg, L)."""
        out = dict(co2_up=0.0, o2_out=0.0, h2o_transp=0.0, h2o_tissue=0.0, n_up=0.0, n_release=0.0,
                   harvest=[], co2_limited=False, n_limited=False, gross_g=0.0, resp_g=0.0)
        # potential growth this hour per cohort
        pots = []
        for co in self.cohorts:
            if co.age < 0:
                pots.append(None)
                continue
            c = CROPS[co.crop]
            ppf = c["ppf"] * self.ppf_scale * light_frac
            if co.ta is None:
                co.ta = t_a(c, self.co2, c["ppf"] * self.ppf_scale, c["H0"])
            t = co.age + 1 / 48
            d = dcg(c, t, self.co2, ppf, c["H0"], co.ta) / 24 * co.area          # mol C this hour
            # maintenance respiration that carries on in the dark (est. dark_resp_frac of 24 h respiration)
            gross_nom = self._nominal_gross[co.crop] * absorption(c, t, co.ta) * (
                cqy_at(c, t, self.co2, c["ppf"] * self.ppf_scale) / max(cqy_max(c, self.co2, c["ppf"] * self.ppf_scale), 1e-9))
            r = (1 - light_frac) * self.dark_resp_frac * (1 - cue_at(c, t)) * gross_nom / 24 * co.area
            r = min(r, co.total / MWC * c["bcf"] if co.total > 0 else 0.0)
            g = MWC * d / c["bcf"] * self.yields.get(co.crop, 1.0)                   # g dry
            nf = (c["xfrt"] * c["protein"] / 6.25 + (1 - c["xfrt"]) * c["res_n"]) if t >= c["tE"] else c["res_n"]
            pots.append((d, r, g, nf * g / 1000))
        need_c = sum(x[0] for x in pots if x) * 44.0 / 1000                         # kg CO2
        need_n = sum(x[3] for x in pots if x)
        s_c = 1.0 if need_c <= co2_avail_kg or need_c <= 0 else co2_avail_kg / need_c
        s_n = 1.0 if need_n <= n_avail_kg or need_n <= 0 else n_avail_kg / need_n
        out["co2_limited"] = s_c < 0.999
        out["n_limited"] = s_n < 0.999
        s = max(0.0, min(s_c, s_n))
        for co, x in zip(self.cohorts, pots):
            if x is not None:
                c = CROPS[co.crop]
                d, r, g, nn = x
                d, g, nn = d * s, g * s, nn * s
                t = co.age + 1 / 48
                co.total += g
                if t >= c["tE"]:
                    co.edible += c["xfrt"] * g
                # dark respiration burns inedible tissue first
                rg = min(MWC * r / c["bcf"], co.total)
                inedible = co.total - co.edible
                take_ined = min(rg, inedible)
                take_ed = min(rg - take_ined, co.edible)
                co.total -= take_ined + take_ed
                co.edible -= take_ed
                # N in burned tissue goes back to the nutrient solution (kept in the N balance)
                out["n_release"] += (take_ined * c["res_n"] + take_ed * c["protein"] / 6.25) / 1000
                out["co2_up"] += (d - r) * 44.0 / 1000
                out["o2_out"] += c["opf"] * (d - r) * 32.0 / 1000
                out["n_up"] += nn
                out["gross_g"] += g
                out["resp_g"] += rg
                # transpiration (only lit share of the day transpires strongly)
                if light_frac > 0:
                    tr = transpiration_L_m2_d(c, t, self.co2, c["ppf"] * self.ppf_scale * light_frac, c["H0"],
                                              rh=self.rh, ta=co.ta) / 24 * co.area
                    out["h2o_transp"] += tr
                # water built into new tissue (fresh weight) + photosynthesis water (1 H2O per C)
                wf_e, wf_i = c["edible_water"], INEDIBLE_WATER
                ge = c["xfrt"] * g if t >= c["tE"] else 0.0
                gi = g - ge
                out["h2o_tissue"] += (ge * wf_e / (1 - wf_e) + gi * wf_i / (1 - wf_i)) / 1000 + d * 18.0 / 1000
            co.age += 1 / 24
            c = CROPS[co.crop]
            if co.age >= harvest_day(c):
                out["harvest"].append(dict(crop=co.crop, edible_kg=co.edible / 1000,
                                           inedible_kg=(co.total - co.edible) / 1000, area=co.area))
                co.age, co.total, co.edible, co.ta = 0.0, 0.0, 0.0, None
        return out


# ---------------------------------------------------------------------------
# Sizing: growing area needed to feed a crew a given diet
# ---------------------------------------------------------------------------
DEFAULT_DIET = {      # share of crop-supplied staple calories (est.; NASA/KSC-style menu led by the
                      # high-yield crops: wheat, potatoes, sweet potatoes, rice; legumes and peanut for protein/fat)
    "wheat": 0.36, "white_potato": 0.18, "sweet_potato": 0.12, "rice": 0.12,
    "soybean": 0.08, "peanut": 0.08, "dry_bean": 0.06,
}
DEFAULT_VEG_G_FRESH = {"lettuce": 50.0, "tomato": 100.0}     # g fresh per person per day (est.)


def size_areas(crew, kcal_per_person, diet=None, veg=None, co2=1200.0, margin=0.10, ppf_scale=1.0,
               yields=None):
    """m2 of each crop to supply kcal_per_person (staples) plus fixed vegetable servings.

    `yields` maps a crop to the multiplier its growing system applies to the MEC
    nominal yield (see yield_factor). Area is divided by it, so a regolith bed at
    0.80 needs 25 % more canopy for the same harvest. Without this the growing
    system would change what the plants produce but not how much room they are
    given, and the shortfall would quietly eat the margin instead.
    """
    diet = DEFAULT_DIET if diet is None else diet
    veg = DEFAULT_VEG_G_FRESH if veg is None else veg
    yields = yields or {}
    tot = sum(diet.values())
    areas = {}
    for name, share in diet.items():
        c = CROPS[name]
        st = cycle_stats(name, co2, ppf=c["ppf"] * ppf_scale)
        kcal_m2_d = st["edible_g_m2_d"] * (1 - c["waste"]) * c["kcal"]
        areas[name] = (crew * kcal_per_person * share / tot / kcal_m2_d * (1 + margin)
                       / max(yields.get(name, 1.0), 1e-6))
    for name, g_fresh in veg.items():
        c = CROPS[name]
        st = cycle_stats(name, co2, ppf=c["ppf"] * ppf_scale)
        g_dry = g_fresh * (1 - c["edible_water"])
        areas[name] = (crew * g_dry / (st["edible_g_m2_d"] * (1 - c["waste"])) * (1 + margin)
                       / max(yields.get(name, 1.0), 1e-6))
    return areas
