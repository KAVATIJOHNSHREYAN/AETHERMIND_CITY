# AetherMind City

> **"The World's First Computational Intelligence Digital City"**

An enterprise-grade, single-application Python platform powered by **NiceGUI**, **FastAPI**, **PostgreSQL**, **Redis**, **SQLAlchemy**, **DEAP**, **PySwarms**, and **NumPy**.

## Quick Start (Zero Manual Configuration)

```bash
docker compose up --build
```

- **AetherMind City UI:** http://localhost:8080
- **Swagger / OpenAPI Docs:** http://localhost:8080/docs
- **Health Endpoint:** http://localhost:8080/api/health
- **Dataset Exports:** `/api/export/citizens.csv` | `/api/export/citizens.json`

## Core Capabilities
- **100 Autonomous AI Citizens** with UUID, Personality, Skills, Goals, Memory, and Explainable AI Inspector.
- **Computational Intelligence Engine:** Fuzzy Logic, DEAP Genetic Algorithms, and PySwarms Particle Swarm Optimization.
- **Full City Infrastructure & A\* Pathfinding:** 16 building types, arterial roads, traffic signals, and live occupancy.
- **Realistic Economy:** Taxes, government budget, GDP, inflation, unemployment, savings, investments, loans, and business lifecycle.
- **Social Simulation:** Friendships, families, trust dynamics, conflicts, and real-time social network graph.
- **Autonomous AI Governor & Dynamic World Events:** Predictive policy-making, disaster response, and City Resilience Score.
- **Research Lab:** Simulation presets, algorithm benchmarking, statistical analysis, and CSV/JSON exports.

## Running Tests

```bash
pytest -v
```

## Documentation
- [Architecture Documentation](docs/ARCHITECTURE.md)
- [Developer Documentation](docs/DEVELOPER.md)
