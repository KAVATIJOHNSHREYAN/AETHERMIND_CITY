# AetherMind City

An enterprise-grade, single-application Python platform powered by **NiceGUI**, **FastAPI**, **PostgreSQL**, **Redis**, **SQLAlchemy**, **DEAP**, **PySwarms**, and **NumPy**.

## Live Deployment
- **Live App:** https://aethermind-city.onrender.com
- **Swagger / OpenAPI Docs:** https://aethermind-city.onrender.com/docs
- **GitHub Repository:** https://github.com/KAVATIJOHNSHREYAN/AETHERMIND_CITY

## Quick Start (Docker)

```bash
docker compose up --build
```

- **Local UI:** http://localhost:8080
- **Swagger / OpenAPI Docs:** http://localhost:8080/docs
- **Health Endpoint:** http://localhost:8080/api/health
- **Dataset Exports:** `/api/export/citizens.csv` | `/api/export/citizens.json`

## Core Capabilities
- **100 Autonomous AI Citizens** with UUID, Personality, Skills, Goals, Memory, and Explainable AI Inspector.
- **3D Isometric Cyber-City Map & A\* Pathfinding:** 16 building types, arterial roads, traffic signals, and live occupancy.
- **Computational Intelligence Engine:** Fuzzy Logic, DEAP Genetic Algorithms, and PySwarms Particle Swarm Optimization.
- **Living Economy & Financial Market:** Taxes, government budget, GDP, inflation, unemployment, savings, loans, stocks, and business lifecycle.
- **Social Network, Crime & Law:** Friendships, families, trust dynamics, police investigations, courts, prison, and Safety Index.
- **Autonomous AI Governor & Disasters:** 9-domain predictive policy-making, 11 disaster types, and City Resilience Score.
- **Research Lab & Multiplayer Cities:** 8-algorithm benchmarking, statistical analysis, CSV/JSON exports, and live City Leaderboard.

## Running Tests

```bash
pytest -v
```

## Documentation
- [Architecture Documentation](docs/ARCHITECTURE.md)
- [Developer Documentation](docs/DEVELOPER.md)
- [Production Release Checklist](docs/RELEASE_CHECKLIST.md)
