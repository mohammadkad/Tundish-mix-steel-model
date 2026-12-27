# Tundish Mix Steel Model

A Flask simulator of steel grade mixing in a continuous caster tundish. It estimates, for each strand, where the transition from one grade to the next begins and ends.

## The problem

In sequence casting, a new ladle is opened while steel from the previous one is still in the tundish. The two mix, and the product cast during this time may meet neither grade. Knowing where that length is lets you downgrade as little steel as possible.

## Quick start

```bash
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000.

## Model

The tundish is divided into 1 to 6 **mixing boxes** in a row. They are not physical walls. Each box is perfectly mixed and tracks its mass of old and new steel.

```
                 ladle
                   ↓
   | Box 1 | Box 2 | Box 3 | Box 4 | Box 5 |
       ↓       ↓       ↓       ↓       ↓
      S1      S2      S3      S4      S5
```

### Symbols

| Symbol | Meaning |
|---|---|
| Δt | sample step, s |
| ρ | liquid steel density, kg/m³ |
| M_T | tundish weight, kg |
| Q_IN | ladle inflow, kg/s |
| v, W, H | casting speed (m/s), mould width and thickness (m) |
| m | transition speed multiplier, 0.5 to 2 |
| K_i | share of ladle inflow entering box i (sum = 1) |
| c_i | new steel fraction in box i |

### Calculation in each step

**1. Steel leaving box i**, split into old and new by the box's current mix:

$$\Delta M_{i,out} = \rho \, v_i W_i H_i \, m \, \Delta t$$

$$\Delta M_{i,out}^{new} = c_i \, \Delta M_{i,out} \qquad \Delta M_{i,out}^{old} = (1-c_i) \, \Delta M_{i,out}$$

A box without a strand has no outflow.

**2. Ladle inflow**, from the mass balance:

$$Q_{IN} \Delta t = \max\left(0,\; M_T(t) - M_T(t-\Delta t) + \sum_i \Delta M_{i,out}\right)$$

**3. Direct inflow** to each box, all new steel:

$$\Delta M_{i,in} = K_i \, Q_{IN} \, \Delta t$$

**4. Redistribution.** Boxes are levelled to M_T / n, sweeping from box 1 to box n. Steel moving between neighbours carries the composition of the box it comes from.

**5. Old steel drain.** While the new steel share of the whole tundish is below a set threshold, outflow is taken from the old steel only.

**6. New steel fraction:**

$$c_i = \frac{M_i^{new}}{M_i^{old}+M_i^{new}}$$

### Chemistry

Each element is a proportional mix of the two analyses:

$$E_i = E_{old}(1-c_i) + E_{new}\,c_i$$

Formulas are then evaluated from those values. The defaults are CEQ = C + Mn/6 + Cr/5 and Mn/S. A division by zero gives 0.

To summarise all limits, the model sweeps c from 0 to 100 % in 0.1 % steps and finds:

- **c_low**, the first value at which any element or formula leaves the old grade's range
- **c_high**, the last value at which any is still outside the new grade's range

| Condition | Chemistry status |
|---|---|
| neither of the below | good for both heats |
| c > c_low | bad for old heat |
| c < c_high | bad for new heat |
| c_low < c < c_high | bad for both heats |

Grade limits are widened, if needed, to include the heat's own analysis.

### Physical mix

Mix is **present** while start % ≤ c < end %. The simulator records when each strand crosses the start, heat separation and end points. The position at the cutting zone is the cast length at the mould plus the strand length.

## Code

| File | Contents |
|---|---|
| `model.py` | calculation and ladle/tundish simulation |
| `app.py` | Flask routes and default data |
| `templates/index.html` | inputs, animation, chart and tables |
| `requirements.txt` | dependencies |

Main functions in `model.py`:

| Function | Purpose |
|---|---|
| `formula` | safely evaluates a chemistry formula |
| `analysis` | element and formula values at a given mix |
| `limits` | accepted range for a heat |
| `transition` | finds c_low and c_high |
| `step` | one time step of the box mass balance |
| `simulate` | runs the sequence of heats |

`POST /api/simulate` takes the configuration as JSON and returns `frames`, `events`, `transitions` and `limits`.

## Simulator

Plant signals are generated, not read from a PLC:

- The ladle fills the tundish up to the operating weight, limited by the maximum ladle flow.
- When the ladle is empty, the tundish drains to the ladle-open weight and the next heat starts.
- Casting speed is constant on each strand.

The default run has three heats (S235, S355, C45) and five billet strands. All values are illustrative.

| Setting | Default |
|---|---|
| Operating / ladle-open weight | 28,000 / 12,000 kg |
| Maximum ladle flow | 80 kg/s |
| Sample step | 5 s |
| Density | 7000 kg/m³ |
| Mix start / separation / end | 10 / 50 / 90 % |
| Drain threshold | 2 % |
| K values | 0.1, 0.2, 0.4, 0.2, 0.1 |

The playback menu (1× to 1000×) changes only viewing speed. The transition speed setting changes the results.

## Limitations

- Not validated against plant measurements. Do not use it for product disposition.
- K values must be tuned for each tundish.
- Molecular diffusion is ignored.
- K values do not vary with tundish level.
- No tundish change, purge optimisation, database or PLC communication.
