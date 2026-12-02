import random
from typing import Dict, List
from sqlalchemy.orm import Session

from aethermind.models.entities import Citizen, CityState, CrimeIncident


def step_crime_system(db: Session, city: CityState, citizens: List[Citizen]) -> Dict[str, float]:
    # Decrement prison sentences
    in_prison = 0
    for c in citizens:
        if c.in_prison_ticks > 0:
            c.in_prison_ticks -= 1
            c.current_state = "imprisoned"
            in_prison += 1

    # Advance active police/court workflows
    open_cases = db.query(CrimeIncident).filter(
        CrimeIncident.status.in_(["reported", "investigating", "court"])
    ).all()

    citizen_map = {c.id: c for c in citizens}
    for case in open_cases:
        if case.status == "reported":
            case.status = "investigating"
        elif case.status == "investigating":
            case.status = "court"
        elif case.status == "court":
            perp = citizen_map.get(case.perpetrator_id)
            if random.random() < 0.8:
                case.status = "convicted"
                case.sentence_ticks = 6 if case.crime_type == "Theft" else 10
                if perp:
                    perp.in_prison_ticks = case.sentence_ticks
            else:
                case.status = "acquitted"

    # Predict crime risk & occasionally trigger an incident
    free_citizens = [c for c in citizens if c.in_prison_ticks == 0]
    avg_money = sum(c.money for c in free_citizens) / (len(free_citizens) or 1)
    predicted_risk = round(min(0.95, max(0.05, 0.15 + (city.unemployment_rate / 100.0) - (avg_money / 20000.0))), 2)

    if len(free_citizens) >= 2 and random.random() < predicted_risk * 0.45:
        perp = max(free_citizens, key=lambda x: x.criminal_tendency + (0.3 if x.money < 200 else 0.0) + random.random() * 0.4)
        victim = random.choice([c for c in free_citizens if c.id != perp.id])
        ctype = "Theft" if random.random() < 0.7 else "Assault"
        if ctype == "Theft":
            stolen = min(victim.money, round(random.uniform(30.0, 120.0), 2))
            victim.money = round(victim.money - stolen, 2)
            perp.money = round(perp.money + stolen, 2)
            victim.happiness = max(0.0, round(victim.happiness - 8.0, 1))
        else:
            victim.health = max(10.0, round(victim.health - 12.0, 1))
            victim.happiness = max(0.0, round(victim.happiness - 10.0, 1))

        db.add(CrimeIncident(
            tick=city.tick,
            crime_type=ctype,
            perpetrator_id=perp.id,
            victim_id=victim.id,
            status="reported",
            predicted_risk=predicted_risk,
        ))

    safety_index = round(max(0.0, min(100.0, 100.0 - predicted_risk * 40.0 - len(open_cases) * 2.5)), 1)
    return {
        "safety_index": safety_index,
        "open_cases": len(open_cases),
        "in_prison": in_prison,
        "predicted_risk": round(predicted_risk * 100.0, 1),
    }
