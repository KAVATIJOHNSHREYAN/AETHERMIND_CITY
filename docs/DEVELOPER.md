# AetherMind City — Developer Documentation

## Local Development
1. Copy `.env.example` to `.env` if customizing credentials.
2. Start PostgreSQL, Redis, and the app:
   ```bash
   docker compose up --build
   ```
3. Access Swagger UI at `http://localhost:8080/docs`.

## Testing
Run unit, integration, and performance tests:
```bash
pytest -v
```
