import time
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from aethermind.core.database import Base
from aethermind.models.entities import Citizen
from aethermind.simulation.engine import seed_city_if_empty, step_simulation


def test_simulation_integration_and_performance():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    try:
        seed_city_if_empty(db)
        assert db.query(Citizen).count() == 100

        start = time.perf_counter()
        stats = step_simulation(db)
        elapsed = time.perf_counter() - start

        assert stats["population"] == 100
        assert stats["tick"] == 1
        assert elapsed < 2.0
    finally:
        db.close()
