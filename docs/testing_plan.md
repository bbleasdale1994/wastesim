# Anchoring the simulation in physics

## What the bugs tell us

Five defects surfaced in one session. Sorting them by what would have caught them is more
useful than sorting them by severity, because it shows which tests are missing rather than
which code was wrong.

| Defect | Where it lived | What catches it |
|---|---|---|
| H₂S logger assigned instead of appending | reporting | reported-rate reconstruction |
| Hourly ppm divided by near-zero gas | reporting | hourly range checks on intensive quantities |
| Per-element counters hand-listed in five places | structure | completeness test over the element list |
| Tungsten gating a process with no tungsten source | configuration | flag sweep plus a source audit |
| Two tests asserting a feed-limited quantity | the tests | informative-sensitivity pattern |

Only one of the five was a physics error. Three were in the machinery around the physics,
and one was in the test suite itself. A conservation check, on its own, would have caught
**none of them**. That is the main lesson: conservation is necessary and nowhere near
sufficient.

## Tier 0a: test relationships, not values

The objection to everything below is fair: you cannot write a test for a bug you have not
imagined. But you do not have to. **Metamorphic testing** checks relationships *between
runs* rather than the correctness of any single number, so it needs no ground truth at all.

Run the same design for 240, 360 and 480 days. Whatever the right answer is, a steady-state
*rate* must not depend on how long you ran. Anything that moves is either genuine slow
accumulation or a defect, and the two are easy to tell apart. That relation — one screenful
of code, no knowledge of the correct values — found the following in about three minutes.

### What it found immediately

Four elements are reported as `*_supplement_g_d`, a per-day rate, but their cumulative
consumption does not grow with the run at all:

| Element | 120 d | 240 d | 480 d | |
|---|---|---|---|---|
| phosphorus | 996.971 g | 996.971 g | 996.971 g | one-off |
| calcium | 264.508 g | 264.508 g | 264.508 g | one-off |
| chloride | 37.073 g | 37.073 g | 37.073 g | one-off |
| boron | 0.309 g | 0.309 g | 0.309 g | one-off |

These are **startup charges, not consumption**. Reporting 997 g divided by the run length
as "4.15 g/day of phosphorus" is the same class of defect as the H₂S logger: a number that
looks like a rate, is displayed as a rate, and is not one. A 1000-day mission needs the
same 997 g, not four times as much.

Magnesium turned out to be both. Its totals of 1,826 g at 240 days and 3,326 g at 480 days
decompose to **6.25 g/day ongoing plus a 326 g initial charge**. The 1.9 kg mission figure
was right; calling it "7.6 g/day" was not, because that figure is only true at exactly the
250-day mission length it was measured at.

The same sweep also confirmed which drifts are real rather than suspect: culture TDS,
digester sodium and the CO₂ tank all keep climbing between 240 and 480 days, which is the
accumulation the salts work already identified. And it left one open candidate worth
chasing: `rec_P_mg_L` moves non-monotonically by 47 % (936 → 728 → 1,387 mg/L), which no
slow accumulation explains.

### The relations worth encoding

Each is a few lines and none needs a correct answer:

| Relation | Must hold | Catches |
|---|---|---|
| run length ×2 | steady rates unchanged, cumulatives ×2 | rate/charge confusion, last-sample reporting |
| crew ×2 and volumes ×2 | rates ×2, concentrations unchanged | per-capita and scaling errors |
| all tank volumes ×k | inventories ×k, concentrations unchanged | intensive/extensive mix-ups |
| crew = 0 | every throughput exactly 0 | phantom sources |
| any subsystem disabled | its outputs 0, nothing else impossible | the tungsten class |
| mass expressed in g vs kg | identical results | unit slips |
| seed changed | everything within the measured noise floor | latent nondeterminism |

The run-length relation alone would have caught the H₂S logger the day it was written: a
last-hour snapshot varies wildly with run length, while a true mission mean does not.

**Use it twice.** Once as archaeology — sweep the 159 unchecked outputs now and triage what
moves — and then permanently in CI on a short version, so new outputs are born accountable.

## Tier 0: make the bug impossible

Conservation between vessels should not be a test. It should be unwriteable.

Right now material moves by bare array arithmetic — `v.c[SULF] -= out_s` in one place,
`self.rec.c[TAN] += stripped` in another. Nothing connects the two, so a typo in either
silently creates or destroys mass, and only an end-of-run balance notices.

Replace every such line with two primitives:

```python
def move(self, src, dst, vec, why):
    """The only way material changes vessels. Structurally cannot create or destroy:
    it subtracts exactly what it adds."""

def react(self, vessel, deltas, why):
    """The only way species change within a vessel. Element totals of `deltas` must
    sum to zero, checked against SPECIES_ELEMENTS on every call."""
```

After that, inter-vessel mass conservation is not a property the suite verifies; it is a
property the code cannot violate. Only `react` can go wrong, and `react` checks itself.

This is the single highest-value change on the list, and it is a refactor rather than new
science. `why` is a label, and it costs nothing until something fails, at which point the
failure names the operation instead of only the discrepancy.

## Tier 1: the element ledger

This is the check that "matter cannot be destroyed" actually cashes out to, and it has to
be done **per element, not per species**, because transformations legitimately convert
species. Digestion turning VSD into CH₄ and CO₂ is not a mass-balance violation; carbon
appearing from nowhere is.

Declare each species' elemental composition once:

```python
SPECIES_ELEMENTS = {
    UREA: {"C": 12/60, "N": 28/60, "O": 16/60, "H": 4/60},
    VSD:  {"C": 0.46, "H": 0.07, "O": 0.31, "N": 0.055, "S": 0.010},
    CH4P: {"C": 12.011/16.043, "H": 4.032/16.043},
    NA:   {"Na": 1.0},
    ...
}
```

Half of this already exists in scattered form — `c_of()` knows the carbon fractions,
`n_total()` and `p_total()` know nitrogen and phosphorus, and the mineral species are
already one element each. Collecting it into one table and deriving the helpers from it
means carbon content is defined in one place instead of three.

Then the accounting identity, for every element E and every hour t:

```
inventory(E, t) − inventory(E, 0) == imports(E, 0..t) − exports(E, 0..t)
```

to machine precision. Three things change versus the current end-of-run check:

- **Every element, not four.** The suite checks N, P, K, S, Na and the four original
  metals. Carbon, hydrogen and oxygen are unchecked, which is why a methane yield above
  the potential fed can sit in the output as a warning rather than a failure.
- **Every hour, not once.** An hourly check says *when* the leak starts, which usually
  says which operation leaks. An end-of-run check says only that something does.
- **Every vessel, not the whole plant.** A leak from one tank into another cancels in a
  plant-wide total.

The cost is runtime. Evaluate it hourly in the test harness and on a short run in CI, not
in the production loop.

### Promote the standing warning

The validation run currently reports:

```
WARN  Methane made / methane potential fed (B0 x VS): 1.13 ratio
```

More methane than the feedstock's measured potential is a physics violation, not a style
issue. Under a carbon ledger it becomes a hard failure, and it should — either the
potential is being understated, biochar is adding carbon that is not booked as feed, or
methane is being double-counted. This is the first thing the carbon ledger should be
pointed at, and it is a live discrepancy, not a hypothetical.

## Tier 2: check the instrument, not just the physics

The H₂S bug is the one to design against, because the simulation was **right** the whole
time. The physics conserved sulfur correctly; the gauge reporting it was broken. No
conservation test touches `summarize()`, so this entire class is currently unguarded.

Two checks, both cheap and both generic:

**Reconstruction.** Every reported rate must be derivable from a conserved cumulative:

```python
for key, counter in RATE_KEYS.items():
    assert res[key] == pytest.approx(cum[counter] / p.days * 1000)
```

Any reported rate with no cumulative behind it is itself a finding: it means a number is
being shown to the user that nothing conserves. The H₂S figure was exactly that.

**Hourly range.** Every intensive quantity — concentration, ppm, ratio, fraction — checked
every hour against its physically possible range, not merely for being finite:

| Quantity | Bound |
|---|---|
| any mass fraction or share | 0 to 1 |
| ppmv of a gas component | 0 to 10⁶ |
| any concentration | 0 to solubility |
| photosynthetic quotient (O₂ out / CO₂ in) | ~1.0 to 1.2 |
| methane fraction of biogas | 0 to 1 |

The near-zero-denominator bug produced 8×10⁶ ppmv, which fails the second row instantly.
The existing hourly limit check is the right hook to extend.

## Tier 3: structural completeness

The per-element counters broke because the element list lives in one place and its
consequences live in five. Test the relationship directly:

```python
@pytest.mark.parametrize("nm", ws.METAL_NAMES)
def test_every_element_is_wired(nm):
    for side in ("urine", "feces"):
        assert hasattr(p, f"{side}_{nm}_mg")
    assert hasattr(p, f"algae_{nm}_frac")
    for fam in ("lost", "eaten", "excreted", "exported", "overflow", "supplement"):
        assert f"{nm}_{fam}" in s.cum
    assert f"{nm}_supplement_g_d" in res
```

Thirteen elements times ten assertions, written once, and adding a fourteenth element
either wires up completely or fails loudly. This would have turned five rounds of
`KeyError` into one failure naming what was missing.

## Tier 4: every configuration, not just the default

The tungsten gate hid because `metal_limits_meth` ships off. Anything reachable by a flag
the user can set is reachable in production.

Sweep every boolean parameter, on and off, and assert the run completes, the element
ledger still closes, and the result stays inside physical bounds. That is roughly forty
short runs — a nightly job, not a per-commit one.

Then one audit that is specific to this system and would have caught the gate directly:

```python
def test_nothing_limits_on_an_element_with_no_source():
    """A Monod term on an element the loop cannot supply is not a limit, it is a
    throttle at zero."""
    for nm in ws.METH_COFACTORS:
        supply = p_urine(nm) + p_feces(nm) + dosed(nm)
        assert supply > 0, f"{nm} gates methanogenesis but nothing supplies it"
```

The general principle is worth stating plainly: **every sink needs a source.** Any element
that can limit a rate must have a route into the loop, or the model is describing a system
that cannot exist.

## Tier 5: make sensitivity tests prove they are informative

The two sulfide tests passed for years while measuring nothing. They compared a quantity
that does not respond to the parameter being varied, and the 1e-9 absolute tolerance made
batch-tank phasing look like signal.

The fix generalises. A monotonicity test should assert three things, not one:

1. the effect has the right **sign**
2. its magnitude exceeds the **noise floor**
3. the noise floor was **measured**, not guessed

```python
def assert_responds(base, changed, key, direction, noise):
    delta = (changed[key] - base[key]) / base[key]
    assert abs(delta) > 3 * noise[key], (
        f"{key} moved {delta:+.4%} against a noise floor of {noise[key]:.4%}: "
        f"this test is measuring scheduling noise, not the mechanism")
    assert delta * direction > 0
```

A test that cannot see the effect it is named after should **fail as uninformative**
rather than pass. That single rule turns both sulfide tests from false comfort into a
pointer at the real finding: in steady state the digester is feed-limited, so kinetics do
not move the steady rate at all.

### Measure the noise floor once

Run the reference design across twenty seeds, record the spread of every output, and
commit it as `noise_floor.json`. Every comparison test then reads its own tolerance
instead of carrying a guessed constant. This also replaces the hand-tuned 0.06 tolerance
on `water_out_L_d` with a measured one, and it would have flagged that the 1e-9 in the
sulfide tests was three orders of magnitude tighter than the simulation's own repeatability.

## Tier 6: anchors outside the model

Conservation only proves internal consistency: a model can conserve mass perfectly while
describing something that cannot happen. Four kinds of external anchor:

**Thermodynamic ceilings.** Methane per kg COD cannot exceed 0.35 m³. Photons per O₂
cannot fall below about 8. Oxygen per carbon fixed sits near 1.0 to 1.2. These are
physical law; they should be hard failures, and some already are.

**Published operating envelopes.** The figures gathered for the salts work give direct
anchors: methanogenic activity halving near 23 g Na/L, ammonium oxidation holding above
98 % to 50 g NaCl/L, ZnO capacity at 34.1 g S per 100 g. Each becomes a test that the
model reproduces the published behaviour when configured like the published experiment.
This is the strongest anchor available and the one with most room to grow.

**Dimensional checking.** A units-aware wrapper on the reported quantities would catch a
ppm-versus-fraction or g-versus-kg slip at source. Worth it if the summary keeps growing.

**Independent recomputation.** For the few numbers the design actually turns on — methane
yield, oxygen coverage, ESM — compute them a second way from the cumulative counters and
assert the two agree. Two implementations rarely fail identically.

## Order of work

| | Work | Catches | Effort |
|---|---|---|---|
| 1 | Metamorphic relations, run-length first | bugs nobody imagined, without ground truth | hours |
| 2 | `move` / `react` primitives | inter-vessel mass loss, permanently | 1–2 days refactor |
| 3 | `SPECIES_ELEMENTS` and the hourly element ledger | the user's question, properly | 1 day |
| 4 | Reported-rate reconstruction | the H₂S class | hours |
| 5 | Hourly range checks on intensive quantities | the near-zero-denominator class | hours |
| 6 | Structural completeness over the element list | the counter class | hours |
| 7 | Measured noise floor, then informative sensitivity | the wrong-quantity class | half a day |
| 8 | Flag sweep and the source audit | the tungsten class | half a day |
| 9 | Literature-anchored behaviour tests | model realism | ongoing |

Item 1 is first because it is the only one that finds defects you have not thought of, and
it has already paid for itself. Items 4 to 6 are a few hours in total and cover three of
the five defects found by hand. Items 2 and 3 are the structural investment that stops the
largest class recurring. Item 7 is the one that would have stopped two tests lying.

One caveat worth keeping in view: every tier above tests internal consistency except Tier
6. A model can pass all of it and still be wrong about the world. The element ledger tells
you the bookkeeping is sound; only the published envelopes tell you the system is real.
