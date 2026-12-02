import random
import uuid
from typing import List
from sqlalchemy.orm import Session

from aethermind.models.entities import (
    Building,
    Citizen,
    CityState,
    EnvironmentState,
    PoliticalState,
    StockAsset,
)

SEASONS = ["Spring", "Summer", "Autumn", "Winter"]
WEATHERS = ["Clear", "Cloudy", "Rain", "Windy", "Heatwave"]
PARTIES = [
    ("Technocratic Progress Party", "Mayor Elena Vance"),
    ("Civic Sustainability Coalition", "Mayor Marcus Chen"),
    ("Free Market Innovation Party", "Mayor Aria Sterling"),
]
DEBATES = [
    "Green Energy vs Industrial Growth",
    "Universal Healthcare vs Tax Cuts",
    "Affordable Housing Construction",
    "AI Automation & Employment",
]


def step_housing_and_businesses(
    db: Session, city: CityState, buildings: List[Building], citizens: List[Citizen]
) -> None:
    # Phase 17: Business competition & automatic opening
    shops = [b for b in buildings if b.building_type in {"restaurant", "shop", "shopping_mall"} and not b.is_bankrupt]
    for s in shops:
        s.price_level = round(max(0.75, min(1.5, s.price_level + random.uniform(-0.03, 0.03))), 2)

    if city.tick % 20 == 0 and len(buildings) < 30:
        btype = random.choice(["shop", "restaurant", "office", "apartment"])
        nb = Building(
            uuid=str(uuid.uuid4()),
            name=f"Aether {btype.title()} #{len(buildings)+1}",
            building_type=btype,
            x=random.randint(1, 18),
            y=random.randint(1, 18),
            capacity=30,
            balance=25000.0,
            property_value=city.avg_property_value,
        )
        db.add(nb)

    # Phase 18: Housing ownership, mortgages & moving
    for c in citizens:
        if not c.owns_home and c.savings > 2500.0 and random.random() < 0.08:
            c.owns_home = True
            c.savings = round(c.savings - 1500.0, 2)
            c.loan_balance = round(c.loan_balance + 12000.0, 2)
            c.happiness = min(100.0, round(c.happiness + 8.0, 1))


def step_environment(
    db: Session, city: CityState, buildings: List[Building], citizens: List[Citizen]
) -> EnvironmentState:
    env = db.query(EnvironmentState).first()
    if not env:
        env = EnvironmentState()
        db.add(env)
        db.flush()

    env.season = SEASONS[(city.sim_day // 7) % 4]
    if city.tick % 4 == 0:
        env.weather = random.choice(WEATHERS)
    base_temp = {"Spring": 20.0, "Summer": 31.0, "Autumn": 16.0, "Winter": 5.0}[env.season]
    env.temperature_c = round(base_temp + random.uniform(-2.5, 3.5), 1)
    factories = sum(1 for b in buildings if b.building_type == "factory" and not b.is_bankrupt)
    env.air_pollution = round(max(5.0, min(95.0, 15.0 + factories * 4.5 + random.uniform(-2.0, 3.0))), 1)
    env.water_availability = round(max(40.0, min(100.0, env.water_availability + (2.0 if env.weather == "Rain" else -0.3))), 1)
    env.electricity_usage_mw = round(300.0 + len(buildings) * 12.5 + random.uniform(-10.0, 15.0), 1)
    env.renewable_share = round(min(90.0, env.renewable_share + 0.1), 1)

    if env.air_pollution > 65.0:
        for c in citizens[:20]:
            c.health = max(20.0, round(c.health - 0.5, 1))
    return env


def step_politics(db: Session, city: CityState, citizens: List[Citizen]) -> PoliticalState:
    pol = db.query(PoliticalState).first()
    if not pol:
        pol = PoliticalState()
        db.add(pol)
        db.flush()

    pop = len(citizens) or 1
    avg_happy = sum(c.happiness for c in citizens) / pop
    pol.public_approval = round(max(10.0, min(95.0, 0.7 * avg_happy + 0.3 * (100.0 - city.unemployment_rate))), 1)

    if city.tick >= pol.next_election_tick:
        pol.next_election_tick = city.tick + 24
        pol.debate_topic = random.choice(DEBATES)
        if pol.public_approval < 50.0:
            party, mayor = random.choice(PARTIES)
            pol.ruling_party = party
            pol.mayor_name = mayor
    return pol


def step_financial_market(db: Session, city: CityState, citizens: List[Citizen]) -> List[StockAsset]:
    stocks = db.query(StockAsset).all()
    if not stocks:
        defaults = [
            ("AETH", "AetherMind Tech Corp", 142.5),
            ("CYBF", "CyberFabrics Industrial", 88.0),
            ("FUSN", "Fusion Energy Grid", 115.0),
            ("HYPR", "Hyperion Retail Group", 64.0),
        ]
        for sym, name, price in defaults:
            s = StockAsset(symbol=sym, company_name=name, price=price)
            db.add(s)
            stocks.append(s)
        db.flush()

    regime = "Bull" if city.gdp > 100000 and city.inflation_rate < 4.5 else ("Crash" if city.inflation_rate > 6.0 else "Volatile")
    for s in stocks:
        delta_pct = random.uniform(-0.04, 0.05) if regime == "Bull" else random.uniform(-0.08, 0.03)
        s.change_pct = round(delta_pct * 100.0, 2)
        s.price = round(max(10.0, s.price * (1.0 + delta_pct)), 2)
        s.market_regime = regime

    avg_delta = sum(s.change_pct for s in stocks) / (len(stocks) or 1) / 100.0
    for c in citizens:
        if c.investments > 0:
            c.investments = round(max(0.0, c.investments * (1.0 + avg_delta)), 2)
    return stocks
