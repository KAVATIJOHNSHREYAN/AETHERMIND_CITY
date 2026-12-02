from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    PROJECT_NAME: str = "AetherMind City"
    TAGLINE: str = "The World's First Computational Intelligence Digital City"
    DATABASE_URL: str = "postgresql://aethermind:aethermind_secret@localhost:5432/aethermind_city"
    REDIS_URL: str = "redis://localhost:6379/0"
    SIMULATION_TICK_SECONDS: float = 1.0
    INITIAL_POPULATION: int = 100

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
