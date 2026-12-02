from pathlib import Path
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from aethermind.core.database import Base, engine, SessionLocal
from aethermind.models.entities import (
    Building, Citizen, CityState, CrimeIncident, ExperimentRun, GovernorPolicy, StockAsset, WorldEvent
)
from aethermind.simulation.engine import seed_city_if_empty, step_simulation
from aethermind.simulation.events import trigger_world_event
from aethermind.ci.benchmarks import ALGORITHMS, run_algorithm_benchmark

st.set_page_config(
    page_title="AetherMind City",
    page_icon="aethermind/static/logo.jpg",
    layout="wide",
)

Base.metadata.create_all(bind=engine)
db_init = SessionLocal()
try:
    seed_city_if_empty(db_init)
finally:
    db_init.close()

with st.sidebar:
    st.image("aethermind/static/logo.jpg", width=72)
    st.title("AetherMind City")
    if st.button("Step Simulation (+1 Tick)", use_container_width=True, type="primary"):
        db = SessionLocal()
        try:
            step_simulation(db)
        finally:
            db.close()
    if st.button("Trigger World Event", use_container_width=True):
        db = SessionLocal()
        try:
            cs = db.query(CityState).first()
            if cs:
                trigger_world_event(db, cs.tick)
                db.commit()
        finally:
            db.close()

db = SessionLocal()
try:
    city = db.query(CityState).first()
    citizens = db.query(Citizen).order_by(Citizen.id.asc()).all()
    buildings = db.query(Building).order_by(Building.id.asc()).all()
    policies = db.query(GovernorPolicy).order_by(GovernorPolicy.id.desc()).limit(15).all()
    events = db.query(WorldEvent).order_by(WorldEvent.id.desc()).limit(15).all()
    crimes = db.query(CrimeIncident).order_by(CrimeIncident.id.desc()).limit(15).all()
    stocks = db.query(StockAsset).all()
    exps = db.query(ExperimentRun).order_by(ExperimentRun.id.desc()).limit(15).all()

    pop = len(citizens) or 1
    avg_happy = round(sum(c.happiness for c in citizens) / pop, 1)
    avg_wealth = round(sum(c.money for c in citizens) / pop, 2)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Population", len(citizens), f"Day {city.sim_day if city else 1} • {city.sim_hour if city else 7:02d}:00")
    c2.metric("Avg Happiness", f"{avg_happy}%")
    c3.metric("Avg Wealth", f"${avg_wealth:,.2f}")
    c4.metric("City GDP", f"${city.gdp:,.2f}" if city else "$0")

    t_3d, t_cit, t_econ, t_gov, t_lab = st.tabs(
        ["3D Mumbai Twin", "AI Citizens (100)", "Economy & Market", "AI Governor & Events", "Research Lab"]
    )

    with t_3d:
        html_path = Path("aethermind/static/mumbai3d.html")
        if html_path.exists():
            components.html(html_path.read_text(encoding="utf-8"), height=620, scrolling=False)

    with t_cit:
        df_cit = pd.DataFrame([
            {
                "Name": c.name, "Occupation": c.occupation, "State": c.current_state,
                "Energy": c.energy, "Health": c.health, "Happiness": c.happiness,
                "Wealth ($)": c.money, "Fitness": c.fitness_score, "AI Reasoning": c.decision_reasoning,
            }
            for c in citizens
        ])
        st.dataframe(df_cit, use_container_width=True, hide_index=True)

    with t_econ:
        st.subheader("Businesses & Infrastructure")
        st.dataframe(
            pd.DataFrame([{"Name": b.name, "Type": b.building_type, "Occupancy": f"{b.occupancy}/{b.capacity}", "Balance ($)": b.balance, "Status": b.status} for b in buildings]),
            use_container_width=True, hide_index=True,
        )
        st.subheader("Financial Market")
        st.dataframe(
            pd.DataFrame([{"Symbol": s.symbol, "Company": s.company_name, "Price ($)": s.price, "Change (%)": s.change_pct, "Regime": s.market_regime} for s in stocks]),
            use_container_width=True, hide_index=True,
        )

    with t_gov:
        st.subheader("Autonomous AI Governor")
        st.dataframe(
            pd.DataFrame([{"Tick": p.tick, "Domain": p.domain, "Policy": p.policy_action, "Confidence": f"{p.confidence*100:.0f}%", "Reasoning": p.reasoning} for p in policies]),
            use_container_width=True, hide_index=True,
        )
        st.subheader("World Events & Crime")
        col_e, col_c = st.columns(2)
        with col_e:
            st.dataframe(pd.DataFrame([{"Tick": e.tick, "Event": e.event_type, "Recovery": f"{e.recovery_progress:.0f}%"} for e in events]), use_container_width=True, hide_index=True)
        with col_c:
            st.dataframe(pd.DataFrame([{"Tick": cr.tick, "Crime": cr.crime_type, "Status": cr.status} for cr in crimes]), use_container_width=True, hide_index=True)

    with t_lab:
        algo = st.selectbox("Algorithm", ALGORITHMS)
        if st.button("Run & Record Benchmark"):
            res = run_algorithm_benchmark(algo, 25, 15)
            db.add(ExperimentRun(
                name=f"Exp-T{city.tick if city else 0}",
                preset="Balanced",
                algorithm=f"{algo} ({res['convergence_ms']}ms)",
                ticks_run=city.tick if city else 0,
                avg_happiness=avg_happy,
                avg_fitness=res["fitness"],
                gdp=city.gdp if city else 0.0,
                resilience_score=round(avg_happy * 0.9, 1),
            ))
            db.commit()
            st.rerun()
        st.dataframe(pd.DataFrame([{"Name": e.name, "Algorithm": e.algorithm, "Fitness": e.avg_fitness, "GDP ($)": e.gdp} for e in exps]), use_container_width=True, hide_index=True)
finally:
    db.close()
