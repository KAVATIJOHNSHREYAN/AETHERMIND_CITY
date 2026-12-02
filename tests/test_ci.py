from aethermind.ci.fuzzy import FuzzyDecisionController
from aethermind.ci.genetic import GeneticEvolutionEngine
from aethermind.ci.pso import SwarmOptimizer
from aethermind.simulation.pathfinding import astar_next_step


def test_fuzzy_controller_health_priority():
    fuzzy = FuzzyDecisionController()
    action, reason, score = fuzzy.evaluate(energy=80.0, health=15.0, money=1000.0, happiness=80.0, sim_hour=12)
    assert action == "healthcare"
    assert score > 0.6
    assert "Hospital" in reason


def test_genetic_evolution_engine():
    ga = GeneticEvolutionEngine()
    fit = ga.compute_fitness(money=2500.0, happiness=80.0, health=90.0, energy=85.0)
    assert 0.0 <= fit <= 1.0
    res = ga.evolve_step(fit)
    assert res["generation"] >= 2
    assert 0.0 <= res["best_fitness"] <= 1.0


def test_pso_optimizer():
    pso = SwarmOptimizer()
    cost = pso.optimize_step(avg_happiness=75.0, unemployment_rate=5.0)
    assert cost >= 0.0


def test_astar_pathfinding():
    nxt = astar_next_step((2, 2), (5, 5))
    assert nxt != (2, 2)
    assert astar_next_step((5, 5), (5, 5)) == (5, 5)
