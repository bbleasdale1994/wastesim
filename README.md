# wastesim

Simulation of a semi-closed loop waste recycling system.

An hourly SimPy model of a bioregenerative life-support loop for spaceflight: crew urine and feces →
nitrification and two-stage anaerobic digestion → methane, recovered water and fertilizer → LED algae
photobioreactor → oxygen and food for the crew. Crew inputs follow NASA's BVAD (Baseline Values and
Assumptions Document).

## Presentation

[Closed-Loop Waste Recovery System (PDF, 13 slides)](Closed_Loop_Waste_Recovery_System.pdf): opens right in the browser.

## Two simulators

| | What it covers | App |
|---|---|---|
| **Spacecraft** | 10 crew on a 250-day trip: waste recycling and an algae reactor for oxygen, food and methane. | `app.py` |
| **Lunar colony** | Thousands of people at the Shackleton rim: crops for food and oxygen, the same waste loop, and a fission + solar + battery power plant through the lunar eclipses. | `lunar/lunar_app.py` |

## Run it

- **Online:** open the Streamlit app link (each app has its own).
- **Locally:** `pip install -r requirements.txt`, then `streamlit run app.py` or `streamlit run lunar/lunar_app.py`.

## Files

- `app.py`: interactive Streamlit app (sliders, charts, checks) with the system diagram built in.
- `waste_sim.py`: the simulation model.
- `params.py`: every assumption as a named parameter, with sources.
- `Closed_Loop_Waste_Recovery_System.pdf`: the project presentation.
- `best_design.json`: the current optimized design (10 crew, algae supplying 60 % of O₂).
- `lunar/`: the lunar colony simulator. `lunar_app.py` is its app; `README_LUNAR.md` explains the model,
  its sources and what is not yet modelled; `lunar/tests/` holds its 28 tests (`python -m pytest lunar/tests -q`).
