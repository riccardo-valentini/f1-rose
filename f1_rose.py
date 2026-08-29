import argparse
import itertools
from typing import Dict, List, Tuple, Any

class AdvancedF1StrategyOptimizer:
    def __init__(
        self,
        total_laps: int,
        rain_prob: float,                  # 0.0 - 1.0
        tire_lifespan: Dict[str, int],     # nominal life per compound
        compound_delta: Dict[str, float],    # base pace delta vs Soft (s)
        sc_prob: float,                    # Safety Car probability
        position: int,
        gap_behind: float,                 # gap to car behind (s)
        avg_pit_time: float,               # time lost in the pits under green flag (s)
        deg_anomaly: float = 1.0,          # abnormal degradation multiplier
        initial_fuel_kg: float = 110.0,    # initial fuel load (kg)
        fuel_cons_per_lap: float = 2.0,    # average fuel consumption (kg/lap)
        fuel_sensitivity: float = 0.035,   # time sensitivity to weight (s/kg)
        base_lap_time: float = 82.0        # theoretical reference lap time (light car, new Soft tires)
    ):
        self.total_laps = total_laps
        self.rain_prob = rain_prob
        self.tire_lifespan = tire_lifespan
        self.compound_delta = compound_delta
        self.sc_prob = sc_prob
        self.position = position
        self.gap_behind = gap_behind
        self.avg_pit_time = avg_pit_time
        self.deg_anomaly = deg_anomaly
        self.initial_fuel_kg = initial_fuel_kg
        self.fuel_cons_per_lap = fuel_cons_per_lap
        self.fuel_sensitivity = fuel_sensitivity
        self.base_lap_time = base_lap_time

    def _get_lap_time(self, compound: str, tire_age: int, race_lap: int, is_wet: bool) -> float:
        """Computes lap time combining fuel mass, tire degradation and weather."""
        current_fuel = max(0.0, self.initial_fuel_kg - (race_lap - 1) * self.fuel_cons_per_lap)
        fuel_penalty = current_fuel * self.fuel_sensitivity

        if is_wet and compound != 'Inter':
            return self.base_lap_time + fuel_penalty + 25.0
        if not is_wet and compound == 'Inter':
            return self.base_lap_time + fuel_penalty + 15.0

        delta_base = self.compound_delta.get(compound, 0.0)

        nominal_life = self.tire_lifespan[compound]
        wear_ratio = tire_age / nominal_life
        deg_penalty = (wear_ratio ** 2) * 2.3 * self.deg_anomaly

        cliff_penalty = max(0.0, (tire_age - nominal_life) * 1.6)

        return self.base_lap_time + delta_base + fuel_penalty + deg_penalty + cliff_penalty

    def _is_valid_sequence(self, sequence: Tuple[str, ...], is_wet: bool) -> bool:
        """Checks compliance with FIA Art. 30.5 (two distinct dry compounds required)."""
        if is_wet:
            return True
        dry_used = set(c for c in sequence if c != 'Inter')
        return len(dry_used) >= 2

    def _simulate_race(self, pit_laps: List[int], compounds: List[str], is_wet: bool) -> float:
        """Simulates the race, including pit stop time and traffic penalty."""
        total_time = 0.0
        sc_discount = 0.38 * self.sc_prob
        effective_pit_loss = self.avg_pit_time * (1.0 - sc_discount)

        traffic_penalty = 0.0
        if self.gap_behind < effective_pit_loss:
            traffic_penalty = (effective_pit_loss - self.gap_behind) * 0.22

        stint_boundaries = [0] + pit_laps + [self.total_laps]

        for i in range(len(stint_boundaries) - 1):
            stint_start = stint_boundaries[i] + 1
            stint_end = stint_boundaries[i + 1]
            comp = compounds[i]

            tire_age = 1
            for race_lap in range(stint_start, stint_end + 1):
                total_time += self._get_lap_time(comp, tire_age, race_lap, is_wet)
                tire_age += 1

            if i < len(stint_boundaries) - 2:
                total_time += effective_pit_loss
                if i == 0:
                    total_time += traffic_penalty

        return total_time

    def compare_strategies(self) -> Dict[int, Dict[str, Any]]:
        """Compares the best 1-, 2- and 3-stop options."""
        is_wet = self.rain_prob >= 0.50
        available_compounds = ['Inter'] if is_wet else ['Soft', 'Medium', 'Hard']

        results = {}
        min_stint = 4

        for num_stops in [1, 2, 3]:
            best_time = float('inf')
            best_config = None

            compound_combos = [
                c for c in itertools.product(available_compounds, repeat=num_stops + 1)
                if self._is_valid_sequence(c, is_wet)
            ]

            if num_stops == 1:
                pit_spaces = [(p1,) for p1 in range(min_stint, self.total_laps - min_stint + 1)]
            elif num_stops == 2:
                pit_spaces = [
                    (p1, p2)
                    for p1 in range(min_stint, self.total_laps - 2 * min_stint + 1)
                    for p2 in range(p1 + min_stint, self.total_laps - min_stint + 1)
                ]
            elif num_stops == 3:
                pit_spaces = [
                    (p1, p2, p3)
                    for p1 in range(min_stint, self.total_laps - 3 * min_stint + 1, 2)
                    for p2 in range(p1 + min_stint, self.total_laps - 2 * min_stint + 1, 2)
                    for p3 in range(p2 + min_stint, self.total_laps - min_stint + 1, 2)
                ]

            for pit_laps in pit_spaces:
                for compounds in compound_combos:
                    t = self._simulate_race(list(pit_laps), list(compounds), is_wet)
                    if t < best_time:
                        best_time = t
                        best_config = {
                            'compounds': compounds,
                            'pit_laps': pit_laps,
                            'total_time': t
                        }

            results[num_stops] = best_config

        return results


def parse_args() -> argparse.Namespace:
    """Defines command-line arguments to configure the race scenario."""
    parser = argparse.ArgumentParser(
        description="F1-ROSE: compares 1/2/3 pit-stop strategies for a given race scenario."
    )
    parser.add_argument("--total-laps", type=int, default=63, help="Total number of laps (default: 63)")
    parser.add_argument("--rain-prob", type=float, default=0.20, help="Rain probability, 0-1 (default: 0.20)")
    parser.add_argument("--sc-prob", type=float, default=0.70, help="Safety Car/VSC probability, 0-1 (default: 0.70)")
    parser.add_argument("--position", type=int, default=6, help="Race position (default: 6)")
    parser.add_argument("--gap-behind", type=float, default=19.0, help="Gap to the car behind, seconds (default: 19.0)")
    parser.add_argument("--avg-pit-time", type=float, default=22.5, help="Average time lost in the pits under green flag, seconds (default: 22.5)")
    parser.add_argument("--deg-anomaly", type=float, default=1.25, help="Abnormal degradation multiplier (default: 1.25)")
    parser.add_argument("--initial-fuel-kg", type=float, default=110.0, help="Initial fuel load, kg (default: 110.0)")
    parser.add_argument("--fuel-cons-per-lap", type=float, default=2.07, help="Average fuel consumption, kg/lap (default: 2.07)")
    parser.add_argument("--fuel-sensitivity", type=float, default=0.035, help="Lap time sensitivity to weight, s/kg (default: 0.035)")
    parser.add_argument("--base-lap-time", type=float, default=82.0, help="Theoretical reference lap time, light car on new Soft tires, seconds (default: 82.0)")
    # parse_known_args instead of parse_args: ignores unrecognized arguments (e.g. -f injected
    # automatically by Jupyter/Google Colab for its own kernel) instead of raising an error.
    args, _ = parser.parse_known_args()
    return args


if __name__ == "__main__":
    args = parse_args()

    tire_lifespan = {'Soft': 14, 'Medium': 24, 'Hard': 36, 'Inter': 22}
    compound_delta = {'Soft': 0.0, 'Medium': 0.6, 'Hard': 1.25, 'Inter': 0.0}

    sim = AdvancedF1StrategyOptimizer(
        total_laps=args.total_laps,
        rain_prob=args.rain_prob,
        tire_lifespan=tire_lifespan,
        compound_delta=compound_delta,
        sc_prob=args.sc_prob,
        position=args.position,
        gap_behind=args.gap_behind,
        avg_pit_time=args.avg_pit_time,
        deg_anomaly=args.deg_anomaly,
        initial_fuel_kg=args.initial_fuel_kg,
        fuel_cons_per_lap=args.fuel_cons_per_lap,
        fuel_sensitivity=args.fuel_sensitivity,
        base_lap_time=args.base_lap_time
    )

    analysis = sim.compare_strategies()

    print("Comparing 1-stop, 2-stop and 3-stop strategies")
    print("-" * 50)

    for stops, data in analysis.items():
        compounds_str = " -> ".join(data['compounds'])
        laps_str = ", ".join([f"lap {p}" for p in data['pit_laps']])
        time_min = data['total_time'] / 60.0

        print(f"\n{stops}-stop strategy")
        print(f"  compounds: {compounds_str}")
        print(f"  pit laps: {laps_str}")

        for i, pit in enumerate(data['pit_laps'], start=1):
            window_start = max(1, pit - 1)
            window_end = min(sim.total_laps, pit + 1)
            print(f"  pit window {i}: laps {window_start}-{window_end}")

        print(f"  total time: {data['total_time']:.2f} s ({time_min:.2f} min)")

    best_stops = min(analysis, key=lambda k: analysis[k]['total_time'])
    delta_vs_worst = max(analysis[k]['total_time'] for k in analysis) - analysis[best_stops]['total_time']

    print("\n" + "-" * 50)
    print(f"Best strategy: {best_stops} stop(s)")
    print(f"Gap to worst option: {delta_vs_worst:.2f} s")
