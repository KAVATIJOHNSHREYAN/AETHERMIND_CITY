import random
import uuid
from sqlalchemy.orm import Session

from aethermind.core.config import settings
from aethermind.models.entities import Building, Citizen, CityState, Transaction
from aethermind.ci.fuzzy import FuzzyDecisionController
from aethermind.ci.genetic import GeneticEvolutionEngine
from aethermind.ci.pso import SwarmOptimizer
from aethermind.ci.governor import AutonomousAIGovernor
from aethermind.simulation.pathfinding import astar_next_step
from aethermind.simulation.social import step_social_simulation
from aethermind.simulation.events import step_world_events
from aethermind.simulation.crime import step_crime_system
from aethermind.simulation.systems import (
    step_housing_and_businesses,
    step_environment,
    step_politics,
    step_financial_market,
)

FIRST_NAMES = [
    "Aria", "Liam", "Maya", "Noah", "Elena", "Ethan", "Zara", "Lucas", "Nora", "Mason",
    "Chloe", "Oliver", "Sofia", "Elijah", "Amina", "James", "Layla", "Benjamin", "Iris", "Henry",
]
LAST_NAMES = [
    "Vance", "Chen", "Patel", "Kowalski", "Rivera", "Lindqvist", "Okafor", "Sato", "Moreau", "Alvarez",
]
OCCUPATIONS = [
    ("AI Engineer", "Master's", ["Python", "PyTorch", "Optimization"], 180.0),
    ("Data Scientist", "Master's", ["Statistics", "SQL", "ML"], 165.0),
    ("Physician", "Doctorate", ["Diagnostics", "Surgery", "Empathy"], 210.0),
    ("Educator", "Bachelor's", ["Pedagogy", "Mentoring"], 120.0),
    ("Financial Analyst", "Bachelor's", ["Risk Modeling", "Accounting"], 155.0),
    ("Chef", "Associate", ["Culinary Arts", "Nutrition"], 110.0),
    ("Systems Architect", "Master's", ["Distributed Systems", "Cloud"], 195.0),
]

fuzzy = FuzzyDecisionController()
ga_engine = GeneticEvolutionEngine()
pso_engine = SwarmOptimizer()
governor = AutonomousAIGovernor()


def seed_city_if_empty(db: Session) -> None:
    if db.query(Citizen).count() > 0:
        return

    db.add(CityState(tick=0, sim_hour=7, sim_day=1, speed=1.0, is_running=True, gdp=125000.0))

    specs = [
        ("Aether Heights Residences", "residential", 2, 2, 40, 50000.0, "00:00-24:00"),
        ("Nexus Tower Apartments", "apartment", 4, 16, 45, 55000.0, "00:00-24:00"),
        ("Quantum Individual Houses", "house", 16, 3, 25, 40000.0, "00:00-24:00"),
        ("Aether Corporate Offices", "office", 7, 6, 40, 120000.0, "08:00-18:00"),
        ("Aether General Hospital", "hospital", 11, 4, 35, 90000.0, "00:00-24:00"),
        ("Central Police Station", "police_station", 9, 11, 20, 75000.0, "00:00-24:00"),
        ("Metro Fire Station", "fire_station", 14, 9, 20, 70000.0, "00:00-24:00"),
        ("Aether High School", "school", 6, 12, 35, 60000.0, "07:00-16:00"),
        ("AetherMind University", "university", 3, 12, 50, 110000.0, "07:00-21:00"),
        ("Hyperion Shopping Mall", "shopping_mall", 14, 14, 60, 45000.0, "09:00-22:00"),
        ("Synapse Bistro", "restaurant", 8, 8, 25, 18000.0, "07:00-23:00"),
        ("Central Neural Park", "park", 12, 12, 80, 30000.0, "05:00-23:00"),
        ("CyberFabrics Factory", "factory", 17, 17, 45, 95000.0, "06:00-22:00"),
        ("Fusion Power Plant", "power_plant", 18, 2, 20, 150000.0, "00:00-24:00"),
        ("Aether Central Bank", "bank", 10, 8, 25, 250000.0, "08:00-17:00"),
        ("City Hall & Government", "government", 8, 3, 30, 200000.0, "08:00-17:00"),
    ]
    buildings = []
    for name, btype, x, y, cap, bal, hours in specs:
        b = Building(
            uuid=str(uuid.uuid4()),
            name=name,
            building_type=btype,
            x=x,
            y=y,
            capacity=cap,
            occupancy=0,
            status="operational",
            maintenance_level=round(random.uniform(88.0, 99.5), 1),
            operating_hours=hours,
            balance=bal,
        )
        db.add(b)
        buildings.append(b)
    db.flush()

    homes = [b for b in buildings if b.building_type in {"residential", "apartment", "house"}]
    workplaces = [b for b in buildings if b.building_type not in {"residential", "apartment", "house", "park"}]

    used = set()
    for _ in range(settings.INITIAL_POPULATION):
        while True:
            name = f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}"
            if name not in used:
                used.add(name)
                break
        home = random.choice(homes)
        employed = random.random() < 0.92
        wp = random.choice(workplaces) if employed else None
        if wp:
            wp.employee_count += 1
        occ, edu, skills, base_sal = random.choice(OCCUPATIONS)
        db.add(Citizen(
            uuid=str(uuid.uuid4()),
            name=name,
            age=random.randint(20, 62),
            gender=random.choice(["Female", "Male", "Non-Binary"]),
            occupation=occ if employed else "Job Seeker",
            education=edu,
            home_id=home.id,
            workplace_id=wp.id if wp else None,
            salary=round(base_sal * random.uniform(0.85, 1.25), 2) if employed else 0.0,
            energy=round(random.uniform(70.0, 100.0), 1),
            happiness=round(random.uniform(65.0, 95.0), 1),
            health=round(random.uniform(75.0, 100.0), 1),
            money=round(random.uniform(800.0, 4500.0), 2),
            personality_traits={
                "openness": round(random.uniform(0.2, 0.95), 2),
                "conscientiousness": round(random.uniform(0.2, 0.95), 2),
                "extraversion": round(random.uniform(0.2, 0.95), 2),
            },
            skills=skills,
            goals=["Maximize financial stability", "Achieve work-life equilibrium"],
            memory=[{"tick": 0, "event": "Arrived in AetherMind City", "impact": 0.5}],
            current_state="at_home",
            current_x=float(home.x),
            current_y=float(home.y),
            is_employed=employed,
            fitness_score=round(random.uniform(0.55, 0.90), 3),
        ))
    db.commit()


def step_simulation(db: Session) -> dict:
    city = db.query(CityState).first()
    if not city:
        return {}
    if city.is_running:
        city.tick += 1
        city.sim_hour = (city.sim_hour + 1) % 24
        if city.sim_hour == 0:
            city.sim_day += 1

        buildings = {b.id: b for b in db.query(Building).all()}
        for b in buildings.values():
            b.occupancy = 0
        restaurants = [b for b in buildings.values() if b.building_type == "restaurant" and not b.is_bankrupt]
        shops = [b for b in buildings.values() if b.building_type in {"shop", "shopping_mall"} and not b.is_bankrupt]
        hospitals = [b for b in buildings.values() if b.building_type == "hospital" and not b.is_bankrupt]
        banks = [b for b in buildings.values() if b.building_type == "bank" and not b.is_bankrupt]
        citizens = db.query(Citizen).all()
        tick_gdp = 0.0

        for c in citizens:
            action, reasoning, decision_score = fuzzy.evaluate(c.energy, c.health, c.money, c.happiness, city.sim_hour)
            c.current_state = action
            c.decision_reasoning = f"{reasoning} (Decision Score: {decision_score:.2f})"
            c.fitness_score = ga_engine.compute_fitness(c.money, c.happiness, c.health, c.energy)
            c.algorithm_influence = "Fuzzy + DEAP GA + PySwarms PSO"
            target_b = buildings.get(c.home_id)

            if action == "working" and c.workplace_id in buildings:
                target_b = buildings[c.workplace_id]
                if not target_b.is_bankrupt:
                    gross = round(c.salary / 8.0, 2)
                    tax = round(gross * city.tax_rate, 2)
                    net = round(gross - tax, 2)
                    c.money = round(c.money + net, 2)
                    c.taxes_paid = round(c.taxes_paid + tax, 2)
                    city.government_budget = round(city.government_budget + tax, 2)
                    target_b.expenses = round(target_b.expenses + gross, 2)
                    target_b.balance = round(target_b.balance - gross, 2)
                    c.energy = max(0.0, round(c.energy - 5.5, 1))
                    tick_gdp += gross
                    # Auto-save 15% of net income
                    save_amt = round(net * 0.15, 2)
                    if c.money >= save_amt:
                        c.money = round(c.money - save_amt, 2)
                        c.savings = round(c.savings + save_amt, 2)
                        if c.savings > 2000.0:
                            inv = round(c.savings * 0.1, 2)
                            c.savings = round(c.savings - inv, 2)
                            c.investments = round(c.investments + inv * (1.0 + city.interest_rate), 2)
            elif action == "eating" and restaurants:
                target_b = random.choice(restaurants)
                cost = round(18.0 * target_b.price_level, 2)
                if c.money >= cost:
                    c.money = round(c.money - cost, 2)
                    target_b.revenue = round(target_b.revenue + cost, 2)
                    target_b.balance = round(target_b.balance + cost, 2)
                    c.energy = min(100.0, round(c.energy + 12.0, 1))
                    c.happiness = min(100.0, round(c.happiness + 4.0, 1))
                    tick_gdp += cost
            elif action == "shopping" and shops:
                target_b = random.choice(shops)
                cost = round(25.0 * target_b.price_level, 2)
                if c.money >= cost:
                    c.money = round(c.money - cost, 2)
                    target_b.revenue = round(target_b.revenue + cost, 2)
                    target_b.balance = round(target_b.balance + cost, 2)
                    c.happiness = min(100.0, round(c.happiness + 3.0, 1))
                    tick_gdp += cost
            elif action == "healthcare" and hospitals:
                target_b = random.choice(hospitals)
                cost = round(40.0 * target_b.price_level, 2)
                if c.money >= cost:
                    c.money = round(c.money - cost, 2)
                    target_b.revenue = round(target_b.revenue + cost, 2)
                    target_b.balance = round(target_b.balance + cost, 2)
                    c.health = min(100.0, round(c.health + 20.0, 1))
                    tick_gdp += cost
            elif action == "sleeping":
                c.energy = min(100.0, round(c.energy + 12.0, 1))
                c.health = min(100.0, round(c.health + 1.5, 1))
            else:
                c.energy = min(100.0, round(c.energy + 4.0, 1))

            # Daily rent & bank loan support at midnight
            if city.sim_hour == 0:
                if not c.owns_home and c.money >= c.rent_cost:
                    c.money = round(c.money - c.rent_cost, 2)
                if c.money < 100.0 and banks:
                    loan = 300.0
                    c.money = round(c.money + loan, 2)
                    c.loan_balance = round(c.loan_balance + loan * (1.0 + city.interest_rate), 2)
                    banks[0].balance = round(banks[0].balance - loan, 2)

            if target_b:
                nx, ny = astar_next_step((int(round(c.current_x)), int(round(c.current_y))), (target_b.x, target_b.y))
                c.current_x = float(nx)
                c.current_y = float(ny)
                if nx == target_b.x and ny == target_b.y:
                    target_b.occupancy += 1

        # Business lifecycle: expand, fail/close, reopen
        unemployed = [c for c in citizens if not c.is_employed]
        for b in buildings.values():
            if b.building_type in {"residential", "apartment", "house", "park"}:
                continue
            if b.balance < 0 and not b.is_bankrupt:
                b.is_bankrupt = True
                b.status = "closed"
            elif b.is_bankrupt and city.government_budget > 25000.0 and random.random() < 0.15:
                # Government bailout / business reopening
                city.government_budget = round(city.government_budget - 15000.0, 2)
                b.balance = 15000.0
                b.is_bankrupt = False
                b.status = "operational"
            elif not b.is_bankrupt and b.revenue > b.expenses * 1.25 and b.balance > 30000.0:
                b.capacity += 1
                b.property_value = round(b.property_value * 1.005, 2)
                if unemployed:
                    hire = unemployed.pop(0)
                    hire.is_employed = True
                    hire.workplace_id = b.id
                    hire.salary = 120.0
                    hire.occupation = f"{b.building_type.title()} Specialist"
                    b.employee_count += 1

        pop = len(citizens) or 1
        employed = sum(1 for c in citizens if c.is_employed)
        city.unemployment_rate = round(100.0 - (employed / pop) * 100.0, 2)
        city.gdp = round(city.gdp * 0.95 + tick_gdp * 10.0, 2)
        city.inflation_rate = round(max(0.5, min(8.0, 2.0 + (tick_gdp / 5000.0) - 0.5)), 2)
        city.avg_property_value = round(sum(b.property_value for b in buildings.values()) / (len(buildings) or 1), 2)
        step_social_simulation(db, citizens, city.tick)
        governor.observe_and_act(db, city, citizens, list(buildings.values()))
        resilience = step_world_events(db, city, citizens, list(buildings.values()))
        crime_stats = step_crime_system(db, city, citizens)
        step_housing_and_businesses(db, city, list(buildings.values()), citizens)
        step_environment(db, city, list(buildings.values()), citizens)
        step_politics(db, city, citizens)
        step_financial_market(db, city, citizens)
        db.commit()

    citizens = db.query(Citizen).all()
    buildings = db.query(Building).all()
    pop = len(citizens) or 1
    employed = sum(1 for c in citizens if c.is_employed)
    avg_happy = round(sum(c.happiness for c in citizens) / pop, 1)
    avg_fit = round(sum(c.fitness_score for c in citizens) / pop, 4)
    ga_res = ga_engine.evolve_step(avg_fit)
    pso_cost = pso_engine.optimize_step(avg_happy, city.unemployment_rate)
    return {
        "tick": city.tick,
        "sim_day": city.sim_day,
        "sim_hour": city.sim_hour,
        "speed": city.speed,
        "is_running": city.is_running,
        "population": len(citizens),
        "avg_happiness": avg_happy,
        "avg_wealth": round(sum(c.money for c in citizens) / pop, 2),
        "employment_rate": round((employed / pop) * 100.0, 1),
        "gdp": city.gdp,
        "inflation_rate": city.inflation_rate,
        "unemployment_rate": city.unemployment_rate,
        "government_budget": city.government_budget,
        "avg_property_value": city.avg_property_value,
        "total_savings": round(sum(c.savings for c in citizens), 2),
        "total_loans": round(sum(c.loan_balance for c in citizens), 2),
        "active_businesses": sum(1 for b in buildings if not b.is_bankrupt),
        "bankrupt_businesses": sum(1 for b in buildings if b.is_bankrupt),
        "generation": ga_res["generation"],
        "avg_fitness": avg_fit,
        "best_fitness": ga_res["best_fitness"],
        "pso_cost": pso_cost,
        "fitness_history": ga_engine.fitness_history,
        "pso_history": pso_engine.cost_history,
        "resilience_score": round(min(100.0, max(0.0, 0.5 * avg_happy + 0.5 * (sum(c.health for c in citizens) / pop))), 1),
        "safety_index": round(max(0.0, 95.0 - city.unemployment_rate * 0.8), 1),
    }
