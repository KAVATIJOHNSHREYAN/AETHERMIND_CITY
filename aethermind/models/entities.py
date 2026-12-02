import uuid
from sqlalchemy import Column, Integer, String, Float, Boolean, ForeignKey, JSON
from aethermind.core.database import Base


class CityState(Base):
    __tablename__ = "city_state"

    id = Column(Integer, primary_key=True, index=True)
    tick = Column(Integer, default=0, nullable=False)
    sim_hour = Column(Integer, default=6, nullable=False)
    sim_day = Column(Integer, default=1, nullable=False)
    speed = Column(Float, default=1.0, nullable=False)
    is_running = Column(Boolean, default=True, nullable=False)
    gdp = Column(Float, default=125000.0, nullable=False)
    inflation_rate = Column(Float, default=2.1, nullable=False)
    unemployment_rate = Column(Float, default=5.0, nullable=False)
    government_budget = Column(Float, default=500000.0, nullable=False)
    tax_rate = Column(Float, default=0.15, nullable=False)
    interest_rate = Column(Float, default=0.04, nullable=False)
    avg_property_value = Column(Float, default=150000.0, nullable=False)


class Building(Base):
    __tablename__ = "buildings"

    id = Column(Integer, primary_key=True, index=True)
    uuid = Column(String(36), unique=True, default=lambda: str(uuid.uuid4()), nullable=False, index=True)
    name = Column(String(120), nullable=False)
    building_type = Column(String(50), nullable=False, index=True)
    x = Column(Integer, nullable=False)
    y = Column(Integer, nullable=False)
    capacity = Column(Integer, default=20, nullable=False)
    occupancy = Column(Integer, default=0, nullable=False)
    status = Column(String(30), default="operational", nullable=False)
    maintenance_level = Column(Float, default=95.0, nullable=False)
    operating_hours = Column(String(30), default="00:00-24:00", nullable=False)
    balance = Column(Float, default=10000.0, nullable=False)
    revenue = Column(Float, default=0.0, nullable=False)
    expenses = Column(Float, default=0.0, nullable=False)
    price_level = Column(Float, default=1.0, nullable=False)
    is_bankrupt = Column(Boolean, default=False, nullable=False)
    employee_count = Column(Integer, default=0, nullable=False)
    owner_id = Column(Integer, nullable=True)
    property_value = Column(Float, default=150000.0, nullable=False)


class Citizen(Base):
    __tablename__ = "citizens"

    id = Column(Integer, primary_key=True, index=True)
    uuid = Column(String(36), unique=True, default=lambda: str(uuid.uuid4()), nullable=False, index=True)
    name = Column(String(100), unique=True, nullable=False)
    age = Column(Integer, nullable=False)
    gender = Column(String(20), nullable=False)
    occupation = Column(String(80), nullable=False)
    education = Column(String(60), default="Bachelor's", nullable=False)
    home_id = Column(Integer, ForeignKey("buildings.id"), nullable=False)
    workplace_id = Column(Integer, ForeignKey("buildings.id"), nullable=True)
    salary = Column(Float, default=100.0, nullable=False)
    energy = Column(Float, default=100.0, nullable=False)
    happiness = Column(Float, default=80.0, nullable=False)
    health = Column(Float, default=95.0, nullable=False)
    money = Column(Float, default=1000.0, nullable=False)
    savings = Column(Float, default=500.0, nullable=False)
    investments = Column(Float, default=0.0, nullable=False)
    loan_balance = Column(Float, default=0.0, nullable=False)
    owns_home = Column(Boolean, default=False, nullable=False)
    rent_cost = Column(Float, default=15.0, nullable=False)
    taxes_paid = Column(Float, default=0.0, nullable=False)
    personality_traits = Column(JSON, nullable=False)
    skills = Column(JSON, default=list, nullable=False)
    goals = Column(JSON, default=list, nullable=False)
    memory = Column(JSON, default=list, nullable=False)
    current_state = Column(String(40), default="sleeping", nullable=False)
    current_x = Column(Float, default=0.0, nullable=False)
    current_y = Column(Float, default=0.0, nullable=False)
    is_employed = Column(Boolean, default=True, nullable=False)
    fitness_score = Column(Float, default=0.7, nullable=False)
    decision_reasoning = Column(String(255), default="Initialized BDI loop", nullable=False)
    algorithm_influence = Column(String(80), default="Fuzzy Logic + DEAP", nullable=False)
    criminal_tendency = Column(Float, default=0.05, nullable=False)
    in_prison_ticks = Column(Integer, default=0, nullable=False)


class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, index=True)
    tick = Column(Integer, nullable=False, index=True)
    from_type = Column(String(30), nullable=False)
    from_id = Column(Integer, nullable=False)
    to_type = Column(String(30), nullable=False)
    to_id = Column(Integer, nullable=False)
    amount = Column(Float, nullable=False)
    category = Column(String(40), nullable=False)
    description = Column(String(200), nullable=False)


class CitizenRelationship(Base):
    __tablename__ = "citizen_relationships"

    id = Column(Integer, primary_key=True, index=True)
    citizen_a_id = Column(Integer, ForeignKey("citizens.id"), nullable=False, index=True)
    citizen_b_id = Column(Integer, ForeignKey("citizens.id"), nullable=False, index=True)
    relationship_type = Column(String(30), default="friend", nullable=False)  # friend, family, colleague, rival
    trust = Column(Float, default=0.5, nullable=False)
    affinity = Column(Float, default=0.5, nullable=False)
    last_interaction_tick = Column(Integer, default=0, nullable=False)


class GovernorPolicy(Base):
    __tablename__ = "governor_policies"

    id = Column(Integer, primary_key=True, index=True)
    tick = Column(Integer, nullable=False, index=True)
    domain = Column(String(40), nullable=False)
    prediction = Column(String(200), nullable=False)
    policy_action = Column(String(200), nullable=False)
    reasoning = Column(String(300), nullable=False)
    confidence = Column(Float, default=0.85, nullable=False)
    success_score = Column(Float, default=80.0, nullable=False)
    status = Column(String(20), default="applied", nullable=False)  # recommended, applied
    impact_delta = Column(Float, default=0.0, nullable=False)


class WorldEvent(Base):
    __tablename__ = "world_events"

    id = Column(Integer, primary_key=True, index=True)
    tick = Column(Integer, nullable=False, index=True)
    event_type = Column(String(50), nullable=False)
    severity = Column(Float, default=0.5, nullable=False)
    duration_ticks = Column(Integer, default=10, nullable=False)
    remaining_ticks = Column(Integer, default=10, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    recovery_progress = Column(Float, default=0.0, nullable=False)
    damage_cost = Column(Float, default=0.0, nullable=False)
    government_response = Column(String(200), default="Monitoring", nullable=False)


class ExperimentRun(Base):
    __tablename__ = "experiment_runs"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    preset = Column(String(60), default="Balanced", nullable=False)
    algorithm = Column(String(80), default="Fuzzy + DEAP GA + PSO", nullable=False)
    ticks_run = Column(Integer, default=0, nullable=False)
    avg_happiness = Column(Float, default=0.0, nullable=False)
    avg_fitness = Column(Float, default=0.0, nullable=False)
    gdp = Column(Float, default=0.0, nullable=False)
    resilience_score = Column(Float, default=0.0, nullable=False)


class CrimeIncident(Base):
    __tablename__ = "crime_incidents"

    id = Column(Integer, primary_key=True, index=True)
    tick = Column(Integer, nullable=False, index=True)
    crime_type = Column(String(40), nullable=False)  # Theft, Assault
    perpetrator_id = Column(Integer, ForeignKey("citizens.id"), nullable=False)
    victim_id = Column(Integer, ForeignKey("citizens.id"), nullable=False)
    status = Column(String(30), default="reported", nullable=False)  # reported, investigating, court, convicted, acquitted
    sentence_ticks = Column(Integer, default=0, nullable=False)
    predicted_risk = Column(Float, default=0.1, nullable=False)


class EnvironmentState(Base):
    __tablename__ = "environment_state"

    id = Column(Integer, primary_key=True, index=True)
    season = Column(String(20), default="Spring", nullable=False)
    weather = Column(String(30), default="Clear", nullable=False)
    temperature_c = Column(Float, default=22.0, nullable=False)
    air_pollution = Column(Float, default=18.0, nullable=False)
    water_availability = Column(Float, default=92.0, nullable=False)
    electricity_usage_mw = Column(Float, default=450.0, nullable=False)
    renewable_share = Column(Float, default=38.0, nullable=False)


class PoliticalState(Base):
    __tablename__ = "political_state"

    id = Column(Integer, primary_key=True, index=True)
    ruling_party = Column(String(60), default="Technocratic Progress Party", nullable=False)
    mayor_name = Column(String(80), default="Mayor Elena Vance", nullable=False)
    public_approval = Column(Float, default=68.0, nullable=False)
    next_election_tick = Column(Integer, default=24, nullable=False)
    debate_topic = Column(String(160), default="Green Energy vs Industrial Growth", nullable=False)


class StockAsset(Base):
    __tablename__ = "stock_assets"

    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String(12), unique=True, nullable=False)
    company_name = Column(String(100), nullable=False)
    price = Column(Float, default=100.0, nullable=False)
    change_pct = Column(Float, default=0.0, nullable=False)
    market_regime = Column(String(20), default="Bull", nullable=False)  # Bull, Crash, Bubble


class CityInstance(Base):
    __tablename__ = "city_instances"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    population = Column(Integer, default=100, nullable=False)
    gdp = Column(Float, default=125000.0, nullable=False)
    happiness = Column(Float, default=80.0, nullable=False)
    resilience_score = Column(Float, default=85.0, nullable=False)
    safety_index = Column(Float, default=90.0, nullable=False)
    overall_score = Column(Float, default=85.0, nullable=False)
