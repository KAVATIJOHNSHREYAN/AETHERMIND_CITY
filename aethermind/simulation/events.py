import random
from typing import List
from sqlalchemy.orm import Session

from aethermind.models.entities import Building, Citizen, CityState, WorldEvent

EVENT_TYPES = [
    "Pandemic", "Earthquake", "Flood", "Economic Recession", "Power Failure",
    "Cyber Attack", "Fuel Crisis", "Food Shortage", "Heat Wave", "Storm", "Fire Emergency",
]


def trigger_world_event(db: Session, tick: int, event_type: str | None = None) -> WorldEvent:
    etype = event_type or random.choice(EVENT_TYPES)
    sev = round(random.uniform(0.35, 0.90), 2)
    dur = random.randint(8, 16)
    ev = WorldEvent(
        tick=tick,
        event_type=etype,
        severity=sev,
        duration_ticks=dur,
        remaining_ticks=dur,
        is_active=True,
        recovery_progress=0.0,
        damage_cost=round(sev * 25000.0, 2),
        government_response=f"Emergency {etype} Taskforce deployed",
    )
    db.add(ev)
    return ev


def step_world_events(
    db: Session, city: CityState, citizens: List[Citizen], buildings: List[Building]
) -> float:
    active = db.query(WorldEvent).filter(WorldEvent.is_active == True).all()  # noqa: E712

    if not active and city.tick > 5 and city.tick % 18 == 0:
        active = [trigger_world_event(db, city.tick)]

    for ev in active:
        ev.remaining_ticks -= 1
        ev.recovery_progress = round(
            min(100.0, ((ev.duration_ticks - ev.remaining_ticks) / max(1, ev.duration_ticks)) * 100.0), 1
        )
        # Citizens react independently
        for c in citizens:
            if ev.event_type in {"Pandemic", "Heat Wave"}:
                c.health = max(10.0, round(c.health - 1.5 * ev.severity, 1))
            elif ev.event_type in {"Economic Recession", "Food Shortage", "Fuel Crisis"}:
                c.happiness = max(10.0, round(c.happiness - 1.5 * ev.severity, 1))
            else:
                c.energy = max(10.0, round(c.energy - 1.5 * ev.severity, 1))
        # Businesses & Government react
        if city.government_budget > 5000.0:
            city.government_budget = round(city.government_budget - 1500.0 * ev.severity, 2)
        if ev.remaining_ticks <= 0:
            ev.is_active = False
            ev.recovery_progress = 100.0

    pop = len(citizens) or 1
    avg_h = sum(c.health for c in citizens) / pop
    avg_hap = sum(c.happiness for c in citizens) / pop
    resilience = round(min(100.0, max(0.0, 0.5 * avg_h + 0.5 * avg_hap - len(active) * 8.0)), 1)
    return resilience
