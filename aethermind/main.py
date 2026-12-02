import csv
import io
import math
import numpy as np
from fastapi.responses import StreamingResponse
from nicegui import ui, app
from sqlalchemy import text

from aethermind.core.config import settings
from aethermind.core.database import Base, engine, SessionLocal
from aethermind.core.redis_client import redis_client
from aethermind.models.entities import (
    Building, Citizen, CitizenRelationship, CityInstance, CityState, CrimeIncident,
    EnvironmentState, ExperimentRun, GovernorPolicy, PoliticalState, StockAsset, Transaction, WorldEvent
)
from aethermind.simulation.engine import seed_city_if_empty, step_simulation
from aethermind.simulation.events import trigger_world_event
from aethermind.ci.benchmarks import ALGORITHMS, run_algorithm_benchmark
from aethermind.simulation.pathfinding import ROAD_ROWS, ROAD_COLS, TRAFFIC_SIGNALS, get_signal_state


app.add_static_files("/static", "aethermind/static")

@app.on_startup
def startup() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_city_if_empty(db)
    finally:
        db.close()
    redis_client.connect()


@app.get("/api/health")
def health():
    db = SessionLocal()
    try:
        db.execute(text("SELECT 1"))
        return {"status": "healthy", "service": settings.PROJECT_NAME}
    finally:
        db.close()


@app.get("/api/buildings")
def list_buildings():
    db = SessionLocal()
    try:
        return [
            {
                "uuid": b.uuid, "name": b.name, "type": b.building_type,
                "x": b.x, "y": b.y, "capacity": b.capacity, "occupancy": b.occupancy,
                "status": b.status, "maintenance_level": b.maintenance_level,
                "operating_hours": b.operating_hours,
            }
            for b in db.query(Building).all()
        ]
    finally:
        db.close()


@app.get("/api/city/map")
def city_map_data():
    db = SessionLocal()
    try:
        city = db.query(CityState).first()
        tick = city.tick if city else 0
        return {
            "roads": {"rows": list(ROAD_ROWS), "cols": list(ROAD_COLS)},
            "signals": [{"x": c, "y": r, "state": get_signal_state(tick, c, r)} for r, c in TRAFFIC_SIGNALS],
            "buildings": [
                {"name": b.name, "type": b.building_type, "x": b.x, "y": b.y, "occupancy": b.occupancy, "capacity": b.capacity}
                for b in db.query(Building).all()
            ],
            "citizens": [
                {"name": c.name, "x": c.current_x, "y": c.current_y, "state": c.current_state}
                for c in db.query(Citizen).all()
            ],
        }
    finally:
        db.close()


@app.get("/api/export/citizens.csv")
def export_citizens_csv():
    db = SessionLocal()
    try:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["uuid", "name", "age", "occupation", "education", "energy", "health", "happiness", "money", "fitness_score", "state"])
        for c in db.query(Citizen).all():
            writer.writerow([c.uuid, c.name, c.age, c.occupation, c.education, c.energy, c.health, c.happiness, c.money, c.fitness_score, c.current_state])
        output.seek(0)
        return StreamingResponse(iter([output.getvalue()]), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=aethermind_citizens.csv"})
    finally:
        db.close()


@app.get("/api/export/citizens.json")
def export_citizens_json():
    db = SessionLocal()
    try:
        return [
            {
                "uuid": c.uuid, "name": c.name, "age": c.age, "occupation": c.occupation,
                "energy": c.energy, "health": c.health, "happiness": c.happiness,
                "money": c.money, "fitness_score": c.fitness_score, "state": c.current_state,
            }
            for c in db.query(Citizen).all()
        ]
    finally:
        db.close()


def control_sim(action: str, speed: float | None = None) -> None:
    db = SessionLocal()
    try:
        city = db.query(CityState).first()
        if not city:
            return
        if action == "pause":
            city.is_running = False
        elif action == "resume":
            city.is_running = True
        elif action == "speed" and speed is not None:
            city.speed = speed
        elif action == "reset":
            db.query(Transaction).delete()
            db.query(Citizen).delete()
            db.query(Building).delete()
            db.query(CityState).delete()
            db.commit()
            seed_city_if_empty(db)
        db.commit()
    finally:
        db.close()


@ui.page("/")
def mumbai_3d_home():
    ui.query("body").classes("m-0 p-0 overflow-hidden bg-slate-950")
    ui.html('<iframe src="/static/mumbai3d.html" style="position:fixed;inset:0;width:100vw;height:100vh;border:none;"></iframe>')


@ui.page("/classic")
def index_page():
    ui.dark_mode().enable()
    ui.add_head_html("""
        <style>
            body, body.body--dark, .q-layout, .q-page-container, .q-page {
                background: radial-gradient(circle at top left, #1e1b4b 0%, #0f172a 45%, #090d16 100%) !important;
                background-attachment: fixed !important;
            }
        </style>
    """)
    ui.query("body").classes("text-slate-100 min-h-screen")

    with ui.header().classes("bg-slate-900/75 backdrop-blur-2xl border-b border-cyan-400/20 px-4 sm:px-8 py-3.5 flex flex-wrap items-center justify-between gap-4 shadow-lg shadow-indigo-950/30"):
        with ui.row().classes("items-center gap-3.5"):
            ui.image("/static/logo.jpg").classes("w-10 h-10 rounded-xl shadow-lg shadow-cyan-500/30 ring-1 ring-cyan-400/30")
            with ui.column().classes("gap-0"):
                ui.label("AetherMind City").classes("text-lg sm:text-xl font-bold text-white tracking-wide")
                time_label = ui.label("Day 1 • 07:00 • Tick #0").classes("text-[11px] text-cyan-300 font-mono")

        with ui.row().classes("items-center flex-wrap gap-2"):
            ui.button("Pause", on_click=lambda: control_sim("pause")).props("rounded flat color=amber").classes("px-3 text-xs font-semibold")
            ui.button("Resume", on_click=lambda: control_sim("resume")).props("rounded flat color=emerald").classes("px-3 text-xs font-semibold")
            ui.button("1x", on_click=lambda: control_sim("speed", 1.0)).props("rounded outline color=cyan").classes("px-3 text-xs font-semibold")
            ui.button("2x", on_click=lambda: control_sim("speed", 2.0)).props("rounded outline color=cyan").classes("px-3 text-xs font-semibold")
            ui.button("5x", on_click=lambda: control_sim("speed", 5.0)).props("rounded outline color=purple").classes("px-3 text-xs font-semibold")
            ui.button("Reset", on_click=lambda: control_sim("reset")).props("rounded flat color=rose").classes("px-3 text-xs font-semibold")

    with ui.column().classes("w-full max-w-7xl mx-auto px-4 sm:px-8 py-6 gap-6"):
        with ui.element("div").classes("grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 w-full"):
            def kpi_card(title: str):
                with ui.card().classes("bg-slate-800/45 backdrop-blur-xl border border-cyan-400/20 hover:border-cyan-400/45 transition-all duration-300 p-5 rounded-2xl shadow-xl shadow-indigo-950/30 w-full"):
                    ui.label(title).classes("text-[11px] text-cyan-300/90 uppercase tracking-wider font-semibold")
                    val = ui.label("--").classes("text-2xl sm:text-3xl font-bold text-white mt-1.5")
                return val

            pop_val = kpi_card("Population")
            happy_val = kpi_card("Avg Happiness")
            wealth_val = kpi_card("Avg Wealth")
            gdp_val = kpi_card("City GDP")

        with ui.tabs().props("scrollable").classes("w-full text-cyan-400 bg-slate-900/40 rounded-xl border border-cyan-500/15") as tabs:
            tab_map = ui.tab("Interactive City Map")
            tab_citizens = ui.tab("AI Citizens (100)")
            tab_economy = ui.tab("Economy & Infrastructure")
            tab_social = ui.tab("Social Network")
            tab_ci = ui.tab("CI Lab & Convergence")
            tab_gov = ui.tab("AI Governor")
            tab_events = ui.tab("World Events & Resilience")
            tab_crime = ui.tab("Crime & Law")
            tab_env = ui.tab("Environment & Housing")
            tab_market = ui.tab("Politics & Market")
            tab_analytics = ui.tab("Data Analytics")
            tab_research = ui.tab("Research Lab")
            tab_multi = ui.tab("Multiplayer Cities")

        with ui.tab_panels(tabs, value=tab_map).classes("w-full bg-transparent"):
            with ui.tab_panel(tab_map).classes("p-0"):
                with ui.element("div").classes("grid grid-cols-1 lg:grid-cols-3 gap-5 w-full"):
                    map_svg = ui.html("").classes("lg:col-span-2 w-full flex justify-center bg-slate-800/45 backdrop-blur-xl border border-cyan-400/20 rounded-2xl p-4 shadow-xl shadow-indigo-950/30")
                    with ui.card().classes("lg:col-span-1 bg-slate-800/45 backdrop-blur-xl border border-purple-400/25 rounded-2xl p-5 shadow-xl shadow-indigo-950/30 space-y-3"):
                        ui.label("Live Citizen AI Inspector").classes("text-xs font-bold uppercase tracking-wider text-purple-300")
                        side_name = ui.label("Select any citizen...").classes("text-lg font-bold text-white")
                        side_stats = ui.label("Click a citizen in the AI Citizens tab to inspect").classes("text-xs text-cyan-300")
                        side_reason = ui.label("").classes("text-xs text-slate-200 bg-indigo-950/60 border border-cyan-400/20 p-3 rounded-xl leading-relaxed")
                        side_meta = ui.label("").classes("text-[11px] text-slate-300")

            with ui.tab_panel(tab_citizens).classes("p-0"):
                citizen_table = ui.table(
                    columns=[
                        {"name": "name", "label": "Name", "field": "name", "align": "left"},
                        {"name": "occupation", "label": "Occupation", "field": "occupation", "align": "left"},
                        {"name": "current_state", "label": "State", "field": "current_state"},
                        {"name": "energy", "label": "Energy", "field": "energy"},
                        {"name": "happiness", "label": "Happiness", "field": "happiness"},
                        {"name": "money", "label": "Wealth ($)", "field": "money"},
                        {"name": "decision_reasoning", "label": "Fuzzy AI Reasoning", "field": "decision_reasoning", "align": "left"},
                    ],
                    rows=[],
                    row_key="id",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_multi).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center gap-3"):
                    new_city_name = ui.input("New City Name", placeholder="Neo-Aether").classes("w-64")
                    def create_city_instance():
                        if not new_city_name.value:
                            return
                        db = SessionLocal()
                        try:
                            if not db.query(CityInstance).filter(CityInstance.name == new_city_name.value).first():
                                db.add(CityInstance(
                                    name=new_city_name.value,
                                    population=100,
                                    gdp=round(110000.0 + len(new_city_name.value) * 3500.0, 2),
                                    happiness=78.5,
                                    resilience_score=84.0,
                                    safety_index=88.0,
                                    overall_score=83.5,
                                ))
                                db.commit()
                                new_city_name.value = ""
                        finally:
                            db.close()
                    ui.button("Create & Compete", on_click=create_city_instance).props("color=blue")

                multi_table = ui.table(
                    columns=[
                        {"name": "rank", "label": "Rank", "field": "rank"},
                        {"name": "name", "label": "City", "field": "name", "align": "left"},
                        {"name": "population", "label": "Population", "field": "population"},
                        {"name": "gdp", "label": "GDP ($)", "field": "gdp"},
                        {"name": "happiness", "label": "Happiness", "field": "happiness"},
                        {"name": "overall_score", "label": "Score", "field": "overall_score"},
                    ],
                    rows=[],
                    row_key="name",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_crime).classes("p-0 space-y-4"):
                with ui.grid(columns=3).classes("w-full gap-4"):
                    safety_val = kpi_card("Safety Index")
                    prison_val = kpi_card("Citizens in Prison")
                    cases_val = kpi_card("Open Investigations")
                crime_table = ui.table(
                    columns=[
                        {"name": "tick", "label": "Tick", "field": "tick"},
                        {"name": "crime_type", "label": "Crime", "field": "crime_type", "align": "left"},
                        {"name": "status", "label": "Workflow Status", "field": "status"},
                        {"name": "sentence_ticks", "label": "Sentence", "field": "sentence_ticks"},
                        {"name": "predicted_risk", "label": "Predicted Risk", "field": "predicted_risk"},
                    ],
                    rows=[],
                    row_key="id",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_multi).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center gap-3"):
                    new_city_name = ui.input("New City Name", placeholder="Neo-Aether").classes("w-64")
                    def create_city_instance():
                        if not new_city_name.value:
                            return
                        db = SessionLocal()
                        try:
                            if not db.query(CityInstance).filter(CityInstance.name == new_city_name.value).first():
                                db.add(CityInstance(
                                    name=new_city_name.value,
                                    population=100,
                                    gdp=round(110000.0 + len(new_city_name.value) * 3500.0, 2),
                                    happiness=78.5,
                                    resilience_score=84.0,
                                    safety_index=88.0,
                                    overall_score=83.5,
                                ))
                                db.commit()
                                new_city_name.value = ""
                        finally:
                            db.close()
                    ui.button("Create & Compete", on_click=create_city_instance).props("color=blue")

                multi_table = ui.table(
                    columns=[
                        {"name": "rank", "label": "Rank", "field": "rank"},
                        {"name": "name", "label": "City", "field": "name", "align": "left"},
                        {"name": "population", "label": "Population", "field": "population"},
                        {"name": "gdp", "label": "GDP ($)", "field": "gdp"},
                        {"name": "happiness", "label": "Happiness", "field": "happiness"},
                        {"name": "overall_score", "label": "Score", "field": "overall_score"},
                    ],
                    rows=[],
                    row_key="name",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_env).classes("p-0 space-y-4"):
                with ui.grid(columns=4).classes("w-full gap-4"):
                    env_weather_val = kpi_card("Season & Weather")
                    env_poll_val = kpi_card("Air Pollution / Water")
                    env_power_val = kpi_card("Power / Renewable")
                    housing_own_val = kpi_card("Home Ownership")

            with ui.tab_panel(tab_market).classes("p-0 space-y-4"):
                with ui.grid(columns=3).classes("w-full gap-4"):
                    pol_party_val = kpi_card("Ruling Party & Mayor")
                    pol_app_val = kpi_card("Public Approval")
                    pol_debate_val = kpi_card("Active Policy Debate")
                stock_table = ui.table(
                    columns=[
                        {"name": "symbol", "label": "Symbol", "field": "symbol", "align": "left"},
                        {"name": "company_name", "label": "Company", "field": "company_name", "align": "left"},
                        {"name": "price", "label": "Price ($)", "field": "price"},
                        {"name": "change_pct", "label": "Change", "field": "change_pct"},
                        {"name": "market_regime", "label": "Regime", "field": "market_regime"},
                    ],
                    rows=[],
                    row_key="symbol",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_analytics).classes("p-0 space-y-4"):
                with ui.grid(columns=3).classes("w-full gap-4"):
                    da_pop = kpi_card("Population & Health")
                    da_econ = kpi_card("Economy & GDP")
                    da_crime = kpi_card("Safety & Crime")
                    da_trans = kpi_card("Transportation & Grid")
                    da_energy = kpi_card("Energy & Environment")
                    da_gov = kpi_card("Housing & Governance")

            with ui.tab_panel(tab_research).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center justify-between flex-wrap gap-3"):
                    preset_sel = ui.select(["Balanced", "High Growth", "Crisis Stress Test", "Swarm Focus"], value="Balanced", label="Simulation Preset").classes("w-44")
                    algo_sel = ui.select(ALGORITHMS, value=ALGORITHMS[0], label="Algorithm").classes("w-56")
                    pop_param = ui.number("Pop Size", value=25, min=5, max=200).classes("w-24")
                    iter_param = ui.number("Iters", value=15, min=5, max=100).classes("w-24")
                    def run_benchmark():
                        db = SessionLocal()
                        try:
                            c_state = db.query(CityState).first()
                            cits = db.query(Citizen).all()
                            pop = len(cits) or 1
                            avg_h = round(sum(c.happiness for c in cits) / pop, 2)
                            res = run_algorithm_benchmark(algo_sel.value, int(pop_param.value or 25), int(iter_param.value or 15))
                            db.add(ExperimentRun(
                                name=f"Exp-{preset_sel.value[:3].upper()}-T{c_state.tick if c_state else 0}",
                                preset=preset_sel.value,
                                algorithm=f"{algo_sel.value} ({res['convergence_ms']}ms)",
                                ticks_run=c_state.tick if c_state else 0,
                                avg_happiness=avg_h,
                                avg_fitness=res["fitness"],
                                gdp=c_state.gdp if c_state else 0.0,
                                resilience_score=round(avg_h * 0.9, 1),
                            ))
                            db.commit()
                        finally:
                            db.close()
                    ui.button("Record Benchmark", on_click=run_benchmark).props("color=blue")
                    ui.button("Export CSV", on_click=lambda: ui.navigate.to("/api/export/citizens.csv", new_tab=True)).props("outline color=cyan")
                    ui.button("Export JSON", on_click=lambda: ui.navigate.to("/api/export/citizens.json", new_tab=True)).props("outline color=cyan")

                stat_label = ui.label("Statistical Analysis: Calculating...").classes("text-xs text-blue-300 font-mono bg-slate-900/60 p-3 rounded-xl border border-blue-500/20 w-full")
                exp_table = ui.table(
                    columns=[
                        {"name": "name", "label": "Experiment", "field": "name", "align": "left"},
                        {"name": "preset", "label": "Preset", "field": "preset"},
                        {"name": "algorithm", "label": "Algorithm", "field": "algorithm", "align": "left"},
                        {"name": "ticks_run", "label": "Ticks", "field": "ticks_run"},
                        {"name": "avg_fitness", "label": "Avg Fitness", "field": "avg_fitness"},
                        {"name": "avg_happiness", "label": "Avg Happy", "field": "avg_happiness"},
                        {"name": "gdp", "label": "GDP ($)", "field": "gdp"},
                    ],
                    rows=[],
                    row_key="id",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_multi).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center gap-3"):
                    new_city_name = ui.input("New City Name", placeholder="Neo-Aether").classes("w-64")
                    def create_city_instance():
                        if not new_city_name.value:
                            return
                        db = SessionLocal()
                        try:
                            if not db.query(CityInstance).filter(CityInstance.name == new_city_name.value).first():
                                db.add(CityInstance(
                                    name=new_city_name.value,
                                    population=100,
                                    gdp=round(110000.0 + len(new_city_name.value) * 3500.0, 2),
                                    happiness=78.5,
                                    resilience_score=84.0,
                                    safety_index=88.0,
                                    overall_score=83.5,
                                ))
                                db.commit()
                                new_city_name.value = ""
                        finally:
                            db.close()
                    ui.button("Create & Compete", on_click=create_city_instance).props("color=blue")

                multi_table = ui.table(
                    columns=[
                        {"name": "rank", "label": "Rank", "field": "rank"},
                        {"name": "name", "label": "City", "field": "name", "align": "left"},
                        {"name": "population", "label": "Population", "field": "population"},
                        {"name": "gdp", "label": "GDP ($)", "field": "gdp"},
                        {"name": "happiness", "label": "Happiness", "field": "happiness"},
                        {"name": "overall_score", "label": "Score", "field": "overall_score"},
                    ],
                    rows=[],
                    row_key="name",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_events).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center justify-between"):
                    res_score_val = kpi_card("City Resilience Score")
                    def manual_event():
                        db = SessionLocal()
                        try:
                            c_state = db.query(CityState).first()
                            if c_state:
                                trigger_world_event(db, c_state.tick)
                                db.commit()
                        finally:
                            db.close()
                    ui.button("Trigger Random World Event", on_click=manual_event).props("outline color=red")

                events_table = ui.table(
                    columns=[
                        {"name": "tick", "label": "Tick", "field": "tick"},
                        {"name": "event_type", "label": "Event", "field": "event_type", "align": "left"},
                        {"name": "severity", "label": "Severity", "field": "severity"},
                        {"name": "status", "label": "Status", "field": "status"},
                        {"name": "recovery_progress", "label": "Recovery", "field": "recovery_progress"},
                        {"name": "damage_cost", "label": "Damage ($)", "field": "damage_cost"},
                        {"name": "government_response", "label": "Gov Response", "field": "government_response", "align": "left"},
                    ],
                    rows=[],
                    row_key="id",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_multi).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center gap-3"):
                    new_city_name = ui.input("New City Name", placeholder="Neo-Aether").classes("w-64")
                    def create_city_instance():
                        if not new_city_name.value:
                            return
                        db = SessionLocal()
                        try:
                            if not db.query(CityInstance).filter(CityInstance.name == new_city_name.value).first():
                                db.add(CityInstance(
                                    name=new_city_name.value,
                                    population=100,
                                    gdp=round(110000.0 + len(new_city_name.value) * 3500.0, 2),
                                    happiness=78.5,
                                    resilience_score=84.0,
                                    safety_index=88.0,
                                    overall_score=83.5,
                                ))
                                db.commit()
                                new_city_name.value = ""
                        finally:
                            db.close()
                    ui.button("Create & Compete", on_click=create_city_instance).props("color=blue")

                multi_table = ui.table(
                    columns=[
                        {"name": "rank", "label": "Rank", "field": "rank"},
                        {"name": "name", "label": "City", "field": "name", "align": "left"},
                        {"name": "population", "label": "Population", "field": "population"},
                        {"name": "gdp", "label": "GDP ($)", "field": "gdp"},
                        {"name": "happiness", "label": "Happiness", "field": "happiness"},
                        {"name": "overall_score", "label": "Score", "field": "overall_score"},
                    ],
                    rows=[],
                    row_key="name",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_crime).classes("p-0 space-y-4"):
                with ui.grid(columns=3).classes("w-full gap-4"):
                    safety_val = kpi_card("Safety Index")
                    prison_val = kpi_card("Citizens in Prison")
                    cases_val = kpi_card("Open Investigations")
                crime_table = ui.table(
                    columns=[
                        {"name": "tick", "label": "Tick", "field": "tick"},
                        {"name": "crime_type", "label": "Crime", "field": "crime_type", "align": "left"},
                        {"name": "status", "label": "Workflow Status", "field": "status"},
                        {"name": "sentence_ticks", "label": "Sentence", "field": "sentence_ticks"},
                        {"name": "predicted_risk", "label": "Predicted Risk", "field": "predicted_risk"},
                    ],
                    rows=[],
                    row_key="id",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_multi).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center gap-3"):
                    new_city_name = ui.input("New City Name", placeholder="Neo-Aether").classes("w-64")
                    def create_city_instance():
                        if not new_city_name.value:
                            return
                        db = SessionLocal()
                        try:
                            if not db.query(CityInstance).filter(CityInstance.name == new_city_name.value).first():
                                db.add(CityInstance(
                                    name=new_city_name.value,
                                    population=100,
                                    gdp=round(110000.0 + len(new_city_name.value) * 3500.0, 2),
                                    happiness=78.5,
                                    resilience_score=84.0,
                                    safety_index=88.0,
                                    overall_score=83.5,
                                ))
                                db.commit()
                                new_city_name.value = ""
                        finally:
                            db.close()
                    ui.button("Create & Compete", on_click=create_city_instance).props("color=blue")

                multi_table = ui.table(
                    columns=[
                        {"name": "rank", "label": "Rank", "field": "rank"},
                        {"name": "name", "label": "City", "field": "name", "align": "left"},
                        {"name": "population", "label": "Population", "field": "population"},
                        {"name": "gdp", "label": "GDP ($)", "field": "gdp"},
                        {"name": "happiness", "label": "Happiness", "field": "happiness"},
                        {"name": "overall_score", "label": "Score", "field": "overall_score"},
                    ],
                    rows=[],
                    row_key="name",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_env).classes("p-0 space-y-4"):
                with ui.grid(columns=4).classes("w-full gap-4"):
                    env_weather_val = kpi_card("Season & Weather")
                    env_poll_val = kpi_card("Air Pollution / Water")
                    env_power_val = kpi_card("Power / Renewable")
                    housing_own_val = kpi_card("Home Ownership")

            with ui.tab_panel(tab_market).classes("p-0 space-y-4"):
                with ui.grid(columns=3).classes("w-full gap-4"):
                    pol_party_val = kpi_card("Ruling Party & Mayor")
                    pol_app_val = kpi_card("Public Approval")
                    pol_debate_val = kpi_card("Active Policy Debate")
                stock_table = ui.table(
                    columns=[
                        {"name": "symbol", "label": "Symbol", "field": "symbol", "align": "left"},
                        {"name": "company_name", "label": "Company", "field": "company_name", "align": "left"},
                        {"name": "price", "label": "Price ($)", "field": "price"},
                        {"name": "change_pct", "label": "Change", "field": "change_pct"},
                        {"name": "market_regime", "label": "Regime", "field": "market_regime"},
                    ],
                    rows=[],
                    row_key="symbol",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_analytics).classes("p-0 space-y-4"):
                with ui.grid(columns=3).classes("w-full gap-4"):
                    da_pop = kpi_card("Population & Health")
                    da_econ = kpi_card("Economy & GDP")
                    da_crime = kpi_card("Safety & Crime")
                    da_trans = kpi_card("Transportation & Grid")
                    da_energy = kpi_card("Energy & Environment")
                    da_gov = kpi_card("Housing & Governance")

            with ui.tab_panel(tab_research).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center justify-between flex-wrap gap-3"):
                    preset_sel = ui.select(["Balanced", "High Growth", "Crisis Stress Test", "Swarm Focus"], value="Balanced", label="Simulation Preset").classes("w-44")
                    algo_sel = ui.select(ALGORITHMS, value=ALGORITHMS[0], label="Algorithm").classes("w-56")
                    pop_param = ui.number("Pop Size", value=25, min=5, max=200).classes("w-24")
                    iter_param = ui.number("Iters", value=15, min=5, max=100).classes("w-24")
                    def run_benchmark():
                        db = SessionLocal()
                        try:
                            c_state = db.query(CityState).first()
                            cits = db.query(Citizen).all()
                            pop = len(cits) or 1
                            avg_h = round(sum(c.happiness for c in cits) / pop, 2)
                            res = run_algorithm_benchmark(algo_sel.value, int(pop_param.value or 25), int(iter_param.value or 15))
                            db.add(ExperimentRun(
                                name=f"Exp-{preset_sel.value[:3].upper()}-T{c_state.tick if c_state else 0}",
                                preset=preset_sel.value,
                                algorithm=f"{algo_sel.value} ({res['convergence_ms']}ms)",
                                ticks_run=c_state.tick if c_state else 0,
                                avg_happiness=avg_h,
                                avg_fitness=res["fitness"],
                                gdp=c_state.gdp if c_state else 0.0,
                                resilience_score=round(avg_h * 0.9, 1),
                            ))
                            db.commit()
                        finally:
                            db.close()
                    ui.button("Record Benchmark", on_click=run_benchmark).props("color=blue")
                    ui.button("Export CSV", on_click=lambda: ui.navigate.to("/api/export/citizens.csv", new_tab=True)).props("outline color=cyan")
                    ui.button("Export JSON", on_click=lambda: ui.navigate.to("/api/export/citizens.json", new_tab=True)).props("outline color=cyan")

                stat_label = ui.label("Statistical Analysis: Calculating...").classes("text-xs text-blue-300 font-mono bg-slate-900/60 p-3 rounded-xl border border-blue-500/20 w-full")
                exp_table = ui.table(
                    columns=[
                        {"name": "name", "label": "Experiment", "field": "name", "align": "left"},
                        {"name": "preset", "label": "Preset", "field": "preset"},
                        {"name": "algorithm", "label": "Algorithm", "field": "algorithm", "align": "left"},
                        {"name": "ticks_run", "label": "Ticks", "field": "ticks_run"},
                        {"name": "avg_fitness", "label": "Avg Fitness", "field": "avg_fitness"},
                        {"name": "avg_happiness", "label": "Avg Happy", "field": "avg_happiness"},
                        {"name": "gdp", "label": "GDP ($)", "field": "gdp"},
                    ],
                    rows=[],
                    row_key="id",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_multi).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center gap-3"):
                    new_city_name = ui.input("New City Name", placeholder="Neo-Aether").classes("w-64")
                    def create_city_instance():
                        if not new_city_name.value:
                            return
                        db = SessionLocal()
                        try:
                            if not db.query(CityInstance).filter(CityInstance.name == new_city_name.value).first():
                                db.add(CityInstance(
                                    name=new_city_name.value,
                                    population=100,
                                    gdp=round(110000.0 + len(new_city_name.value) * 3500.0, 2),
                                    happiness=78.5,
                                    resilience_score=84.0,
                                    safety_index=88.0,
                                    overall_score=83.5,
                                ))
                                db.commit()
                                new_city_name.value = ""
                        finally:
                            db.close()
                    ui.button("Create & Compete", on_click=create_city_instance).props("color=blue")

                multi_table = ui.table(
                    columns=[
                        {"name": "rank", "label": "Rank", "field": "rank"},
                        {"name": "name", "label": "City", "field": "name", "align": "left"},
                        {"name": "population", "label": "Population", "field": "population"},
                        {"name": "gdp", "label": "GDP ($)", "field": "gdp"},
                        {"name": "happiness", "label": "Happiness", "field": "happiness"},
                        {"name": "overall_score", "label": "Score", "field": "overall_score"},
                    ],
                    rows=[],
                    row_key="name",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_social).classes("p-0 space-y-4"):
                with ui.grid(columns=4).classes("w-full gap-4"):
                    rel_total_val = kpi_card("Total Connections")
                    rel_trust_val = kpi_card("Avg Trust")
                    rel_family_val = kpi_card("Families")
                    rel_rival_val = kpi_card("Conflicts / Rivals")
                social_svg = ui.html("").classes("w-full flex justify-center bg-slate-900/60 border border-blue-500/20 rounded-xl p-4")

            with ui.tab_panel(tab_ci).classes("p-0 space-y-4"):
                with ui.grid(columns=4).classes("w-full gap-4"):
                    ci_gen_val = kpi_card("GA Generation")
                    ci_avg_fit_val = kpi_card("Avg Fitness Score")
                    ci_best_fit_val = kpi_card("Best Fitness")
                    ci_pso_val = kpi_card("PSO Convergence Cost")
                ci_svg = ui.html("").classes("w-full flex justify-center bg-slate-900/60 border border-blue-500/20 rounded-xl p-4")

            with ui.tab_panel(tab_gov).classes("p-0 space-y-4"):
                gov_table = ui.table(
                    columns=[
                        {"name": "tick", "label": "Tick", "field": "tick"},
                        {"name": "domain", "label": "Domain", "field": "domain", "align": "left"},
                        {"name": "prediction", "label": "Predicted Issue", "field": "prediction", "align": "left"},
                        {"name": "policy_action", "label": "Policy Enacted", "field": "policy_action", "align": "left"},
                        {"name": "confidence", "label": "Confidence", "field": "confidence"},
                        {"name": "success_score", "label": "Success", "field": "success_score"},
                        {"name": "impact_delta", "label": "Impact", "field": "impact_delta"},
                        {"name": "status", "label": "Status", "field": "status"},
                        {"name": "reasoning", "label": "AI Reasoning", "field": "reasoning", "align": "left"},
                    ],
                    rows=[],
                    row_key="id",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_multi).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center gap-3"):
                    new_city_name = ui.input("New City Name", placeholder="Neo-Aether").classes("w-64")
                    def create_city_instance():
                        if not new_city_name.value:
                            return
                        db = SessionLocal()
                        try:
                            if not db.query(CityInstance).filter(CityInstance.name == new_city_name.value).first():
                                db.add(CityInstance(
                                    name=new_city_name.value,
                                    population=100,
                                    gdp=round(110000.0 + len(new_city_name.value) * 3500.0, 2),
                                    happiness=78.5,
                                    resilience_score=84.0,
                                    safety_index=88.0,
                                    overall_score=83.5,
                                ))
                                db.commit()
                                new_city_name.value = ""
                        finally:
                            db.close()
                    ui.button("Create & Compete", on_click=create_city_instance).props("color=blue")

                multi_table = ui.table(
                    columns=[
                        {"name": "rank", "label": "Rank", "field": "rank"},
                        {"name": "name", "label": "City", "field": "name", "align": "left"},
                        {"name": "population", "label": "Population", "field": "population"},
                        {"name": "gdp", "label": "GDP ($)", "field": "gdp"},
                        {"name": "happiness", "label": "Happiness", "field": "happiness"},
                        {"name": "overall_score", "label": "Score", "field": "overall_score"},
                    ],
                    rows=[],
                    row_key="name",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_crime).classes("p-0 space-y-4"):
                with ui.grid(columns=3).classes("w-full gap-4"):
                    safety_val = kpi_card("Safety Index")
                    prison_val = kpi_card("Citizens in Prison")
                    cases_val = kpi_card("Open Investigations")
                crime_table = ui.table(
                    columns=[
                        {"name": "tick", "label": "Tick", "field": "tick"},
                        {"name": "crime_type", "label": "Crime", "field": "crime_type", "align": "left"},
                        {"name": "status", "label": "Workflow Status", "field": "status"},
                        {"name": "sentence_ticks", "label": "Sentence", "field": "sentence_ticks"},
                        {"name": "predicted_risk", "label": "Predicted Risk", "field": "predicted_risk"},
                    ],
                    rows=[],
                    row_key="id",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_multi).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center gap-3"):
                    new_city_name = ui.input("New City Name", placeholder="Neo-Aether").classes("w-64")
                    def create_city_instance():
                        if not new_city_name.value:
                            return
                        db = SessionLocal()
                        try:
                            if not db.query(CityInstance).filter(CityInstance.name == new_city_name.value).first():
                                db.add(CityInstance(
                                    name=new_city_name.value,
                                    population=100,
                                    gdp=round(110000.0 + len(new_city_name.value) * 3500.0, 2),
                                    happiness=78.5,
                                    resilience_score=84.0,
                                    safety_index=88.0,
                                    overall_score=83.5,
                                ))
                                db.commit()
                                new_city_name.value = ""
                        finally:
                            db.close()
                    ui.button("Create & Compete", on_click=create_city_instance).props("color=blue")

                multi_table = ui.table(
                    columns=[
                        {"name": "rank", "label": "Rank", "field": "rank"},
                        {"name": "name", "label": "City", "field": "name", "align": "left"},
                        {"name": "population", "label": "Population", "field": "population"},
                        {"name": "gdp", "label": "GDP ($)", "field": "gdp"},
                        {"name": "happiness", "label": "Happiness", "field": "happiness"},
                        {"name": "overall_score", "label": "Score", "field": "overall_score"},
                    ],
                    rows=[],
                    row_key="name",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_env).classes("p-0 space-y-4"):
                with ui.grid(columns=4).classes("w-full gap-4"):
                    env_weather_val = kpi_card("Season & Weather")
                    env_poll_val = kpi_card("Air Pollution / Water")
                    env_power_val = kpi_card("Power / Renewable")
                    housing_own_val = kpi_card("Home Ownership")

            with ui.tab_panel(tab_market).classes("p-0 space-y-4"):
                with ui.grid(columns=3).classes("w-full gap-4"):
                    pol_party_val = kpi_card("Ruling Party & Mayor")
                    pol_app_val = kpi_card("Public Approval")
                    pol_debate_val = kpi_card("Active Policy Debate")
                stock_table = ui.table(
                    columns=[
                        {"name": "symbol", "label": "Symbol", "field": "symbol", "align": "left"},
                        {"name": "company_name", "label": "Company", "field": "company_name", "align": "left"},
                        {"name": "price", "label": "Price ($)", "field": "price"},
                        {"name": "change_pct", "label": "Change", "field": "change_pct"},
                        {"name": "market_regime", "label": "Regime", "field": "market_regime"},
                    ],
                    rows=[],
                    row_key="symbol",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_analytics).classes("p-0 space-y-4"):
                with ui.grid(columns=3).classes("w-full gap-4"):
                    da_pop = kpi_card("Population & Health")
                    da_econ = kpi_card("Economy & GDP")
                    da_crime = kpi_card("Safety & Crime")
                    da_trans = kpi_card("Transportation & Grid")
                    da_energy = kpi_card("Energy & Environment")
                    da_gov = kpi_card("Housing & Governance")

            with ui.tab_panel(tab_research).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center justify-between flex-wrap gap-3"):
                    preset_sel = ui.select(["Balanced", "High Growth", "Crisis Stress Test", "Swarm Focus"], value="Balanced", label="Simulation Preset").classes("w-44")
                    algo_sel = ui.select(ALGORITHMS, value=ALGORITHMS[0], label="Algorithm").classes("w-56")
                    pop_param = ui.number("Pop Size", value=25, min=5, max=200).classes("w-24")
                    iter_param = ui.number("Iters", value=15, min=5, max=100).classes("w-24")
                    def run_benchmark():
                        db = SessionLocal()
                        try:
                            c_state = db.query(CityState).first()
                            cits = db.query(Citizen).all()
                            pop = len(cits) or 1
                            avg_h = round(sum(c.happiness for c in cits) / pop, 2)
                            res = run_algorithm_benchmark(algo_sel.value, int(pop_param.value or 25), int(iter_param.value or 15))
                            db.add(ExperimentRun(
                                name=f"Exp-{preset_sel.value[:3].upper()}-T{c_state.tick if c_state else 0}",
                                preset=preset_sel.value,
                                algorithm=f"{algo_sel.value} ({res['convergence_ms']}ms)",
                                ticks_run=c_state.tick if c_state else 0,
                                avg_happiness=avg_h,
                                avg_fitness=res["fitness"],
                                gdp=c_state.gdp if c_state else 0.0,
                                resilience_score=round(avg_h * 0.9, 1),
                            ))
                            db.commit()
                        finally:
                            db.close()
                    ui.button("Record Benchmark", on_click=run_benchmark).props("color=blue")
                    ui.button("Export CSV", on_click=lambda: ui.navigate.to("/api/export/citizens.csv", new_tab=True)).props("outline color=cyan")
                    ui.button("Export JSON", on_click=lambda: ui.navigate.to("/api/export/citizens.json", new_tab=True)).props("outline color=cyan")

                stat_label = ui.label("Statistical Analysis: Calculating...").classes("text-xs text-blue-300 font-mono bg-slate-900/60 p-3 rounded-xl border border-blue-500/20 w-full")
                exp_table = ui.table(
                    columns=[
                        {"name": "name", "label": "Experiment", "field": "name", "align": "left"},
                        {"name": "preset", "label": "Preset", "field": "preset"},
                        {"name": "algorithm", "label": "Algorithm", "field": "algorithm", "align": "left"},
                        {"name": "ticks_run", "label": "Ticks", "field": "ticks_run"},
                        {"name": "avg_fitness", "label": "Avg Fitness", "field": "avg_fitness"},
                        {"name": "avg_happiness", "label": "Avg Happy", "field": "avg_happiness"},
                        {"name": "gdp", "label": "GDP ($)", "field": "gdp"},
                    ],
                    rows=[],
                    row_key="id",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_multi).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center gap-3"):
                    new_city_name = ui.input("New City Name", placeholder="Neo-Aether").classes("w-64")
                    def create_city_instance():
                        if not new_city_name.value:
                            return
                        db = SessionLocal()
                        try:
                            if not db.query(CityInstance).filter(CityInstance.name == new_city_name.value).first():
                                db.add(CityInstance(
                                    name=new_city_name.value,
                                    population=100,
                                    gdp=round(110000.0 + len(new_city_name.value) * 3500.0, 2),
                                    happiness=78.5,
                                    resilience_score=84.0,
                                    safety_index=88.0,
                                    overall_score=83.5,
                                ))
                                db.commit()
                                new_city_name.value = ""
                        finally:
                            db.close()
                    ui.button("Create & Compete", on_click=create_city_instance).props("color=blue")

                multi_table = ui.table(
                    columns=[
                        {"name": "rank", "label": "Rank", "field": "rank"},
                        {"name": "name", "label": "City", "field": "name", "align": "left"},
                        {"name": "population", "label": "Population", "field": "population"},
                        {"name": "gdp", "label": "GDP ($)", "field": "gdp"},
                        {"name": "happiness", "label": "Happiness", "field": "happiness"},
                        {"name": "overall_score", "label": "Score", "field": "overall_score"},
                    ],
                    rows=[],
                    row_key="name",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_events).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center justify-between"):
                    res_score_val = kpi_card("City Resilience Score")
                    def manual_event():
                        db = SessionLocal()
                        try:
                            c_state = db.query(CityState).first()
                            if c_state:
                                trigger_world_event(db, c_state.tick)
                                db.commit()
                        finally:
                            db.close()
                    ui.button("Trigger Random World Event", on_click=manual_event).props("outline color=red")

                events_table = ui.table(
                    columns=[
                        {"name": "tick", "label": "Tick", "field": "tick"},
                        {"name": "event_type", "label": "Event", "field": "event_type", "align": "left"},
                        {"name": "severity", "label": "Severity", "field": "severity"},
                        {"name": "status", "label": "Status", "field": "status"},
                        {"name": "recovery_progress", "label": "Recovery", "field": "recovery_progress"},
                        {"name": "damage_cost", "label": "Damage ($)", "field": "damage_cost"},
                        {"name": "government_response", "label": "Gov Response", "field": "government_response", "align": "left"},
                    ],
                    rows=[],
                    row_key="id",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_multi).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center gap-3"):
                    new_city_name = ui.input("New City Name", placeholder="Neo-Aether").classes("w-64")
                    def create_city_instance():
                        if not new_city_name.value:
                            return
                        db = SessionLocal()
                        try:
                            if not db.query(CityInstance).filter(CityInstance.name == new_city_name.value).first():
                                db.add(CityInstance(
                                    name=new_city_name.value,
                                    population=100,
                                    gdp=round(110000.0 + len(new_city_name.value) * 3500.0, 2),
                                    happiness=78.5,
                                    resilience_score=84.0,
                                    safety_index=88.0,
                                    overall_score=83.5,
                                ))
                                db.commit()
                                new_city_name.value = ""
                        finally:
                            db.close()
                    ui.button("Create & Compete", on_click=create_city_instance).props("color=blue")

                multi_table = ui.table(
                    columns=[
                        {"name": "rank", "label": "Rank", "field": "rank"},
                        {"name": "name", "label": "City", "field": "name", "align": "left"},
                        {"name": "population", "label": "Population", "field": "population"},
                        {"name": "gdp", "label": "GDP ($)", "field": "gdp"},
                        {"name": "happiness", "label": "Happiness", "field": "happiness"},
                        {"name": "overall_score", "label": "Score", "field": "overall_score"},
                    ],
                    rows=[],
                    row_key="name",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_crime).classes("p-0 space-y-4"):
                with ui.grid(columns=3).classes("w-full gap-4"):
                    safety_val = kpi_card("Safety Index")
                    prison_val = kpi_card("Citizens in Prison")
                    cases_val = kpi_card("Open Investigations")
                crime_table = ui.table(
                    columns=[
                        {"name": "tick", "label": "Tick", "field": "tick"},
                        {"name": "crime_type", "label": "Crime", "field": "crime_type", "align": "left"},
                        {"name": "status", "label": "Workflow Status", "field": "status"},
                        {"name": "sentence_ticks", "label": "Sentence", "field": "sentence_ticks"},
                        {"name": "predicted_risk", "label": "Predicted Risk", "field": "predicted_risk"},
                    ],
                    rows=[],
                    row_key="id",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_multi).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center gap-3"):
                    new_city_name = ui.input("New City Name", placeholder="Neo-Aether").classes("w-64")
                    def create_city_instance():
                        if not new_city_name.value:
                            return
                        db = SessionLocal()
                        try:
                            if not db.query(CityInstance).filter(CityInstance.name == new_city_name.value).first():
                                db.add(CityInstance(
                                    name=new_city_name.value,
                                    population=100,
                                    gdp=round(110000.0 + len(new_city_name.value) * 3500.0, 2),
                                    happiness=78.5,
                                    resilience_score=84.0,
                                    safety_index=88.0,
                                    overall_score=83.5,
                                ))
                                db.commit()
                                new_city_name.value = ""
                        finally:
                            db.close()
                    ui.button("Create & Compete", on_click=create_city_instance).props("color=blue")

                multi_table = ui.table(
                    columns=[
                        {"name": "rank", "label": "Rank", "field": "rank"},
                        {"name": "name", "label": "City", "field": "name", "align": "left"},
                        {"name": "population", "label": "Population", "field": "population"},
                        {"name": "gdp", "label": "GDP ($)", "field": "gdp"},
                        {"name": "happiness", "label": "Happiness", "field": "happiness"},
                        {"name": "overall_score", "label": "Score", "field": "overall_score"},
                    ],
                    rows=[],
                    row_key="name",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_env).classes("p-0 space-y-4"):
                with ui.grid(columns=4).classes("w-full gap-4"):
                    env_weather_val = kpi_card("Season & Weather")
                    env_poll_val = kpi_card("Air Pollution / Water")
                    env_power_val = kpi_card("Power / Renewable")
                    housing_own_val = kpi_card("Home Ownership")

            with ui.tab_panel(tab_market).classes("p-0 space-y-4"):
                with ui.grid(columns=3).classes("w-full gap-4"):
                    pol_party_val = kpi_card("Ruling Party & Mayor")
                    pol_app_val = kpi_card("Public Approval")
                    pol_debate_val = kpi_card("Active Policy Debate")
                stock_table = ui.table(
                    columns=[
                        {"name": "symbol", "label": "Symbol", "field": "symbol", "align": "left"},
                        {"name": "company_name", "label": "Company", "field": "company_name", "align": "left"},
                        {"name": "price", "label": "Price ($)", "field": "price"},
                        {"name": "change_pct", "label": "Change", "field": "change_pct"},
                        {"name": "market_regime", "label": "Regime", "field": "market_regime"},
                    ],
                    rows=[],
                    row_key="symbol",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_analytics).classes("p-0 space-y-4"):
                with ui.grid(columns=3).classes("w-full gap-4"):
                    da_pop = kpi_card("Population & Health")
                    da_econ = kpi_card("Economy & GDP")
                    da_crime = kpi_card("Safety & Crime")
                    da_trans = kpi_card("Transportation & Grid")
                    da_energy = kpi_card("Energy & Environment")
                    da_gov = kpi_card("Housing & Governance")

            with ui.tab_panel(tab_research).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center justify-between flex-wrap gap-3"):
                    preset_sel = ui.select(["Balanced", "High Growth", "Crisis Stress Test", "Swarm Focus"], value="Balanced", label="Simulation Preset").classes("w-44")
                    algo_sel = ui.select(ALGORITHMS, value=ALGORITHMS[0], label="Algorithm").classes("w-56")
                    pop_param = ui.number("Pop Size", value=25, min=5, max=200).classes("w-24")
                    iter_param = ui.number("Iters", value=15, min=5, max=100).classes("w-24")
                    def run_benchmark():
                        db = SessionLocal()
                        try:
                            c_state = db.query(CityState).first()
                            cits = db.query(Citizen).all()
                            pop = len(cits) or 1
                            avg_h = round(sum(c.happiness for c in cits) / pop, 2)
                            res = run_algorithm_benchmark(algo_sel.value, int(pop_param.value or 25), int(iter_param.value or 15))
                            db.add(ExperimentRun(
                                name=f"Exp-{preset_sel.value[:3].upper()}-T{c_state.tick if c_state else 0}",
                                preset=preset_sel.value,
                                algorithm=f"{algo_sel.value} ({res['convergence_ms']}ms)",
                                ticks_run=c_state.tick if c_state else 0,
                                avg_happiness=avg_h,
                                avg_fitness=res["fitness"],
                                gdp=c_state.gdp if c_state else 0.0,
                                resilience_score=round(avg_h * 0.9, 1),
                            ))
                            db.commit()
                        finally:
                            db.close()
                    ui.button("Record Benchmark", on_click=run_benchmark).props("color=blue")
                    ui.button("Export CSV", on_click=lambda: ui.navigate.to("/api/export/citizens.csv", new_tab=True)).props("outline color=cyan")
                    ui.button("Export JSON", on_click=lambda: ui.navigate.to("/api/export/citizens.json", new_tab=True)).props("outline color=cyan")

                stat_label = ui.label("Statistical Analysis: Calculating...").classes("text-xs text-blue-300 font-mono bg-slate-900/60 p-3 rounded-xl border border-blue-500/20 w-full")
                exp_table = ui.table(
                    columns=[
                        {"name": "name", "label": "Experiment", "field": "name", "align": "left"},
                        {"name": "preset", "label": "Preset", "field": "preset"},
                        {"name": "algorithm", "label": "Algorithm", "field": "algorithm", "align": "left"},
                        {"name": "ticks_run", "label": "Ticks", "field": "ticks_run"},
                        {"name": "avg_fitness", "label": "Avg Fitness", "field": "avg_fitness"},
                        {"name": "avg_happiness", "label": "Avg Happy", "field": "avg_happiness"},
                        {"name": "gdp", "label": "GDP ($)", "field": "gdp"},
                    ],
                    rows=[],
                    row_key="id",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_multi).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center gap-3"):
                    new_city_name = ui.input("New City Name", placeholder="Neo-Aether").classes("w-64")
                    def create_city_instance():
                        if not new_city_name.value:
                            return
                        db = SessionLocal()
                        try:
                            if not db.query(CityInstance).filter(CityInstance.name == new_city_name.value).first():
                                db.add(CityInstance(
                                    name=new_city_name.value,
                                    population=100,
                                    gdp=round(110000.0 + len(new_city_name.value) * 3500.0, 2),
                                    happiness=78.5,
                                    resilience_score=84.0,
                                    safety_index=88.0,
                                    overall_score=83.5,
                                ))
                                db.commit()
                                new_city_name.value = ""
                        finally:
                            db.close()
                    ui.button("Create & Compete", on_click=create_city_instance).props("color=blue")

                multi_table = ui.table(
                    columns=[
                        {"name": "rank", "label": "Rank", "field": "rank"},
                        {"name": "name", "label": "City", "field": "name", "align": "left"},
                        {"name": "population", "label": "Population", "field": "population"},
                        {"name": "gdp", "label": "GDP ($)", "field": "gdp"},
                        {"name": "happiness", "label": "Happiness", "field": "happiness"},
                        {"name": "overall_score", "label": "Score", "field": "overall_score"},
                    ],
                    rows=[],
                    row_key="name",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_economy).classes("p-0 space-y-4"):
                with ui.grid(columns=4).classes("w-full gap-4"):
                    gov_val = kpi_card("Gov Budget")
                    inf_val = kpi_card("Inflation / Unemp")
                    prop_val = kpi_card("Avg Property Value")
                    sav_val = kpi_card("Savings / Loans")

                biz_table = ui.table(
                    columns=[
                        {"name": "name", "label": "Building", "field": "name", "align": "left"},
                        {"name": "building_type", "label": "Type", "field": "building_type"},
                        {"name": "occupancy", "label": "Occupancy", "field": "occupancy"},
                        {"name": "status", "label": "Status", "field": "status"},
                        {"name": "balance", "label": "Balance ($)", "field": "balance"},
                        {"name": "revenue", "label": "Revenue ($)", "field": "revenue"},
                        {"name": "is_bankrupt", "label": "Bankrupt", "field": "is_bankrupt"},
                    ],
                    rows=[],
                    row_key="id",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_multi).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center gap-3"):
                    new_city_name = ui.input("New City Name", placeholder="Neo-Aether").classes("w-64")
                    def create_city_instance():
                        if not new_city_name.value:
                            return
                        db = SessionLocal()
                        try:
                            if not db.query(CityInstance).filter(CityInstance.name == new_city_name.value).first():
                                db.add(CityInstance(
                                    name=new_city_name.value,
                                    population=100,
                                    gdp=round(110000.0 + len(new_city_name.value) * 3500.0, 2),
                                    happiness=78.5,
                                    resilience_score=84.0,
                                    safety_index=88.0,
                                    overall_score=83.5,
                                ))
                                db.commit()
                                new_city_name.value = ""
                        finally:
                            db.close()
                    ui.button("Create & Compete", on_click=create_city_instance).props("color=blue")

                multi_table = ui.table(
                    columns=[
                        {"name": "rank", "label": "Rank", "field": "rank"},
                        {"name": "name", "label": "City", "field": "name", "align": "left"},
                        {"name": "population", "label": "Population", "field": "population"},
                        {"name": "gdp", "label": "GDP ($)", "field": "gdp"},
                        {"name": "happiness", "label": "Happiness", "field": "happiness"},
                        {"name": "overall_score", "label": "Score", "field": "overall_score"},
                    ],
                    rows=[],
                    row_key="name",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_crime).classes("p-0 space-y-4"):
                with ui.grid(columns=3).classes("w-full gap-4"):
                    safety_val = kpi_card("Safety Index")
                    prison_val = kpi_card("Citizens in Prison")
                    cases_val = kpi_card("Open Investigations")
                crime_table = ui.table(
                    columns=[
                        {"name": "tick", "label": "Tick", "field": "tick"},
                        {"name": "crime_type", "label": "Crime", "field": "crime_type", "align": "left"},
                        {"name": "status", "label": "Workflow Status", "field": "status"},
                        {"name": "sentence_ticks", "label": "Sentence", "field": "sentence_ticks"},
                        {"name": "predicted_risk", "label": "Predicted Risk", "field": "predicted_risk"},
                    ],
                    rows=[],
                    row_key="id",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_multi).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center gap-3"):
                    new_city_name = ui.input("New City Name", placeholder="Neo-Aether").classes("w-64")
                    def create_city_instance():
                        if not new_city_name.value:
                            return
                        db = SessionLocal()
                        try:
                            if not db.query(CityInstance).filter(CityInstance.name == new_city_name.value).first():
                                db.add(CityInstance(
                                    name=new_city_name.value,
                                    population=100,
                                    gdp=round(110000.0 + len(new_city_name.value) * 3500.0, 2),
                                    happiness=78.5,
                                    resilience_score=84.0,
                                    safety_index=88.0,
                                    overall_score=83.5,
                                ))
                                db.commit()
                                new_city_name.value = ""
                        finally:
                            db.close()
                    ui.button("Create & Compete", on_click=create_city_instance).props("color=blue")

                multi_table = ui.table(
                    columns=[
                        {"name": "rank", "label": "Rank", "field": "rank"},
                        {"name": "name", "label": "City", "field": "name", "align": "left"},
                        {"name": "population", "label": "Population", "field": "population"},
                        {"name": "gdp", "label": "GDP ($)", "field": "gdp"},
                        {"name": "happiness", "label": "Happiness", "field": "happiness"},
                        {"name": "overall_score", "label": "Score", "field": "overall_score"},
                    ],
                    rows=[],
                    row_key="name",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_env).classes("p-0 space-y-4"):
                with ui.grid(columns=4).classes("w-full gap-4"):
                    env_weather_val = kpi_card("Season & Weather")
                    env_poll_val = kpi_card("Air Pollution / Water")
                    env_power_val = kpi_card("Power / Renewable")
                    housing_own_val = kpi_card("Home Ownership")

            with ui.tab_panel(tab_market).classes("p-0 space-y-4"):
                with ui.grid(columns=3).classes("w-full gap-4"):
                    pol_party_val = kpi_card("Ruling Party & Mayor")
                    pol_app_val = kpi_card("Public Approval")
                    pol_debate_val = kpi_card("Active Policy Debate")
                stock_table = ui.table(
                    columns=[
                        {"name": "symbol", "label": "Symbol", "field": "symbol", "align": "left"},
                        {"name": "company_name", "label": "Company", "field": "company_name", "align": "left"},
                        {"name": "price", "label": "Price ($)", "field": "price"},
                        {"name": "change_pct", "label": "Change", "field": "change_pct"},
                        {"name": "market_regime", "label": "Regime", "field": "market_regime"},
                    ],
                    rows=[],
                    row_key="symbol",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_analytics).classes("p-0 space-y-4"):
                with ui.grid(columns=3).classes("w-full gap-4"):
                    da_pop = kpi_card("Population & Health")
                    da_econ = kpi_card("Economy & GDP")
                    da_crime = kpi_card("Safety & Crime")
                    da_trans = kpi_card("Transportation & Grid")
                    da_energy = kpi_card("Energy & Environment")
                    da_gov = kpi_card("Housing & Governance")

            with ui.tab_panel(tab_research).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center justify-between flex-wrap gap-3"):
                    preset_sel = ui.select(["Balanced", "High Growth", "Crisis Stress Test", "Swarm Focus"], value="Balanced", label="Simulation Preset").classes("w-44")
                    algo_sel = ui.select(ALGORITHMS, value=ALGORITHMS[0], label="Algorithm").classes("w-56")
                    pop_param = ui.number("Pop Size", value=25, min=5, max=200).classes("w-24")
                    iter_param = ui.number("Iters", value=15, min=5, max=100).classes("w-24")
                    def run_benchmark():
                        db = SessionLocal()
                        try:
                            c_state = db.query(CityState).first()
                            cits = db.query(Citizen).all()
                            pop = len(cits) or 1
                            avg_h = round(sum(c.happiness for c in cits) / pop, 2)
                            res = run_algorithm_benchmark(algo_sel.value, int(pop_param.value or 25), int(iter_param.value or 15))
                            db.add(ExperimentRun(
                                name=f"Exp-{preset_sel.value[:3].upper()}-T{c_state.tick if c_state else 0}",
                                preset=preset_sel.value,
                                algorithm=f"{algo_sel.value} ({res['convergence_ms']}ms)",
                                ticks_run=c_state.tick if c_state else 0,
                                avg_happiness=avg_h,
                                avg_fitness=res["fitness"],
                                gdp=c_state.gdp if c_state else 0.0,
                                resilience_score=round(avg_h * 0.9, 1),
                            ))
                            db.commit()
                        finally:
                            db.close()
                    ui.button("Record Benchmark", on_click=run_benchmark).props("color=blue")
                    ui.button("Export CSV", on_click=lambda: ui.navigate.to("/api/export/citizens.csv", new_tab=True)).props("outline color=cyan")
                    ui.button("Export JSON", on_click=lambda: ui.navigate.to("/api/export/citizens.json", new_tab=True)).props("outline color=cyan")

                stat_label = ui.label("Statistical Analysis: Calculating...").classes("text-xs text-blue-300 font-mono bg-slate-900/60 p-3 rounded-xl border border-blue-500/20 w-full")
                exp_table = ui.table(
                    columns=[
                        {"name": "name", "label": "Experiment", "field": "name", "align": "left"},
                        {"name": "preset", "label": "Preset", "field": "preset"},
                        {"name": "algorithm", "label": "Algorithm", "field": "algorithm", "align": "left"},
                        {"name": "ticks_run", "label": "Ticks", "field": "ticks_run"},
                        {"name": "avg_fitness", "label": "Avg Fitness", "field": "avg_fitness"},
                        {"name": "avg_happiness", "label": "Avg Happy", "field": "avg_happiness"},
                        {"name": "gdp", "label": "GDP ($)", "field": "gdp"},
                    ],
                    rows=[],
                    row_key="id",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_multi).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center gap-3"):
                    new_city_name = ui.input("New City Name", placeholder="Neo-Aether").classes("w-64")
                    def create_city_instance():
                        if not new_city_name.value:
                            return
                        db = SessionLocal()
                        try:
                            if not db.query(CityInstance).filter(CityInstance.name == new_city_name.value).first():
                                db.add(CityInstance(
                                    name=new_city_name.value,
                                    population=100,
                                    gdp=round(110000.0 + len(new_city_name.value) * 3500.0, 2),
                                    happiness=78.5,
                                    resilience_score=84.0,
                                    safety_index=88.0,
                                    overall_score=83.5,
                                ))
                                db.commit()
                                new_city_name.value = ""
                        finally:
                            db.close()
                    ui.button("Create & Compete", on_click=create_city_instance).props("color=blue")

                multi_table = ui.table(
                    columns=[
                        {"name": "rank", "label": "Rank", "field": "rank"},
                        {"name": "name", "label": "City", "field": "name", "align": "left"},
                        {"name": "population", "label": "Population", "field": "population"},
                        {"name": "gdp", "label": "GDP ($)", "field": "gdp"},
                        {"name": "happiness", "label": "Happiness", "field": "happiness"},
                        {"name": "overall_score", "label": "Score", "field": "overall_score"},
                    ],
                    rows=[],
                    row_key="name",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_events).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center justify-between"):
                    res_score_val = kpi_card("City Resilience Score")
                    def manual_event():
                        db = SessionLocal()
                        try:
                            c_state = db.query(CityState).first()
                            if c_state:
                                trigger_world_event(db, c_state.tick)
                                db.commit()
                        finally:
                            db.close()
                    ui.button("Trigger Random World Event", on_click=manual_event).props("outline color=red")

                events_table = ui.table(
                    columns=[
                        {"name": "tick", "label": "Tick", "field": "tick"},
                        {"name": "event_type", "label": "Event", "field": "event_type", "align": "left"},
                        {"name": "severity", "label": "Severity", "field": "severity"},
                        {"name": "status", "label": "Status", "field": "status"},
                        {"name": "recovery_progress", "label": "Recovery", "field": "recovery_progress"},
                        {"name": "damage_cost", "label": "Damage ($)", "field": "damage_cost"},
                        {"name": "government_response", "label": "Gov Response", "field": "government_response", "align": "left"},
                    ],
                    rows=[],
                    row_key="id",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_multi).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center gap-3"):
                    new_city_name = ui.input("New City Name", placeholder="Neo-Aether").classes("w-64")
                    def create_city_instance():
                        if not new_city_name.value:
                            return
                        db = SessionLocal()
                        try:
                            if not db.query(CityInstance).filter(CityInstance.name == new_city_name.value).first():
                                db.add(CityInstance(
                                    name=new_city_name.value,
                                    population=100,
                                    gdp=round(110000.0 + len(new_city_name.value) * 3500.0, 2),
                                    happiness=78.5,
                                    resilience_score=84.0,
                                    safety_index=88.0,
                                    overall_score=83.5,
                                ))
                                db.commit()
                                new_city_name.value = ""
                        finally:
                            db.close()
                    ui.button("Create & Compete", on_click=create_city_instance).props("color=blue")

                multi_table = ui.table(
                    columns=[
                        {"name": "rank", "label": "Rank", "field": "rank"},
                        {"name": "name", "label": "City", "field": "name", "align": "left"},
                        {"name": "population", "label": "Population", "field": "population"},
                        {"name": "gdp", "label": "GDP ($)", "field": "gdp"},
                        {"name": "happiness", "label": "Happiness", "field": "happiness"},
                        {"name": "overall_score", "label": "Score", "field": "overall_score"},
                    ],
                    rows=[],
                    row_key="name",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_crime).classes("p-0 space-y-4"):
                with ui.grid(columns=3).classes("w-full gap-4"):
                    safety_val = kpi_card("Safety Index")
                    prison_val = kpi_card("Citizens in Prison")
                    cases_val = kpi_card("Open Investigations")
                crime_table = ui.table(
                    columns=[
                        {"name": "tick", "label": "Tick", "field": "tick"},
                        {"name": "crime_type", "label": "Crime", "field": "crime_type", "align": "left"},
                        {"name": "status", "label": "Workflow Status", "field": "status"},
                        {"name": "sentence_ticks", "label": "Sentence", "field": "sentence_ticks"},
                        {"name": "predicted_risk", "label": "Predicted Risk", "field": "predicted_risk"},
                    ],
                    rows=[],
                    row_key="id",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_multi).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center gap-3"):
                    new_city_name = ui.input("New City Name", placeholder="Neo-Aether").classes("w-64")
                    def create_city_instance():
                        if not new_city_name.value:
                            return
                        db = SessionLocal()
                        try:
                            if not db.query(CityInstance).filter(CityInstance.name == new_city_name.value).first():
                                db.add(CityInstance(
                                    name=new_city_name.value,
                                    population=100,
                                    gdp=round(110000.0 + len(new_city_name.value) * 3500.0, 2),
                                    happiness=78.5,
                                    resilience_score=84.0,
                                    safety_index=88.0,
                                    overall_score=83.5,
                                ))
                                db.commit()
                                new_city_name.value = ""
                        finally:
                            db.close()
                    ui.button("Create & Compete", on_click=create_city_instance).props("color=blue")

                multi_table = ui.table(
                    columns=[
                        {"name": "rank", "label": "Rank", "field": "rank"},
                        {"name": "name", "label": "City", "field": "name", "align": "left"},
                        {"name": "population", "label": "Population", "field": "population"},
                        {"name": "gdp", "label": "GDP ($)", "field": "gdp"},
                        {"name": "happiness", "label": "Happiness", "field": "happiness"},
                        {"name": "overall_score", "label": "Score", "field": "overall_score"},
                    ],
                    rows=[],
                    row_key="name",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_env).classes("p-0 space-y-4"):
                with ui.grid(columns=4).classes("w-full gap-4"):
                    env_weather_val = kpi_card("Season & Weather")
                    env_poll_val = kpi_card("Air Pollution / Water")
                    env_power_val = kpi_card("Power / Renewable")
                    housing_own_val = kpi_card("Home Ownership")

            with ui.tab_panel(tab_market).classes("p-0 space-y-4"):
                with ui.grid(columns=3).classes("w-full gap-4"):
                    pol_party_val = kpi_card("Ruling Party & Mayor")
                    pol_app_val = kpi_card("Public Approval")
                    pol_debate_val = kpi_card("Active Policy Debate")
                stock_table = ui.table(
                    columns=[
                        {"name": "symbol", "label": "Symbol", "field": "symbol", "align": "left"},
                        {"name": "company_name", "label": "Company", "field": "company_name", "align": "left"},
                        {"name": "price", "label": "Price ($)", "field": "price"},
                        {"name": "change_pct", "label": "Change", "field": "change_pct"},
                        {"name": "market_regime", "label": "Regime", "field": "market_regime"},
                    ],
                    rows=[],
                    row_key="symbol",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_analytics).classes("p-0 space-y-4"):
                with ui.grid(columns=3).classes("w-full gap-4"):
                    da_pop = kpi_card("Population & Health")
                    da_econ = kpi_card("Economy & GDP")
                    da_crime = kpi_card("Safety & Crime")
                    da_trans = kpi_card("Transportation & Grid")
                    da_energy = kpi_card("Energy & Environment")
                    da_gov = kpi_card("Housing & Governance")

            with ui.tab_panel(tab_research).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center justify-between flex-wrap gap-3"):
                    preset_sel = ui.select(["Balanced", "High Growth", "Crisis Stress Test", "Swarm Focus"], value="Balanced", label="Simulation Preset").classes("w-44")
                    algo_sel = ui.select(ALGORITHMS, value=ALGORITHMS[0], label="Algorithm").classes("w-56")
                    pop_param = ui.number("Pop Size", value=25, min=5, max=200).classes("w-24")
                    iter_param = ui.number("Iters", value=15, min=5, max=100).classes("w-24")
                    def run_benchmark():
                        db = SessionLocal()
                        try:
                            c_state = db.query(CityState).first()
                            cits = db.query(Citizen).all()
                            pop = len(cits) or 1
                            avg_h = round(sum(c.happiness for c in cits) / pop, 2)
                            res = run_algorithm_benchmark(algo_sel.value, int(pop_param.value or 25), int(iter_param.value or 15))
                            db.add(ExperimentRun(
                                name=f"Exp-{preset_sel.value[:3].upper()}-T{c_state.tick if c_state else 0}",
                                preset=preset_sel.value,
                                algorithm=f"{algo_sel.value} ({res['convergence_ms']}ms)",
                                ticks_run=c_state.tick if c_state else 0,
                                avg_happiness=avg_h,
                                avg_fitness=res["fitness"],
                                gdp=c_state.gdp if c_state else 0.0,
                                resilience_score=round(avg_h * 0.9, 1),
                            ))
                            db.commit()
                        finally:
                            db.close()
                    ui.button("Record Benchmark", on_click=run_benchmark).props("color=blue")
                    ui.button("Export CSV", on_click=lambda: ui.navigate.to("/api/export/citizens.csv", new_tab=True)).props("outline color=cyan")
                    ui.button("Export JSON", on_click=lambda: ui.navigate.to("/api/export/citizens.json", new_tab=True)).props("outline color=cyan")

                stat_label = ui.label("Statistical Analysis: Calculating...").classes("text-xs text-blue-300 font-mono bg-slate-900/60 p-3 rounded-xl border border-blue-500/20 w-full")
                exp_table = ui.table(
                    columns=[
                        {"name": "name", "label": "Experiment", "field": "name", "align": "left"},
                        {"name": "preset", "label": "Preset", "field": "preset"},
                        {"name": "algorithm", "label": "Algorithm", "field": "algorithm", "align": "left"},
                        {"name": "ticks_run", "label": "Ticks", "field": "ticks_run"},
                        {"name": "avg_fitness", "label": "Avg Fitness", "field": "avg_fitness"},
                        {"name": "avg_happiness", "label": "Avg Happy", "field": "avg_happiness"},
                        {"name": "gdp", "label": "GDP ($)", "field": "gdp"},
                    ],
                    rows=[],
                    row_key="id",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_multi).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center gap-3"):
                    new_city_name = ui.input("New City Name", placeholder="Neo-Aether").classes("w-64")
                    def create_city_instance():
                        if not new_city_name.value:
                            return
                        db = SessionLocal()
                        try:
                            if not db.query(CityInstance).filter(CityInstance.name == new_city_name.value).first():
                                db.add(CityInstance(
                                    name=new_city_name.value,
                                    population=100,
                                    gdp=round(110000.0 + len(new_city_name.value) * 3500.0, 2),
                                    happiness=78.5,
                                    resilience_score=84.0,
                                    safety_index=88.0,
                                    overall_score=83.5,
                                ))
                                db.commit()
                                new_city_name.value = ""
                        finally:
                            db.close()
                    ui.button("Create & Compete", on_click=create_city_instance).props("color=blue")

                multi_table = ui.table(
                    columns=[
                        {"name": "rank", "label": "Rank", "field": "rank"},
                        {"name": "name", "label": "City", "field": "name", "align": "left"},
                        {"name": "population", "label": "Population", "field": "population"},
                        {"name": "gdp", "label": "GDP ($)", "field": "gdp"},
                        {"name": "happiness", "label": "Happiness", "field": "happiness"},
                        {"name": "overall_score", "label": "Score", "field": "overall_score"},
                    ],
                    rows=[],
                    row_key="name",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_social).classes("p-0 space-y-4"):
                with ui.grid(columns=4).classes("w-full gap-4"):
                    rel_total_val = kpi_card("Total Connections")
                    rel_trust_val = kpi_card("Avg Trust")
                    rel_family_val = kpi_card("Families")
                    rel_rival_val = kpi_card("Conflicts / Rivals")
                social_svg = ui.html("").classes("w-full flex justify-center bg-slate-900/60 border border-blue-500/20 rounded-xl p-4")

            with ui.tab_panel(tab_ci).classes("p-0 space-y-4"):
                with ui.grid(columns=4).classes("w-full gap-4"):
                    ci_gen_val = kpi_card("GA Generation")
                    ci_avg_fit_val = kpi_card("Avg Fitness Score")
                    ci_best_fit_val = kpi_card("Best Fitness")
                    ci_pso_val = kpi_card("PSO Convergence Cost")
                ci_svg = ui.html("").classes("w-full flex justify-center bg-slate-900/60 border border-blue-500/20 rounded-xl p-4")

            with ui.tab_panel(tab_gov).classes("p-0 space-y-4"):
                gov_table = ui.table(
                    columns=[
                        {"name": "tick", "label": "Tick", "field": "tick"},
                        {"name": "domain", "label": "Domain", "field": "domain", "align": "left"},
                        {"name": "prediction", "label": "Predicted Issue", "field": "prediction", "align": "left"},
                        {"name": "policy_action", "label": "Policy Enacted", "field": "policy_action", "align": "left"},
                        {"name": "confidence", "label": "Confidence", "field": "confidence"},
                        {"name": "success_score", "label": "Success", "field": "success_score"},
                        {"name": "impact_delta", "label": "Impact", "field": "impact_delta"},
                        {"name": "status", "label": "Status", "field": "status"},
                        {"name": "reasoning", "label": "AI Reasoning", "field": "reasoning", "align": "left"},
                    ],
                    rows=[],
                    row_key="id",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_multi).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center gap-3"):
                    new_city_name = ui.input("New City Name", placeholder="Neo-Aether").classes("w-64")
                    def create_city_instance():
                        if not new_city_name.value:
                            return
                        db = SessionLocal()
                        try:
                            if not db.query(CityInstance).filter(CityInstance.name == new_city_name.value).first():
                                db.add(CityInstance(
                                    name=new_city_name.value,
                                    population=100,
                                    gdp=round(110000.0 + len(new_city_name.value) * 3500.0, 2),
                                    happiness=78.5,
                                    resilience_score=84.0,
                                    safety_index=88.0,
                                    overall_score=83.5,
                                ))
                                db.commit()
                                new_city_name.value = ""
                        finally:
                            db.close()
                    ui.button("Create & Compete", on_click=create_city_instance).props("color=blue")

                multi_table = ui.table(
                    columns=[
                        {"name": "rank", "label": "Rank", "field": "rank"},
                        {"name": "name", "label": "City", "field": "name", "align": "left"},
                        {"name": "population", "label": "Population", "field": "population"},
                        {"name": "gdp", "label": "GDP ($)", "field": "gdp"},
                        {"name": "happiness", "label": "Happiness", "field": "happiness"},
                        {"name": "overall_score", "label": "Score", "field": "overall_score"},
                    ],
                    rows=[],
                    row_key="name",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_crime).classes("p-0 space-y-4"):
                with ui.grid(columns=3).classes("w-full gap-4"):
                    safety_val = kpi_card("Safety Index")
                    prison_val = kpi_card("Citizens in Prison")
                    cases_val = kpi_card("Open Investigations")
                crime_table = ui.table(
                    columns=[
                        {"name": "tick", "label": "Tick", "field": "tick"},
                        {"name": "crime_type", "label": "Crime", "field": "crime_type", "align": "left"},
                        {"name": "status", "label": "Workflow Status", "field": "status"},
                        {"name": "sentence_ticks", "label": "Sentence", "field": "sentence_ticks"},
                        {"name": "predicted_risk", "label": "Predicted Risk", "field": "predicted_risk"},
                    ],
                    rows=[],
                    row_key="id",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_multi).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center gap-3"):
                    new_city_name = ui.input("New City Name", placeholder="Neo-Aether").classes("w-64")
                    def create_city_instance():
                        if not new_city_name.value:
                            return
                        db = SessionLocal()
                        try:
                            if not db.query(CityInstance).filter(CityInstance.name == new_city_name.value).first():
                                db.add(CityInstance(
                                    name=new_city_name.value,
                                    population=100,
                                    gdp=round(110000.0 + len(new_city_name.value) * 3500.0, 2),
                                    happiness=78.5,
                                    resilience_score=84.0,
                                    safety_index=88.0,
                                    overall_score=83.5,
                                ))
                                db.commit()
                                new_city_name.value = ""
                        finally:
                            db.close()
                    ui.button("Create & Compete", on_click=create_city_instance).props("color=blue")

                multi_table = ui.table(
                    columns=[
                        {"name": "rank", "label": "Rank", "field": "rank"},
                        {"name": "name", "label": "City", "field": "name", "align": "left"},
                        {"name": "population", "label": "Population", "field": "population"},
                        {"name": "gdp", "label": "GDP ($)", "field": "gdp"},
                        {"name": "happiness", "label": "Happiness", "field": "happiness"},
                        {"name": "overall_score", "label": "Score", "field": "overall_score"},
                    ],
                    rows=[],
                    row_key="name",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_env).classes("p-0 space-y-4"):
                with ui.grid(columns=4).classes("w-full gap-4"):
                    env_weather_val = kpi_card("Season & Weather")
                    env_poll_val = kpi_card("Air Pollution / Water")
                    env_power_val = kpi_card("Power / Renewable")
                    housing_own_val = kpi_card("Home Ownership")

            with ui.tab_panel(tab_market).classes("p-0 space-y-4"):
                with ui.grid(columns=3).classes("w-full gap-4"):
                    pol_party_val = kpi_card("Ruling Party & Mayor")
                    pol_app_val = kpi_card("Public Approval")
                    pol_debate_val = kpi_card("Active Policy Debate")
                stock_table = ui.table(
                    columns=[
                        {"name": "symbol", "label": "Symbol", "field": "symbol", "align": "left"},
                        {"name": "company_name", "label": "Company", "field": "company_name", "align": "left"},
                        {"name": "price", "label": "Price ($)", "field": "price"},
                        {"name": "change_pct", "label": "Change", "field": "change_pct"},
                        {"name": "market_regime", "label": "Regime", "field": "market_regime"},
                    ],
                    rows=[],
                    row_key="symbol",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_analytics).classes("p-0 space-y-4"):
                with ui.grid(columns=3).classes("w-full gap-4"):
                    da_pop = kpi_card("Population & Health")
                    da_econ = kpi_card("Economy & GDP")
                    da_crime = kpi_card("Safety & Crime")
                    da_trans = kpi_card("Transportation & Grid")
                    da_energy = kpi_card("Energy & Environment")
                    da_gov = kpi_card("Housing & Governance")

            with ui.tab_panel(tab_research).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center justify-between flex-wrap gap-3"):
                    preset_sel = ui.select(["Balanced", "High Growth", "Crisis Stress Test", "Swarm Focus"], value="Balanced", label="Simulation Preset").classes("w-44")
                    algo_sel = ui.select(ALGORITHMS, value=ALGORITHMS[0], label="Algorithm").classes("w-56")
                    pop_param = ui.number("Pop Size", value=25, min=5, max=200).classes("w-24")
                    iter_param = ui.number("Iters", value=15, min=5, max=100).classes("w-24")
                    def run_benchmark():
                        db = SessionLocal()
                        try:
                            c_state = db.query(CityState).first()
                            cits = db.query(Citizen).all()
                            pop = len(cits) or 1
                            avg_h = round(sum(c.happiness for c in cits) / pop, 2)
                            res = run_algorithm_benchmark(algo_sel.value, int(pop_param.value or 25), int(iter_param.value or 15))
                            db.add(ExperimentRun(
                                name=f"Exp-{preset_sel.value[:3].upper()}-T{c_state.tick if c_state else 0}",
                                preset=preset_sel.value,
                                algorithm=f"{algo_sel.value} ({res['convergence_ms']}ms)",
                                ticks_run=c_state.tick if c_state else 0,
                                avg_happiness=avg_h,
                                avg_fitness=res["fitness"],
                                gdp=c_state.gdp if c_state else 0.0,
                                resilience_score=round(avg_h * 0.9, 1),
                            ))
                            db.commit()
                        finally:
                            db.close()
                    ui.button("Record Benchmark", on_click=run_benchmark).props("color=blue")
                    ui.button("Export CSV", on_click=lambda: ui.navigate.to("/api/export/citizens.csv", new_tab=True)).props("outline color=cyan")
                    ui.button("Export JSON", on_click=lambda: ui.navigate.to("/api/export/citizens.json", new_tab=True)).props("outline color=cyan")

                stat_label = ui.label("Statistical Analysis: Calculating...").classes("text-xs text-blue-300 font-mono bg-slate-900/60 p-3 rounded-xl border border-blue-500/20 w-full")
                exp_table = ui.table(
                    columns=[
                        {"name": "name", "label": "Experiment", "field": "name", "align": "left"},
                        {"name": "preset", "label": "Preset", "field": "preset"},
                        {"name": "algorithm", "label": "Algorithm", "field": "algorithm", "align": "left"},
                        {"name": "ticks_run", "label": "Ticks", "field": "ticks_run"},
                        {"name": "avg_fitness", "label": "Avg Fitness", "field": "avg_fitness"},
                        {"name": "avg_happiness", "label": "Avg Happy", "field": "avg_happiness"},
                        {"name": "gdp", "label": "GDP ($)", "field": "gdp"},
                    ],
                    rows=[],
                    row_key="id",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_multi).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center gap-3"):
                    new_city_name = ui.input("New City Name", placeholder="Neo-Aether").classes("w-64")
                    def create_city_instance():
                        if not new_city_name.value:
                            return
                        db = SessionLocal()
                        try:
                            if not db.query(CityInstance).filter(CityInstance.name == new_city_name.value).first():
                                db.add(CityInstance(
                                    name=new_city_name.value,
                                    population=100,
                                    gdp=round(110000.0 + len(new_city_name.value) * 3500.0, 2),
                                    happiness=78.5,
                                    resilience_score=84.0,
                                    safety_index=88.0,
                                    overall_score=83.5,
                                ))
                                db.commit()
                                new_city_name.value = ""
                        finally:
                            db.close()
                    ui.button("Create & Compete", on_click=create_city_instance).props("color=blue")

                multi_table = ui.table(
                    columns=[
                        {"name": "rank", "label": "Rank", "field": "rank"},
                        {"name": "name", "label": "City", "field": "name", "align": "left"},
                        {"name": "population", "label": "Population", "field": "population"},
                        {"name": "gdp", "label": "GDP ($)", "field": "gdp"},
                        {"name": "happiness", "label": "Happiness", "field": "happiness"},
                        {"name": "overall_score", "label": "Score", "field": "overall_score"},
                    ],
                    rows=[],
                    row_key="name",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_events).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center justify-between"):
                    res_score_val = kpi_card("City Resilience Score")
                    def manual_event():
                        db = SessionLocal()
                        try:
                            c_state = db.query(CityState).first()
                            if c_state:
                                trigger_world_event(db, c_state.tick)
                                db.commit()
                        finally:
                            db.close()
                    ui.button("Trigger Random World Event", on_click=manual_event).props("outline color=red")

                events_table = ui.table(
                    columns=[
                        {"name": "tick", "label": "Tick", "field": "tick"},
                        {"name": "event_type", "label": "Event", "field": "event_type", "align": "left"},
                        {"name": "severity", "label": "Severity", "field": "severity"},
                        {"name": "status", "label": "Status", "field": "status"},
                        {"name": "recovery_progress", "label": "Recovery", "field": "recovery_progress"},
                        {"name": "damage_cost", "label": "Damage ($)", "field": "damage_cost"},
                        {"name": "government_response", "label": "Gov Response", "field": "government_response", "align": "left"},
                    ],
                    rows=[],
                    row_key="id",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_multi).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center gap-3"):
                    new_city_name = ui.input("New City Name", placeholder="Neo-Aether").classes("w-64")
                    def create_city_instance():
                        if not new_city_name.value:
                            return
                        db = SessionLocal()
                        try:
                            if not db.query(CityInstance).filter(CityInstance.name == new_city_name.value).first():
                                db.add(CityInstance(
                                    name=new_city_name.value,
                                    population=100,
                                    gdp=round(110000.0 + len(new_city_name.value) * 3500.0, 2),
                                    happiness=78.5,
                                    resilience_score=84.0,
                                    safety_index=88.0,
                                    overall_score=83.5,
                                ))
                                db.commit()
                                new_city_name.value = ""
                        finally:
                            db.close()
                    ui.button("Create & Compete", on_click=create_city_instance).props("color=blue")

                multi_table = ui.table(
                    columns=[
                        {"name": "rank", "label": "Rank", "field": "rank"},
                        {"name": "name", "label": "City", "field": "name", "align": "left"},
                        {"name": "population", "label": "Population", "field": "population"},
                        {"name": "gdp", "label": "GDP ($)", "field": "gdp"},
                        {"name": "happiness", "label": "Happiness", "field": "happiness"},
                        {"name": "overall_score", "label": "Score", "field": "overall_score"},
                    ],
                    rows=[],
                    row_key="name",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_crime).classes("p-0 space-y-4"):
                with ui.grid(columns=3).classes("w-full gap-4"):
                    safety_val = kpi_card("Safety Index")
                    prison_val = kpi_card("Citizens in Prison")
                    cases_val = kpi_card("Open Investigations")
                crime_table = ui.table(
                    columns=[
                        {"name": "tick", "label": "Tick", "field": "tick"},
                        {"name": "crime_type", "label": "Crime", "field": "crime_type", "align": "left"},
                        {"name": "status", "label": "Workflow Status", "field": "status"},
                        {"name": "sentence_ticks", "label": "Sentence", "field": "sentence_ticks"},
                        {"name": "predicted_risk", "label": "Predicted Risk", "field": "predicted_risk"},
                    ],
                    rows=[],
                    row_key="id",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_multi).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center gap-3"):
                    new_city_name = ui.input("New City Name", placeholder="Neo-Aether").classes("w-64")
                    def create_city_instance():
                        if not new_city_name.value:
                            return
                        db = SessionLocal()
                        try:
                            if not db.query(CityInstance).filter(CityInstance.name == new_city_name.value).first():
                                db.add(CityInstance(
                                    name=new_city_name.value,
                                    population=100,
                                    gdp=round(110000.0 + len(new_city_name.value) * 3500.0, 2),
                                    happiness=78.5,
                                    resilience_score=84.0,
                                    safety_index=88.0,
                                    overall_score=83.5,
                                ))
                                db.commit()
                                new_city_name.value = ""
                        finally:
                            db.close()
                    ui.button("Create & Compete", on_click=create_city_instance).props("color=blue")

                multi_table = ui.table(
                    columns=[
                        {"name": "rank", "label": "Rank", "field": "rank"},
                        {"name": "name", "label": "City", "field": "name", "align": "left"},
                        {"name": "population", "label": "Population", "field": "population"},
                        {"name": "gdp", "label": "GDP ($)", "field": "gdp"},
                        {"name": "happiness", "label": "Happiness", "field": "happiness"},
                        {"name": "overall_score", "label": "Score", "field": "overall_score"},
                    ],
                    rows=[],
                    row_key="name",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_env).classes("p-0 space-y-4"):
                with ui.grid(columns=4).classes("w-full gap-4"):
                    env_weather_val = kpi_card("Season & Weather")
                    env_poll_val = kpi_card("Air Pollution / Water")
                    env_power_val = kpi_card("Power / Renewable")
                    housing_own_val = kpi_card("Home Ownership")

            with ui.tab_panel(tab_market).classes("p-0 space-y-4"):
                with ui.grid(columns=3).classes("w-full gap-4"):
                    pol_party_val = kpi_card("Ruling Party & Mayor")
                    pol_app_val = kpi_card("Public Approval")
                    pol_debate_val = kpi_card("Active Policy Debate")
                stock_table = ui.table(
                    columns=[
                        {"name": "symbol", "label": "Symbol", "field": "symbol", "align": "left"},
                        {"name": "company_name", "label": "Company", "field": "company_name", "align": "left"},
                        {"name": "price", "label": "Price ($)", "field": "price"},
                        {"name": "change_pct", "label": "Change", "field": "change_pct"},
                        {"name": "market_regime", "label": "Regime", "field": "market_regime"},
                    ],
                    rows=[],
                    row_key="symbol",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_analytics).classes("p-0 space-y-4"):
                with ui.grid(columns=3).classes("w-full gap-4"):
                    da_pop = kpi_card("Population & Health")
                    da_econ = kpi_card("Economy & GDP")
                    da_crime = kpi_card("Safety & Crime")
                    da_trans = kpi_card("Transportation & Grid")
                    da_energy = kpi_card("Energy & Environment")
                    da_gov = kpi_card("Housing & Governance")

            with ui.tab_panel(tab_research).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center justify-between flex-wrap gap-3"):
                    preset_sel = ui.select(["Balanced", "High Growth", "Crisis Stress Test", "Swarm Focus"], value="Balanced", label="Simulation Preset").classes("w-44")
                    algo_sel = ui.select(ALGORITHMS, value=ALGORITHMS[0], label="Algorithm").classes("w-56")
                    pop_param = ui.number("Pop Size", value=25, min=5, max=200).classes("w-24")
                    iter_param = ui.number("Iters", value=15, min=5, max=100).classes("w-24")
                    def run_benchmark():
                        db = SessionLocal()
                        try:
                            c_state = db.query(CityState).first()
                            cits = db.query(Citizen).all()
                            pop = len(cits) or 1
                            avg_h = round(sum(c.happiness for c in cits) / pop, 2)
                            res = run_algorithm_benchmark(algo_sel.value, int(pop_param.value or 25), int(iter_param.value or 15))
                            db.add(ExperimentRun(
                                name=f"Exp-{preset_sel.value[:3].upper()}-T{c_state.tick if c_state else 0}",
                                preset=preset_sel.value,
                                algorithm=f"{algo_sel.value} ({res['convergence_ms']}ms)",
                                ticks_run=c_state.tick if c_state else 0,
                                avg_happiness=avg_h,
                                avg_fitness=res["fitness"],
                                gdp=c_state.gdp if c_state else 0.0,
                                resilience_score=round(avg_h * 0.9, 1),
                            ))
                            db.commit()
                        finally:
                            db.close()
                    ui.button("Record Benchmark", on_click=run_benchmark).props("color=blue")
                    ui.button("Export CSV", on_click=lambda: ui.navigate.to("/api/export/citizens.csv", new_tab=True)).props("outline color=cyan")
                    ui.button("Export JSON", on_click=lambda: ui.navigate.to("/api/export/citizens.json", new_tab=True)).props("outline color=cyan")

                stat_label = ui.label("Statistical Analysis: Calculating...").classes("text-xs text-blue-300 font-mono bg-slate-900/60 p-3 rounded-xl border border-blue-500/20 w-full")
                exp_table = ui.table(
                    columns=[
                        {"name": "name", "label": "Experiment", "field": "name", "align": "left"},
                        {"name": "preset", "label": "Preset", "field": "preset"},
                        {"name": "algorithm", "label": "Algorithm", "field": "algorithm", "align": "left"},
                        {"name": "ticks_run", "label": "Ticks", "field": "ticks_run"},
                        {"name": "avg_fitness", "label": "Avg Fitness", "field": "avg_fitness"},
                        {"name": "avg_happiness", "label": "Avg Happy", "field": "avg_happiness"},
                        {"name": "gdp", "label": "GDP ($)", "field": "gdp"},
                    ],
                    rows=[],
                    row_key="id",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

            with ui.tab_panel(tab_multi).classes("p-0 space-y-4"):
                with ui.row().classes("w-full items-center gap-3"):
                    new_city_name = ui.input("New City Name", placeholder="Neo-Aether").classes("w-64")
                    def create_city_instance():
                        if not new_city_name.value:
                            return
                        db = SessionLocal()
                        try:
                            if not db.query(CityInstance).filter(CityInstance.name == new_city_name.value).first():
                                db.add(CityInstance(
                                    name=new_city_name.value,
                                    population=100,
                                    gdp=round(110000.0 + len(new_city_name.value) * 3500.0, 2),
                                    happiness=78.5,
                                    resilience_score=84.0,
                                    safety_index=88.0,
                                    overall_score=83.5,
                                ))
                                db.commit()
                                new_city_name.value = ""
                        finally:
                            db.close()
                    ui.button("Create & Compete", on_click=create_city_instance).props("color=blue")

                multi_table = ui.table(
                    columns=[
                        {"name": "rank", "label": "Rank", "field": "rank"},
                        {"name": "name", "label": "City", "field": "name", "align": "left"},
                        {"name": "population", "label": "Population", "field": "population"},
                        {"name": "gdp", "label": "GDP ($)", "field": "gdp"},
                        {"name": "happiness", "label": "Happiness", "field": "happiness"},
                        {"name": "overall_score", "label": "Score", "field": "overall_score"},
                    ],
                    rows=[],
                    row_key="name",
                ).classes("w-full bg-slate-900/60 border border-slate-800 rounded-xl")

    selected_citizen_id = {"value": None}

    with ui.dialog() as inspector_dialog, ui.card().classes("w-full max-w-2xl bg-slate-900 border border-blue-500/30 p-6 text-slate-100"):
        with ui.row().classes("w-full items-center justify-between"):
            insp_name = ui.label("Citizen Inspector").classes("text-xl font-bold text-white")
            ui.button("Close", on_click=inspector_dialog.close).props("flat color=blue")
        insp_meta = ui.label("").classes("text-xs text-blue-400")
        with ui.card().classes("w-full bg-blue-950/40 border border-blue-500/30 p-4 rounded-xl mt-2"):
            ui.label("Explainable AI — Human-Language Reasoning").classes("text-xs font-semibold text-blue-300 uppercase")
            insp_reason = ui.label("").classes("text-sm text-white mt-1")
            insp_algo = ui.label("").classes("text-xs text-cyan-300 mt-1")
        with ui.grid(columns=2).classes("w-full gap-3 mt-3"):
            insp_goal = ui.label("").classes("text-xs bg-slate-800/60 p-3 rounded-lg")
            insp_emotion = ui.label("").classes("text-xs bg-slate-800/60 p-3 rounded-lg")
            insp_fitness = ui.label("").classes("text-xs bg-slate-800/60 p-3 rounded-lg")
            insp_predict = ui.label("").classes("text-xs bg-slate-800/60 p-3 rounded-lg")
        insp_personality = ui.label("").classes("text-xs bg-slate-800/60 p-3 rounded-lg w-full mt-2")
        insp_rels = ui.label("").classes("text-xs bg-slate-800/60 p-3 rounded-lg w-full mt-2")
        insp_memory = ui.label("").classes("text-xs bg-slate-800/60 p-3 rounded-lg w-full mt-2")

    def refresh_inspector(db):
        cid = selected_citizen_id["value"]
        if not cid or not inspector_dialog.value:
            return
        c = db.query(Citizen).filter(Citizen.id == cid).first()
        if not c:
            return
        insp_name.set_text(f"{c.name} — {c.occupation}")
        insp_meta.set_text(f"UUID: {c.uuid} • Age {c.age} • {c.gender} • {c.education} • State: {c.current_state.upper()}")
        plain_reason = (
            f"{c.name} chose to '{c.current_state}' because their energy is {c.energy:.0f}%, "
            f"health is {c.health:.0f}%, and cash is ${c.money:,.2f}. ({c.decision_reasoning})"
        )
        insp_reason.set_text(plain_reason)
        insp_algo.set_text(f"Algorithm: {c.algorithm_influence} | Fitness Score: {c.fitness_score:.4f}")
        insp_goal.set_text(f"Current Goal: {', '.join(c.goals or ['Optimize well-being'])}")
        emotion = "Thriving & Happy" if c.happiness > 75 else ("Balanced" if c.happiness > 45 else "Stressed")
        insp_emotion.set_text(f"Emotional State: {emotion} ({c.happiness:.0f}% happiness)")
        insp_fitness.set_text(f"Fitness & Wealth: {c.fitness_score:.4f} | Savings: ${c.savings:,.0f} | Loans: ${c.loan_balance:,.0f}")
        next_pred = "Rest/Sleep at home" if c.energy < 40 else ("Work & earn salary" if c.money < 500 else "Socialize or dine out")
        insp_predict.set_text(f"Predicted Future Behaviour: {next_pred}")
        traits = ", ".join(f"{k.title()}: {int(v*100)}%" for k, v in (c.personality_traits or {}).items())
        insp_personality.set_text(f"Personality: {traits}")
        rels = db.query(CitizenRelationship).filter(
            (CitizenRelationship.citizen_a_id == c.id) | (CitizenRelationship.citizen_b_id == c.id)
        ).limit(5).all()
        rel_txt = ", ".join(f"{r.relationship_type.title()} (Trust {int(r.trust*100)}%)" for r in rels) or "No connections yet"
        insp_rels.set_text(f"Relationship Network: {rel_txt}")
        mems = (c.memory or [])[-3:]
        mem_txt = " | ".join(f"[T{m['tick']}] {m['event']}" for m in mems) or "No memories yet"
        insp_memory.set_text(f"Recent Memory & Decision History: {mem_txt}")

    def on_citizen_click(e):
        row = e.args[1]
        selected_citizen_id["value"] = row["id"]
        db = SessionLocal()
        try:
            refresh_inspector(db)

            res_score_val.set_text(f"{stats.get('resilience_score', 90.0)}%")
            evs = db.query(WorldEvent).order_by(WorldEvent.id.desc()).limit(20).all()
            events_table.rows = [
                {
                    "id": ev.id,
                    "tick": f"#{ev.tick}",
                    "event_type": ev.event_type,
                    "severity": f"{int(ev.severity * 100)}%",
                    "status": "ACTIVE" if ev.is_active else "RECOVERED",
                    "recovery_progress": f"{ev.recovery_progress:.0f}%",
                    "damage_cost": f"${ev.damage_cost:,.0f}",
                    "government_response": ev.government_response,
                }
                for ev in evs
            ]

            if citizens:
                fits = np.array([c.fitness_score for c in citizens])
                wlths = np.array([c.money for c in citizens])
                stat_label.set_text(
                    f"Statistical Analysis | Fitness Mean: {fits.mean():.4f} (SD: {fits.std():.4f}, Min: {fits.min():.4f}, Max: {fits.max():.4f}) | "
                    f"Wealth Mean: ${wlths.mean():,.2f} (SD: ${wlths.std():,.2f})"
                )
            if citizens:
                sc_id = selected_citizen_id["value"] or citizens[0].id
                sc_obj = next((x for x in citizens if x.id == sc_id), citizens[0])
                side_name.set_text(f"{sc_obj.name} ({sc_obj.occupation})")
                side_stats.set_text(f"Energy {sc_obj.energy:.0f}% • Health {sc_obj.health:.0f}% • Happy {sc_obj.happiness:.0f}% • ${sc_obj.money:,.0f}")
                side_reason.set_text(f"AI Reasoning: {sc_obj.decision_reasoning}")
                side_meta.set_text(f"Goal: {', '.join(sc_obj.goals or ['Optimize well-being'])} | Fitness: {sc_obj.fitness_score:.4f}")

            exps = db.query(ExperimentRun).order_by(ExperimentRun.id.desc()).limit(20).all()
            exp_table.rows = [
                {
                    "id": e.id,
                    "name": e.name,
                    "preset": e.preset,
                    "algorithm": e.algorithm,
                    "ticks_run": e.ticks_run,
                    "avg_fitness": f"{e.avg_fitness:.4f}",
                    "avg_happiness": f"{e.avg_happiness:.1f}%",
                    "gdp": f"${e.gdp:,.2f}",
                }
                for e in exps
            ]

            safety_val.set_text(f"{stats.get('safety_index', 90.0)}%")
            prison_val.set_text(str(sum(1 for c in citizens if c.in_prison_ticks > 0)))
            crimes = db.query(CrimeIncident).order_by(CrimeIncident.id.desc()).limit(25).all()
            cases_val.set_text(str(sum(1 for cr in crimes if cr.status in {"reported", "investigating", "court"})))
            crime_table.rows = [
                {
                    "id": cr.id,
                    "tick": f"#{cr.tick}",
                    "crime_type": cr.crime_type,
                    "status": cr.status.upper(),
                    "sentence_ticks": f"{cr.sentence_ticks} ticks" if cr.sentence_ticks else "-",
                    "predicted_risk": f"{int(cr.predicted_risk * 100)}%",
                }
                for cr in crimes
            ]

            env = db.query(EnvironmentState).first()
            if env:
                env_weather_val.set_text(f"{env.season} • {env.weather} ({env.temperature_c}°C)")
                env_poll_val.set_text(f"{env.air_pollution:.1f} AQI / {env.water_availability:.0f}% H2O")
                env_power_val.set_text(f"{env.electricity_usage_mw:.0f} MW ({env.renewable_share:.0f}% Ren)")
            owners = sum(1 for c in citizens if c.owns_home)
            housing_own_val.set_text(f"{owners}/{len(citizens)} Owners")

            pol = db.query(PoliticalState).first()
            if pol:
                pol_party_val.set_text(f"{pol.mayor_name} ({pol.ruling_party})")
                pol_app_val.set_text(f"{pol.public_approval:.1f}% (Next: #{pol.next_election_tick})")
                pol_debate_val.set_text(pol.debate_topic)

            stocks = db.query(StockAsset).all()
            stock_table.rows = [
                {
                    "symbol": s.symbol,
                    "company_name": s.company_name,
                    "price": f"${s.price:,.2f}",
                    "change_pct": f"{s.change_pct:+.2f}%",
                    "market_regime": s.market_regime,
                }
                for s in stocks
            ]

            avg_hlth = round(sum(c.health for c in citizens) / (len(citizens) or 1), 1)
            da_pop.set_text(f"{stats['population']} Citizens • {avg_hlth}% Health")
            da_econ.set_text(f"GDP ${stats['gdp']:,.0f} • Inf {stats['inflation_rate']}%")
            da_crime.set_text(f"Safety {stats.get('safety_index', 90.0)}% • {len(crimes)} Incidents")
            da_trans.set_text(f"A* Road Graph • {len(TRAFFIC_SIGNALS)} Signals")
            if env:
                da_energy.set_text(f"{env.electricity_usage_mw:.0f} MW • {env.air_pollution:.1f} AQI")
            if pol:
                da_gov.set_text(f"{owners} Owners • {pol.public_approval:.0f}% Approval")

            # Sync primary AetherMind City into leaderboard
            primary = db.query(CityInstance).filter(CityInstance.name == "AetherMind Prime").first()
            p_score = round(0.4 * stats["avg_happiness"] + 0.3 * stats.get("resilience_score", 85.0) + 0.3 * stats.get("safety_index", 90.0), 1)
            if not primary:
                primary = CityInstance(
                    name="AetherMind Prime",
                    population=stats["population"],
                    gdp=stats["gdp"],
                    happiness=stats["avg_happiness"],
                    resilience_score=stats.get("resilience_score", 85.0),
                    safety_index=stats.get("safety_index", 90.0),
                    overall_score=p_score,
                )
                db.add(primary)
            else:
                primary.population = stats["population"]
                primary.gdp = stats["gdp"]
                primary.happiness = stats["avg_happiness"]
                primary.overall_score = p_score
            db.commit()

            cities_lb = db.query(CityInstance).order_by(CityInstance.overall_score.desc()).all()
            multi_table.rows = [
                {
                    "rank": f"#{idx + 1}",
                    "name": ci.name,
                    "population": ci.population,
                    "gdp": f"${ci.gdp:,.2f}",
                    "happiness": f"{ci.happiness:.1f}%",
                    "overall_score": f"{ci.overall_score:.1f}",
                }
                for idx, ci in enumerate(cities_lb)
            ]
        finally:
            db.close()
        inspector_dialog.open()

    citizen_table.on("rowClick", on_citizen_click)

    with ui.dialog() as xai_dialog, ui.card().classes("w-full max-w-xl bg-slate-900 border border-blue-500/30 p-6 text-slate-100"):
        with ui.row().classes("w-full items-center justify-between"):
            xai_title = ui.label("Explainable AI").classes("text-lg font-bold text-white")
            ui.button("Close", on_click=xai_dialog.close).props("flat color=blue")
        xai_goal = ui.label("").classes("text-xs text-blue-300 mt-2")
        xai_reason = ui.label("").classes("text-sm text-white bg-blue-950/40 border border-blue-500/30 p-3 rounded-xl mt-2")
        xai_pred = ui.label("").classes("text-xs text-cyan-300 mt-2")

    def on_biz_click(e):
        row = e.args[1]
        xai_title.set_text(f"Building XAI: {row['name']} ({row['building_type']})")
        xai_goal.set_text(f"Goal: Maintain operational capacity ({row['occupancy']}) & financial solvency | Algorithm: Market + PSO")
        xai_reason.set_text(f"Why this state: Balance is {row['balance']} with revenue {row['revenue']}. Status is {row['status']}.")
        xai_pred.set_text("Prediction: Will expand capacity if revenue exceeds expenses by 25%, or request bailout if insolvent.")
        xai_dialog.open()

    def on_gov_click(e):
        row = e.args[1]
        xai_title.set_text(f"Policy XAI: {row['domain']} (Tick {row['tick']})")
        xai_goal.set_text(f"Goal: {row['policy_action']} | Confidence: {row['confidence']} | Measured Success: {row['success_score']}")
        xai_reason.set_text(f"Human-Language Reasoning: {row['reasoning']}")
        xai_pred.set_text(f"Predicted Impact: {row['impact_delta']} improvement in {row['domain']} stability.")
        xai_dialog.open()

    biz_table.on("rowClick", on_biz_click)
    gov_table.on("rowClick", on_gov_click)

    def tick_ui():
        db = SessionLocal()
        try:
            stats = step_simulation(db)
            if not stats:
                return
            time_label.set_text(
                f"Day {stats['sim_day']} • {stats['sim_hour']:02d}:00 • Tick #{stats['tick']} • Speed {stats['speed']}x • {'RUNNING' if stats['is_running'] else 'PAUSED'}"
            )
            pop_val.set_text(str(stats["population"]))
            happy_val.set_text(f"{stats['avg_happiness']}%")
            wealth_val.set_text(f"${stats['avg_wealth']:,.2f}")
            gdp_val.set_text(f"${stats['gdp']:,.2f}")
            gov_val.set_text(f"${stats['government_budget']:,.0f}")
            inf_val.set_text(f"{stats['inflation_rate']}% / {stats['unemployment_rate']}%")
            prop_val.set_text(f"${stats['avg_property_value']:,.0f}")
            sav_val.set_text(f"${stats['total_savings']:,.0f} / ${stats['total_loans']:,.0f}")

            citizens = db.query(Citizen).order_by(Citizen.id.asc()).limit(100).all()
            citizen_table.rows = [
                {
                    "id": c.id,
                    "name": c.name,
                    "occupation": c.occupation,
                    "current_state": c.current_state,
                    "energy": f"{c.energy:.0f}%",
                    "happiness": f"{c.happiness:.0f}%",
                    "money": f"${c.money:,.2f}",
                    "decision_reasoning": c.decision_reasoning,
                }
                for c in citizens
            ]

            buildings = db.query(Building).order_by(Building.id.asc()).all()
            biz_table.rows = [
                {
                    "id": b.id,
                    "name": b.name,
                    "building_type": b.building_type,
                    "occupancy": f"{b.occupancy}/{b.capacity}",
                    "status": b.status,
                    "balance": f"${b.balance:,.2f}",
                    "revenue": f"${b.revenue:,.2f}",
                    "is_bankrupt": "YES" if b.is_bankrupt else "No",
                }
                for b in buildings
            ]

            # Isometric 3D Cyber-City Map
            w_iso, h_iso = 760, 440
            def to_iso(gx: float, gy: float):
                return (gx - gy) * 18.0 + 380.0, (gx + gy) * 9.0 + 40.0

            svg_parts = [
                f'<svg style="width:100%;max-width:{w_iso}px;height:auto;" viewBox="0 0 {w_iso} {h_iso}" class="rounded-2xl bg-gradient-to-b from-slate-950 via-blue-950/30 to-slate-950">'
            ]
            # Isometric grid & arterial roads
            for r in range(20):
                x1, y1 = to_iso(0, r)
                x2, y2 = to_iso(19, r)
                col_line = "#0ea5e9" if r in ROAD_ROWS else "#1e293b"
                op = "0.45" if r in ROAD_ROWS else "0.35"
                sw = "6" if r in ROAD_ROWS else "1"
                svg_parts.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{col_line}" stroke-opacity="{op}" stroke-width="{sw}" />')
            for col in range(20):
                x1, y1 = to_iso(col, 0)
                x2, y2 = to_iso(col, 19)
                col_line = "#0ea5e9" if col in ROAD_COLS else "#1e293b"
                op = "0.45" if col in ROAD_COLS else "0.35"
                sw = "6" if col in ROAD_COLS else "1"
                svg_parts.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{col_line}" stroke-opacity="{op}" stroke-width="{sw}" />')

            # Traffic signals
            for r, col in TRAFFIC_SIGNALS:
                sx, sy = to_iso(col, r)
                sig = get_signal_state(stats["tick"], col, r)
                scol = "#10b981" if sig == "GREEN_NS" else "#f59e0b"
                svg_parts.append(f'<circle cx="{sx}" cy="{sy}" r="3.5" fill="{scol}" />')

            # 3D Isometric extruded buildings
            for b in sorted(buildings, key=lambda item: item.x + item.y):
                bx, by = to_iso(b.x, b.y)
                bh = 16 if b.building_type in {"office", "apartment", "bank", "hospital", "university"} else 10
                # Top face
                svg_parts.append(
                    f'<polygon points="{bx},{by-bh-7} {bx+12},{by-bh} {bx},{by-bh+7} {bx-12},{by-bh}" '
                    f'fill="#38bdf8" fill-opacity="0.85" stroke="#bae6fd" stroke-width="0.8">'
                    f'<title>{b.name} ({b.building_type}) - Occupancy: {b.occupancy}/{b.capacity}</title></polygon>'
                )
                # Left face
                svg_parts.append(
                    f'<polygon points="{bx-12},{by-bh} {bx},{by-bh+7} {bx},{by+7} {bx-12},{by}" '
                    f'fill="#1d4ed8" fill-opacity="0.85" />'
                )
                # Right face
                svg_parts.append(
                    f'<polygon points="{bx+12},{by-bh} {bx},{by-bh+7} {bx},{by+7} {bx+12},{by}" '
                    f'fill="#0f172a" fill-opacity="0.9" stroke="#1e40af" stroke-width="0.5" />'
                )

            # Moving AI Citizens
            for c in citizens:
                cx, cy = to_iso(c.current_x, c.current_y)
                svg_parts.append(
                    f'<circle cx="{cx}" cy="{cy-4}" r="3" fill="#22d3ee" stroke="#ffffff" stroke-width="0.6">'
                    f'<title>{c.name} ({c.current_state})</title></circle>'
                )
            svg_parts.append("</svg>")
            map_svg.set_content("".join(svg_parts))

            rels = db.query(CitizenRelationship).all()
            rel_total_val.set_text(str(len(rels)))
            avg_t = round(sum(r.trust for r in rels) / (len(rels) or 1) * 100, 1)
            rel_trust_val.set_text(f"{avg_t}%")
            rel_family_val.set_text(str(sum(1 for r in rels if r.relationship_type == "family")))
            rel_rival_val.set_text(str(sum(1 for r in rels if r.relationship_type == "rival")))

            # Render circular social network graph for top 30 citizens
            sub_citizens = citizens[:30]
            pos = {}
            n_sub = len(sub_citizens) or 1
            for idx, sc in enumerate(sub_citizens):
                ang = (2 * math.pi * idx) / n_sub
                pos[sc.id] = (260 + 200 * math.cos(ang), 260 + 200 * math.sin(ang), sc.name)

            soc_parts = ['<svg style="width:100%;max-width:520px;height:auto;" viewBox="0 0 520 520" class="rounded-2xl bg-slate-950/80">']
            for r in rels:
                if r.citizen_a_id in pos and r.citizen_b_id in pos:
                    x1, y1, _ = pos[r.citizen_a_id]
                    x2, y2, _ = pos[r.citizen_b_id]
                    col_edge = "#10b981" if r.relationship_type == "family" else ("#ef4444" if r.relationship_type == "rival" else "#3b82f6")
                    soc_parts.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{col_edge}" stroke-opacity="0.55" stroke-width="1.5" />')
            for cid, (nx, ny, cname) in pos.items():
                soc_parts.append(f'<circle cx="{nx:.1f}" cy="{ny:.1f}" r="5" fill="#38bdf8"><title>{cname}</title></circle>')
            soc_parts.append("</svg>")
            social_svg.set_content("".join(soc_parts))

            ci_gen_val.set_text(f"Gen #{stats['generation']}")
            ci_avg_fit_val.set_text(f"{stats['avg_fitness']:.4f}")
            ci_best_fit_val.set_text(f"{stats['best_fitness']:.4f}")
            ci_pso_val.set_text(f"{stats['pso_cost']:.5f}")

            f_hist = stats.get("fitness_history", [])
            p_hist = stats.get("pso_history", [])
            w, h = 640, 220
            ci_parts = [f'<svg style="width:100%;max-width:{w}px;height:auto;" viewBox="0 0 {w} {h}" class="rounded-2xl bg-slate-950/80">']
            if len(f_hist) > 1:
                pts = " ".join(
                    f"{20 + i * ((w - 40) / max(1, len(f_hist) - 1)):.1f},{h - 20 - val * (h - 40):.1f}"
                    for i, val in enumerate(f_hist)
                )
                ci_parts.append(f'<polyline fill="none" stroke="#3b82f6" stroke-width="2.5" points="{pts}" />')
            if len(p_hist) > 1:
                max_p = max(p_hist) or 1.0
                pts_p = " ".join(
                    f"{20 + i * ((w - 40) / max(1, len(p_hist) - 1)):.1f},{h - 20 - (val / max_p) * (h - 40):.1f}"
                    for i, val in enumerate(p_hist)
                )
                ci_parts.append(f'<polyline fill="none" stroke="#10b981" stroke-width="2" stroke-dasharray="4 2" points="{pts_p}" />')
            ci_parts.append('<text x="20" y="18" fill="#60a5fa" font-size="11">Blue: GA Fitness Convergence | Green: PSO Cost</text>')
            ci_parts.append("</svg>")
            ci_svg.set_content("".join(ci_parts))

            policies = db.query(GovernorPolicy).order_by(GovernorPolicy.id.desc()).limit(25).all()
            gov_table.rows = [
                {
                    "id": p.id,
                    "tick": f"#{p.tick}",
                    "domain": p.domain,
                    "prediction": p.prediction,
                    "policy_action": p.policy_action,
                    "confidence": f"{p.confidence * 100:.0f}%",
                    "success_score": f"{p.success_score:.1f}%",
                    "impact_delta": f"+{p.impact_delta:.1f}%",
                    "status": p.status.upper(),
                    "reasoning": p.reasoning,
                }
                for p in policies
            ]
            refresh_inspector(db)

            res_score_val.set_text(f"{stats.get('resilience_score', 90.0)}%")
            evs = db.query(WorldEvent).order_by(WorldEvent.id.desc()).limit(20).all()
            events_table.rows = [
                {
                    "id": ev.id,
                    "tick": f"#{ev.tick}",
                    "event_type": ev.event_type,
                    "severity": f"{int(ev.severity * 100)}%",
                    "status": "ACTIVE" if ev.is_active else "RECOVERED",
                    "recovery_progress": f"{ev.recovery_progress:.0f}%",
                    "damage_cost": f"${ev.damage_cost:,.0f}",
                    "government_response": ev.government_response,
                }
                for ev in evs
            ]

            if citizens:
                fits = np.array([c.fitness_score for c in citizens])
                wlths = np.array([c.money for c in citizens])
                stat_label.set_text(
                    f"Statistical Analysis | Fitness Mean: {fits.mean():.4f} (SD: {fits.std():.4f}, Min: {fits.min():.4f}, Max: {fits.max():.4f}) | "
                    f"Wealth Mean: ${wlths.mean():,.2f} (SD: ${wlths.std():,.2f})"
                )
            if citizens:
                sc_id = selected_citizen_id["value"] or citizens[0].id
                sc_obj = next((x for x in citizens if x.id == sc_id), citizens[0])
                side_name.set_text(f"{sc_obj.name} ({sc_obj.occupation})")
                side_stats.set_text(f"Energy {sc_obj.energy:.0f}% • Health {sc_obj.health:.0f}% • Happy {sc_obj.happiness:.0f}% • ${sc_obj.money:,.0f}")
                side_reason.set_text(f"AI Reasoning: {sc_obj.decision_reasoning}")
                side_meta.set_text(f"Goal: {', '.join(sc_obj.goals or ['Optimize well-being'])} | Fitness: {sc_obj.fitness_score:.4f}")

            exps = db.query(ExperimentRun).order_by(ExperimentRun.id.desc()).limit(20).all()
            exp_table.rows = [
                {
                    "id": e.id,
                    "name": e.name,
                    "preset": e.preset,
                    "algorithm": e.algorithm,
                    "ticks_run": e.ticks_run,
                    "avg_fitness": f"{e.avg_fitness:.4f}",
                    "avg_happiness": f"{e.avg_happiness:.1f}%",
                    "gdp": f"${e.gdp:,.2f}",
                }
                for e in exps
            ]

            safety_val.set_text(f"{stats.get('safety_index', 90.0)}%")
            prison_val.set_text(str(sum(1 for c in citizens if c.in_prison_ticks > 0)))
            crimes = db.query(CrimeIncident).order_by(CrimeIncident.id.desc()).limit(25).all()
            cases_val.set_text(str(sum(1 for cr in crimes if cr.status in {"reported", "investigating", "court"})))
            crime_table.rows = [
                {
                    "id": cr.id,
                    "tick": f"#{cr.tick}",
                    "crime_type": cr.crime_type,
                    "status": cr.status.upper(),
                    "sentence_ticks": f"{cr.sentence_ticks} ticks" if cr.sentence_ticks else "-",
                    "predicted_risk": f"{int(cr.predicted_risk * 100)}%",
                }
                for cr in crimes
            ]

            env = db.query(EnvironmentState).first()
            if env:
                env_weather_val.set_text(f"{env.season} • {env.weather} ({env.temperature_c}°C)")
                env_poll_val.set_text(f"{env.air_pollution:.1f} AQI / {env.water_availability:.0f}% H2O")
                env_power_val.set_text(f"{env.electricity_usage_mw:.0f} MW ({env.renewable_share:.0f}% Ren)")
            owners = sum(1 for c in citizens if c.owns_home)
            housing_own_val.set_text(f"{owners}/{len(citizens)} Owners")

            pol = db.query(PoliticalState).first()
            if pol:
                pol_party_val.set_text(f"{pol.mayor_name} ({pol.ruling_party})")
                pol_app_val.set_text(f"{pol.public_approval:.1f}% (Next: #{pol.next_election_tick})")
                pol_debate_val.set_text(pol.debate_topic)

            stocks = db.query(StockAsset).all()
            stock_table.rows = [
                {
                    "symbol": s.symbol,
                    "company_name": s.company_name,
                    "price": f"${s.price:,.2f}",
                    "change_pct": f"{s.change_pct:+.2f}%",
                    "market_regime": s.market_regime,
                }
                for s in stocks
            ]

            avg_hlth = round(sum(c.health for c in citizens) / (len(citizens) or 1), 1)
            da_pop.set_text(f"{stats['population']} Citizens • {avg_hlth}% Health")
            da_econ.set_text(f"GDP ${stats['gdp']:,.0f} • Inf {stats['inflation_rate']}%")
            da_crime.set_text(f"Safety {stats.get('safety_index', 90.0)}% • {len(crimes)} Incidents")
            da_trans.set_text(f"A* Road Graph • {len(TRAFFIC_SIGNALS)} Signals")
            if env:
                da_energy.set_text(f"{env.electricity_usage_mw:.0f} MW • {env.air_pollution:.1f} AQI")
            if pol:
                da_gov.set_text(f"{owners} Owners • {pol.public_approval:.0f}% Approval")

            # Sync primary AetherMind City into leaderboard
            primary = db.query(CityInstance).filter(CityInstance.name == "AetherMind Prime").first()
            p_score = round(0.4 * stats["avg_happiness"] + 0.3 * stats.get("resilience_score", 85.0) + 0.3 * stats.get("safety_index", 90.0), 1)
            if not primary:
                primary = CityInstance(
                    name="AetherMind Prime",
                    population=stats["population"],
                    gdp=stats["gdp"],
                    happiness=stats["avg_happiness"],
                    resilience_score=stats.get("resilience_score", 85.0),
                    safety_index=stats.get("safety_index", 90.0),
                    overall_score=p_score,
                )
                db.add(primary)
            else:
                primary.population = stats["population"]
                primary.gdp = stats["gdp"]
                primary.happiness = stats["avg_happiness"]
                primary.overall_score = p_score
            db.commit()

            cities_lb = db.query(CityInstance).order_by(CityInstance.overall_score.desc()).all()
            multi_table.rows = [
                {
                    "rank": f"#{idx + 1}",
                    "name": ci.name,
                    "population": ci.population,
                    "gdp": f"${ci.gdp:,.2f}",
                    "happiness": f"{ci.happiness:.1f}%",
                    "overall_score": f"{ci.overall_score:.1f}",
                }
                for idx, ci in enumerate(cities_lb)
            ]
        finally:
            db.close()

    ui.timer(1.0, tick_ui)


if __name__ in {"__main__", "__mp_main__"}:
    ui.run(host="0.0.0.0", port=8080, title=settings.PROJECT_NAME, favicon="aethermind/static/logo.jpg", reload=False)
