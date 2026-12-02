from typing import List
import numpy as np
import pyswarms as ps


class SwarmOptimizer:
    """
    PySwarms Particle Swarm Optimization (PSO) engine for city-wide
    resource, career, and housing allocation optimization.
    """

    def __init__(self) -> None:
        self.cost_history: List[float] = []

    def optimize_step(self, avg_happiness: float, unemployment_rate: float) -> float:
        target_vec = np.array([1.0 - (avg_happiness / 100.0), unemployment_rate / 100.0])

        def objective(x: np.ndarray) -> np.ndarray:
            return np.sum((x - target_vec) ** 2, axis=1)

        optimizer = ps.single.GlobalBestPSO(
            n_particles=10,
            dimensions=2,
            options={"c1": 0.5, "c2": 0.3, "w": 0.9},
        )
        cost, _ = optimizer.optimize(objective, iters=5, verbose=False)
        cost_val = round(float(cost), 5)
        self.cost_history.append(cost_val)
        if len(self.cost_history) > 40:
            self.cost_history = self.cost_history[-40:]
        return cost_val
