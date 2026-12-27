# M.A.R.S. — Microbial Assisted Recycling System

Simulation of a semi-closed loop waste recycling system, in two variants: a spacecraft on a long
transit, and a lunar colony at the Shackleton rim.

An hourly SimPy model of a bioregenerative life-support loop for spaceflight: crew urine and feces →
nitrification and two-stage anaerobic digestion → methane, recovered water and fertilizer → LED algae
photobioreactor → oxygen and food for the crew. Crew inputs follow NASA's BVAD (Baseline Values and
Assumptions Document).

## Presentation

[M.A.R.S. — Microbial Assisted Recycling System (PDF, 16 slides)](MARS_Microbial_Assisted_Recycling_System.pdf): opens right in the browser. Covers both variants, the hydroponic crops and the lunar colony.

## Two simulators

| | What it covers | App |
|---|---|---|
| **M.A.R.S. Spacecraft** | 10 crew on a 250-day trip: waste recycling and an algae reactor for oxygen, food and methane, with an optional hydroponic rack for fresh crops. | `app.py` |
| **M.A.R.S. Lunar Colony** | Thousands of people at the Shackleton rim: crops for food and oxygen, the same waste loop, and a fission + solar + battery power plant through the lunar eclipses. | `lunar/lunar_app.py` |

## Run it

- **Online:** open the Streamlit app link (each app has its own).
- **Locally:** `pip install -r requirements.txt`, then `streamlit run app.py` or `streamlit run lunar/lunar_app.py`.

## Files

- `app.py`: interactive Streamlit app (sliders, charts, checks) with the system diagram built in.
- `waste_sim.py`: the simulation model.
- `params.py`: every assumption as a named parameter, with sources.
- `MARS_Microbial_Assisted_Recycling_System.pdf`: the project presentation.
- `crops.py`: NASA's Modified Energy Cascade crop model and the growing-system catalogue (stacked
  hydroponics, deep beds, regolith beds), shared by both simulators.
- `best_design.json`: the current optimized design (10 crew, algae supplying 60 % of O₂).
- `best_design_limits_on.json`: the same design with phosphorus, potassium, sulfur and the trace
  metals allowed to hold algae growth back, with the shortfall dosed from a carried store. Needs 5 %
  more LED power and culture volume (+126 kg ESM) to hold the same oxygen output.
- `lunar/`: the lunar colony variant. `lunar_app.py` is its app; `README_LUNAR.md` explains the model,
  its sources and what is not yet modelled; `lunar/tests/` holds its 28 tests (`python -m pytest lunar/tests -q`).
