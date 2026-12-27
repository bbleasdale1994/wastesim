# M.A.R.S. — Lunar Colony (Shackleton rim)

Microbial Assisted Recycling System, lunar variant.

A version of the closed-loop waste sim for large lunar colonies. One **module** (default 100 people)
is simulated hour by hour for two years; the colony is that module times the number of modules.
The 10-crew sim (`waste_sim.py`, `params.py`) is not changed: the lunar code wraps it.

## Run

```bash
cd lunar
python colony.py                                   # 10,000 people, modules of 100  (~35 s)
python colony.py --pop 5000 --module 250
python colony.py --set ch4_burn=none --set site_lit_frac=0.94   # any LunarParams field
python -m pytest tests -q                          # 23 tests, ~20 s
```

`colony.py` writes `lunar_report.md` (summary table) and `lunar_results.json` (every number).

## What each module contains

| Part | Model |
|---|---|
| Waste loop | The 10-crew sim unchanged: urine nitrification, two-stage digestion, biochar, recombination, algae reactor. Tanks are scaled to the module's flows. |
| Greenhouse | NASA's Modified Energy Cascade crop model (BVAD Rev 2, 2022, §4.14) for wheat, white potato, sweet potato, rice, soybean, peanut, dry bean, lettuce and tomato. Plantings are staggered every 7 days for steady harvests. |
| Diet | Crops sized to supply the BVAD 3,037 kcal/day (wheat-led menu), plus 40 g/day algae protein supplement. Shipped food covers the start-up gap. |
| Crew | BVAD inputs, plus the extra fibre in a plant diet: unfermented fibre adds to feces; fermented fibre adds breath CO₂. |
| Growing systems | Canopy is grown on stacked hydroponic racks, not flat beds. Five systems are modelled - NFT film channels (6 tiers), deep water culture (4), aeroponic mist (8), shallow substrate bed (2) and flat regolith beds (1) - each with its own tier pitch, standing solution, hardware mass, pump/aerator load and yield factor. Each crop is assigned the system it will actually crop in: grains and leaves to film channels, legumes and tomato to deep water culture, potatoes, sweet potatoes and peanuts to a deep bed. |
| Floor vs canopy | Floor area is canopy divided by the number of tiers, and pressurised volume is floor x (tiers x pitch + headroom). Stacking is what makes the growing area affordable: 6,694 m² of canopy per 100-person module stands on 2,332 m² of floor. |
| Regolith beds | A set share of canopy (12 % by default) is flat field growing in processed regolith. The medium is made on site, so it launches almost nothing - 337 t of local mass per module against 254 t launched - but it is single-tier, uses 150 L/m² of water and yields about 20 % less. |
| Area follows yield | Canopy is sized against the yield the chosen system actually gives, not the MEC nominal, so a lower-yielding system asks for more room rather than quietly under-feeding the colony. Going from all-hydroponic to 40 % regolith raises canopy 8 % and more than doubles the floor, while food stays at 100 % of calories. |
| Nutrients | Crops take N from a hydroponic solution topped up with recombined liquor (nitrified urine + digestate). |
| Residue | Inedible biomass is shredded into the digesters. Its fast part (sugars, protein) joins the feces pool; its fibre joins the cellulose pool; lignin stays inert. |
| Power | Fission + vertical solar + battery, dispatched hourly against a synthetic Shackleton-rim sunlight series. Grow lights and algae LEDs dim when power is short. |
| Carbon | Methane is stored as fuel, or burned in a fuel cell when the crops need CO₂ (`ch4_burn`). Surplus biochar and pyrolysis gas are burned back to CO₂. Any remaining CO₂ shortfall is imported and counted. |

## Results: 10,000 people, modules of 100 (year-2 steady state)

| | Colony | Per person |
|---|---|---|
| Growing area (canopy) | 669,000 m² | 67 m² |
| Floor it stands on | 233,200 m² (2.87 tiers) | 23 m² |
| Pressurised growing volume | 551,500 m³ | 55 m³ |
| Greenhouse hardware | 25,400 t launched + 33,700 t made on site | |
| Standing nutrient solution | 24,000 m³ | 2,400 L |
| Pumps, aerators and misters | 2.5 MW | |
| Food grown locally | 100 % of calories | |
| Oxygen made by crops | 23.6 t/day | 2.4 kg (crew uses 0.82) |
| Methane made | 868 t/yr | |
| Methane left as fuel after feeding crops CO₂ | 471 t/yr | |
| CO₂ imported | 0.4 t/day | |
| Average power | 150 MW (105 MW grow lights) | 15 kW |
| Fission / solar / battery | 70 MW / 91 MW / 1,690 MWh | |
| Grow light delivered | 95 % (dimmed 10 % of hours, in eclipses) | |
| Power plant + radiators | 21,300 t + 15,300 t | |
| Crop transpiration recovered | 3,500 m³/day | 350 L |

### Scenarios (same colony)

| Scenario | Methane fuel (t/yr) | CO₂ import (t/day) | Power plant mass (t) | Grow light delivered |
|---|---|---|---|---|
| Base: burn methane only as crops need CO₂ | 471 | 0.4 | 21,300 | 95 % |
| Keep all methane as fuel | 868 | 3.4 | 21,300 | 95 % |
| Two linked sites (94 % sun) | 534 | 0.2 | 21,100 | 98 % |
| Nuclear only | 568 | 0.1 | 21,100 | 100 % |

### What changes from the hand-multiplied ×1,000 version

| | 10-crew design × 1,000 | Lunar colony sim |
|---|---|---|
| Food | 0.4 t/day of algae (supplement only) | 8.2 t/day of crops (all calories) |
| O₂ made | 5.2 t/day (60 % of need) | 24 t/day (2.6× need) |
| Methane made | 2,540 m³/day | 3,315 m³/day, mostly from crop residue |
| Power | 42 MW | 150 MW |

**The main finding: a crop-fed colony is short of carbon, not oxygen.** Crops fix about three times
the CO₂ the crew exhales, because their inedible half must be grown too. The colony's methane and
biochar are its main carbon store. Every tonne of methane exported as fuel must be replaced by
imported carbon (the Moon has almost none), or the crops go short.

## Checks

| Check | Result |
|---|---|
| Crop yields vs BVAD Table 4-91 | Biomass and water fitted exactly (1 scale factor per crop, 0.70–1.54×). O₂ is not fitted and lands within 0–16 % of BVAD. Harvest index is within 0.06 (sweet potato 0.20). |
| Growing area per person | 67 m² of canopy on 23 m² of floor. NASA quotes ~50 m² for calories; an optimised menu needed 75 m². |
| Crop O₂ per person | 67 m² gives 2.4 kg/day, about 3× one person's O₂, consistent with NASA's 20–25 m² per person for O₂. |
| Sunlight series | 86 % lit, 240 continuous summer days, 100 h longest night, as set. |
| Nitrogen audit | Closes to 1e-13 over the run. |
| Power dispatch | Energy and battery charge are conserved every hour. |
| 10-crew sim | Files byte-identical; its regression and conservation tests still pass. |

## Key assumptions (est. = engineering estimate)

- Grow lights: 3.0 µmol/J at the fixture, 90 % reaching the canopy (est.); greenhouse CO₂ held at 1,200 ppm.
- Wheat light is 932 µmol/m²/s for 20 h. This is the light at which MEC gives BVAD's nominal 50 g/m²/d; BVAD's own wheat row is unreadable.
- Crop residue methane: 0.18–0.30 m³/kg VS by crop. Untreated wheat straw ~0.24 is measured (Victorin 2020); the others are est.
- Residue N 1–4 % of dry mass (est.).
- Growing-system figures are engineering estimates: tier pitch 0.35–0.90 m, standing solution 3–150 L/m², hardware 25–90 kg/m² for hydroponics and 420 kg/m² of local regolith medium, auxiliary power 2–12 W/m², and yield 0.80× (regolith) to 1.05× (aeroponic) of the MEC nominal. No crop is given a system it cannot root in.
- Power-system masses: fission 150 kg/kW (NASA FSP spec: under 6 t for 40 kW); solar 25 kg/kW (est.); battery 5 kg/kWh (est.); radiators 102 kg/kW (BVAD lunar value).
- Sunlight: 86 % lit (Bussey 2010); 240 continuous days (Mazarico 2011); 100 h longest night (NASA BEACON design value; Mazarico's best site is ~36 h).
- Lunar defaults that differ from the 10-crew design, following the methane check:
  - algae methane yield 0.26
  - no biochar "extra methane"

## Known gaps / next steps

- **Oxygen timing.** O₂ runs surplus while sunlit and short in eclipses (net −1.5 t/day colony). This needs a bigger O₂ store, ISRU O₂ from regolith, or an elemental C/H/O audit to confirm the burn chemistry.
- **Nutrients.** Nitrogen, phosphorus, potassium, sodium, sulfur and the trace metals Fe, Ni, Co and Mo are all tracked through the waste loop now, and each closes its own mass audit. The crop model itself still only draws nitrogen from the solution, so P and K uptake by crops is not yet subtracted.
- **Water.** The crew's own water loop (drinking, humidity) is outside the model. The bio-loop needs ~1.9 L/person/day of make-up water, while fresh food delivers ~1 L/person/day to the crew.
- **Gravity.** 1/6 g settling and bubble effects are not modelled.
- **Economies of scale.** Hardware is scaled linearly with module size.
- **No module-size optimizer yet.** There is a Streamlit app (`lunar/lunar_app.py`), but no optimizer that searches module size the way the 10-crew `optimize.py` searches the ship design.
- **Stacking vs light.** Tiers are counted for floor area, volume, mass and pumping power, but every tier is assumed to get its full light from its own fixtures. Inter-tier shading and the extra cooling load of packed LEDs are not modelled.
