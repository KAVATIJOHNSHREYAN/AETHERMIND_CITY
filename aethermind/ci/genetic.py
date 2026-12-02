import random
from typing import Dict, List
from deap import base, creator, tools

if not hasattr(creator, "FitnessMax"):
    creator.create("FitnessMax", base.Fitness, weights=(1.0,))
if not hasattr(creator, "Individual"):
    creator.create("Individual", list, fitness=creator.FitnessMax)


class GeneticEvolutionEngine:
    """
    DEAP-powered Evolutionary Computing engine that evolves citizen
    optimization weights [career, health, relationships, education]
    and tracks generation & fitness convergence.
    """

    def __init__(self) -> None:
        self.generation = 1
        self.fitness_history: List[float] = []
        self.toolbox = base.Toolbox()
        self.toolbox.register("attr_float", random.uniform, 0.1, 1.0)
        self.toolbox.register(
            "individual", tools.initRepeat, creator.Individual, self.toolbox.attr_float, n=4
        )
        self.toolbox.register("population", tools.initRepeat, list, self.toolbox.individual)
        self.toolbox.register("mate", tools.cxBlend, alpha=0.3)
        self.toolbox.register("mutate", tools.mutGaussian, mu=0.0, sigma=0.1, indpb=0.25)
        self.toolbox.register("select", tools.selTournament, tournsize=3)

    @staticmethod
    def compute_fitness(money: float, happiness: float, health: float, energy: float) -> float:
        w = min(money / 5000.0, 1.0)
        h = happiness / 100.0
        hl = health / 100.0
        e = energy / 100.0
        return round(0.35 * w + 0.30 * h + 0.20 * hl + 0.15 * e, 4)

    def evolve_step(self, avg_fitness: float) -> Dict[str, float]:
        self.generation += 1
        pop = self.toolbox.population(n=12)
        for ind in pop:
            ind.fitness.values = (sum(ind) / 4.0 + avg_fitness * 0.5,)
        offspring = self.toolbox.select(pop, len(pop))
        offspring = list(map(self.toolbox.clone, offspring))
        best = tools.selBest(offspring, 1)[0]
        best_val = round(min(1.0, max(avg_fitness, float(sum(best) / 4.0))), 4)
        self.fitness_history.append(best_val)
        if len(self.fitness_history) > 40:
            self.fitness_history = self.fitness_history[-40:]
        return {"generation": self.generation, "best_fitness": best_val}
