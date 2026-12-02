# AetherMind City — Architecture Documentation

## Unified Python Architecture
AetherMind City runs as a single integrated Python 3.12+ application using **NiceGUI** (built on **FastAPI** and **Uvicorn**), backed by **PostgreSQL 16** and **Redis 7**.

- `aethermind/core/`: Configuration (`pydantic-settings`), SQLAlchemy engine/session, and Redis client.
- `aethermind/models/`: ORM entities (`CityState`, `Building`, `Citizen`, `Transaction`, `CitizenRelationship`, `GovernorPolicy`, `WorldEvent`, `ExperimentRun`).
- `aethermind/ci/`: Computational Intelligence solvers (`FuzzyDecisionController`, `GeneticEvolutionEngine`, `SwarmOptimizer`, `AutonomousAIGovernor`).
- `aethermind/simulation/`: Continuous simulation loop (`engine.py`), A\* road pathfinding (`pathfinding.py`), social dynamics (`social.py`), and world events (`events.py`).
- `aethermind/main.py`: NiceGUI reactive UI, FastAPI REST/export endpoints, and 1Hz simulation timer.
