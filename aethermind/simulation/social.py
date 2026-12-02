import random
from typing import Dict, List
from sqlalchemy.orm import Session

from aethermind.models.entities import Citizen, CitizenRelationship


def step_social_simulation(db: Session, citizens: List[Citizen], tick: int) -> None:
    """
    Simulates social interactions among co-located citizens:
    making friends, forming families, building/losing trust, helping,
    competing, collaborating, and storing long-term memories.
    """
    if len(citizens) < 2:
        return

    # Group citizens by grid cell
    by_loc: Dict[tuple, List[Citizen]] = {}
    for c in citizens:
        key = (int(round(c.current_x)), int(round(c.current_y)))
        by_loc.setdefault(key, []).append(c)

    # Sample up to 6 active interactions per tick for performance
    interactions = 0
    for group in by_loc.values():
        if len(group) < 2 or interactions >= 6:
            continue
        a, b = random.sample(group, 2)
        interactions += 1

        rel = (
            db.query(CitizenRelationship)
            .filter(
                ((CitizenRelationship.citizen_a_id == a.id) & (CitizenRelationship.citizen_b_id == b.id))
                | ((CitizenRelationship.citizen_a_id == b.id) & (CitizenRelationship.citizen_b_id == a.id))
            )
            .first()
        )

        if not rel:
            rel = CitizenRelationship(
                citizen_a_id=a.id,
                citizen_b_id=b.id,
                relationship_type="colleague" if a.workplace_id == b.workplace_id else "friend",
                trust=0.55,
                affinity=0.5,
                last_interaction_tick=tick,
            )
            db.add(rel)
            event_desc = f"Met {b.name} and formed a new connection"
        else:
            rel.last_interaction_tick = tick
            roll = random.random()
            if roll < 0.65:
                # Positive collaboration / helping
                rel.trust = min(1.0, round(rel.trust + 0.05, 2))
                rel.affinity = min(1.0, round(rel.affinity + 0.06, 2))
                a.happiness = min(100.0, round(a.happiness + 1.5, 1))
                b.happiness = min(100.0, round(b.happiness + 1.5, 1))
                if rel.trust > 0.85 and rel.relationship_type == "friend" and random.random() < 0.2:
                    rel.relationship_type = "family"
                    event_desc = f"Formed a family bond with {b.name}"
                else:
                    event_desc = f"Collaborated & built trust with {b.name}"
            else:
                # Competition / conflict
                rel.trust = max(0.0, round(rel.trust - 0.08, 2))
                rel.affinity = max(-1.0, round(rel.affinity - 0.08, 2))
                a.happiness = max(0.0, round(a.happiness - 1.5, 1))
                if rel.trust < 0.25:
                    rel.relationship_type = "rival"
                event_desc = f"Had a disagreement with {b.name}"

        # Store long-term memory (keep last 15)
        mem = list(a.memory or [])
        mem.append({"tick": tick, "event": event_desc, "impact": round(rel.affinity, 2)})
        a.memory = mem[-15:]
