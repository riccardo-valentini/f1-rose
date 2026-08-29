# F1-ROSE (English) — Formula 1 Race Optimization \& Strategy Engine



Strategic optimization engine for Formula 1 races: given a race scenario (total laps, rain probability, Safety Car probability, position, gap to the car behind), it computes the tire-compound sequence and pit-stop laps that minimize total race time, comparing 1-, 2-, and 3-stop options.

## How it works

The engine simulates lap time, lap by lap, combining four components:

* **Fuel model**: fuel load decreases linearly lap after lap (default 2.07 kg/lap on 110 kg initial fuel) and penalizes lap time as a function of remaining mass (default sensitivity 0.035 s/kg).
* **Non-linear tire degradation**: the penalty grows with the square of the ratio between tire age and the compound's nominal life, plus an additional linear "cliff" penalty once the tire exceeds its nominal life.
* **Probabilistic Safety Car discount**: the average pit-stop loss is discounted based on the estimated probability of a neutralization (SC/VSC), reducing the time lost in the pit lane.
* **Traffic penalty**: if the gap to the car behind is smaller than the effective pit-stop time, a penalty proportional to the risk of exiting into traffic is applied.

Every candidate compound sequence is validated against FIA regulations (Art. 30.5): in a dry race, at least two distinct "slick" compounds are required. If `rain\_prob >= 0.50`, the scenario is treated as wet and `Inter` is the only available compound.

Optimization is **exhaustive**: for each number of stops (1, 2, 3), the engine generates every valid compound combination and every pit-stop window compatible with a minimum 4-lap stint, simulates each combination, and keeps the best one. For the 3-stop case, the pit-lap search space is discretized with a step of 2 to keep the O(N³) complexity tractable.

## Installation

No external dependencies: Python standard library only (`argparse`, `itertools`, `typing`).

```bash
git clone https://github.com/riccardo-valentini/f1-rose.git
cd f1-rose
python3 f1\_rose.py
```

## Usage

### From the command line

All scenario parameters are configurable via CLI, with no need to touch the code:

```bash
python3 f1\_rose.py --total-laps 53 --rain-prob 0.6 --base-lap-time 90
python3 f1\_rose.py --help   # full list of parameters and defaults
```

### Notes on running in Google Colab

This script was developed and mainly tested on Google Colab. Colab automatically injects a `-f <kernel-path.json>` argument into `sys.argv` for its own Jupyter kernel, which `argparse` would not recognize by default: for this reason `parse\_args()` was replaced with `parse\_known\_args()`, which ignores unrecognized arguments instead of raising an error.

On Colab, CLI parameters are still passed normally from a cell:

```python
!python f1\_rose.py --total-laps 53 --rain-prob 0.6
```

Available parameters: `--total-laps`, `--rain-prob`, `--sc-prob`, `--position`, `--gap-behind`, `--avg-pit-time`, `--deg-anomaly`, `--initial-fuel-kg`, `--fuel-cons-per-lap`, `--fuel-sensitivity`, `--base-lap-time`. If not specified, each parameter falls back to its default value (see `--help`).

### As a library

```python
from f1\_rose import AdvancedF1StrategyOptimizer

sim = AdvancedF1StrategyOptimizer(
    total\_laps=63,
    rain\_prob=0.20,
    tire\_lifespan={'Soft': 14, 'Medium': 24, 'Hard': 36, 'Inter': 22},
    compound\_delta={'Soft': 0.0, 'Medium': 0.6, 'Hard': 1.25, 'Inter': 0.0},
    sc\_prob=0.70,
    position=6,
    gap\_behind=19.0,
    avg\_pit\_time=22.5,
    deg\_anomaly=1.25,
    initial\_fuel\_kg=110.0,
    fuel\_cons\_per\_lap=2.07,
    fuel\_sensitivity=0.035,
    base\_lap\_time=82.0
)

analysis = sim.compare\_strategies()
```

`tire\_lifespan` and `compound\_delta` are not exposed via CLI (they are data structures, not scalars) and must be changed directly in the code or passed in when instantiating the class as a library.

## Example output

Default scenario (`python3 f1\_rose.py`): 63 laps, 20% rain probability, 70% Safety Car probability, high thermal degradation (+25%).

```
Comparing 1-stop, 2-stop and 3-stop strategies
--------------------------------------------------

1-stop strategy
  compounds: Medium -> Hard
  pit laps: lap 26
  pit window 1: laps 25-27
  total time: 5424.93 s (90.42 min)

2-stop strategy
  compounds: Medium -> Medium -> Hard
  pit laps: lap 20, lap 39
  pit window 1: laps 19-21
  pit window 2: laps 38-40
  total time: 5394.18 s (89.90 min)

3-stop strategy
  compounds: Soft -> Medium -> Medium -> Medium
  pit laps: lap 12, lap 28, lap 46
  pit window 1: laps 11-13
  pit window 2: laps 27-29
  pit window 3: laps 45-47
  total time: 5386.81 s (89.78 min)

--------------------------------------------------
Best strategy: 3 stop(s)
Gap to worst option: 38.12 s
```

In this scenario the engine favors the 3-stop strategy, but the margin over the 2-stop option is only \~7 seconds across more than 90 minutes of racing — a reminder of how narrow the margins are in top-tier strategy calls, where the operational risk of an extra stop (traffic, pit-crew errors) often outweighs the theoretical gain.

With `--rain-prob 0.6` (wet scenario) the engine correctly forces all compounds to `Inter` and picks the 2-stop as the fastest option, confirming that the weather-validation logic works as intended per FIA Art. 30.5.

## Known limitations

* **No track model**: there is no circuit selection and no corner/straight-specific data. `base\_lap\_time` is a single reference value (default 82.0 s, configurable via `--base-lap-time` or as a constructor parameter), not calibrated on a specific real circuit.
* The search is brute-force: for the 3-stop case, the search space is discretized (step 2) to remain computationally tractable — a finer optimization (e.g. dynamic programming or branch and bound) would reduce the approximation.
* The degradation model is not calibrated against real telemetry data, but on hand-estimated coefficients.
* Dynamic undercut/overcut relative to direct competitors is not modeled, only the static gap to the car behind.
* `tire\_lifespan` and `compound\_delta` remain hardcoded in the `\_\_main\_\_` block and are not exposed via CLI.

## Tech stack

Python 3, standard library only (`argparse`, `itertools`, `typing`).

