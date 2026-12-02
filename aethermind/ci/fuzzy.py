from typing import Tuple
import numpy as np


class FuzzyDecisionController:
    @staticmethod
    def _trapmf(x: float, a: float, b: float, c: float, d: float) -> float:
        if x <= a or x >= d:
            return 0.0
        if b <= x <= c:
            return 1.0
        if a < x < b:
            return (x - a) / (b - a)
        return (d - x) / (d - c)

    def evaluate(
        self, energy: float, health: float, money: float, happiness: float, sim_hour: int
    ) -> Tuple[str, str, float]:
        low_energy = self._trapmf(energy, -1, 0, 20, 40)
        low_health = self._trapmf(health, -1, 0, 30, 55)
        low_money = self._trapmf(money, -100, 0, 150, 400)
        low_happiness = self._trapmf(happiness, -1, 0, 25, 50)

        if low_health > 0.6:
            return ("healthcare", f"Fuzzy Health Critical (μ={low_health:.2f}) -> Hospital", float(low_health))
        if low_energy > 0.65 or sim_hour >= 22 or sim_hour < 6:
            return ("sleeping", f"Fuzzy Fatigue/Circadian (μ={low_energy:.2f}, hr={sim_hour}) -> Sleeping", float(max(low_energy, 0.8)))
        if 8 <= sim_hour < 17:
            return ("working", f"Fuzzy Work Drive (μ_money={low_money:.2f}, hr={sim_hour}) -> Working", float(max(0.6, low_money)))
        if 17 <= sim_hour < 20:
            if low_happiness > 0.4 or np.random.random() < 0.55:
                return ("eating", f"Fuzzy Dining (μ_happy={low_happiness:.2f}) -> Restaurant", 0.7)
            return ("shopping", f"Fuzzy Consumption (money=${money:.0f}) -> Shopping", 0.6)
        if 6 <= sim_hour < 8:
            return ("commuting", f"Fuzzy Morning Routine (energy={energy:.0f}%) -> Commuting", 0.65)
        return ("at_home", f"Fuzzy Equilibrium (energy={energy:.0f}%) -> Resting at home", 0.4)
