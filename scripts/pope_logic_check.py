"""Self-check simulation for the Pope character rules (current v0.1).

This is a rough model for internal consistency testing, not the game engine.
It tests the rules with simple assumptions about resident attendance and the
tavern's economy.
"""

from __future__ import annotations

import random
from dataclasses import dataclass


def clamp(value: float, low: float = 0, high: float = 100) -> float:
    return max(low, min(high, value))


@dataclass
class Pope:
    hp: float = 60
    energy: float = 70
    mood: float = 60
    reputation: float = 70
    wealth: float = 30
    belonging: float = 40
    food: float = 70
    sleep: float = 70
    comfort: float = 50
    pending_mood_penalty: float = 0
    alive: bool = True
    tavern_open: bool = True
    negative_wealth_days: int = 0
    death_day: int | None = None


@dataclass
class Resident:
    belonging: float = 40
    mood: float = 60
    last_gathering_day: int | None = None


@dataclass
class Scenario:
    name: str
    days: int = 30
    resident_attendees: int = 3
    total_residents: int = 10
    visitor_per_day: bool = False
    life_ritual_days: tuple[int, ...] = (7, 14, 21, 28)
    start_hp: float = 60
    start_rep: float = 70
    seed: int = 7
    use_reputation_pull: bool = False
    low_belonging_penalty: float = 8
    sing_mood_gain: float = 2
    wealth_feedback: bool = True


def attendees_for_day(
    scenario: Scenario,
    day: int,
    pope: Pope,
    residents: list[Resident],
    rng: random.Random,
) -> list[int]:
    if not pope.tavern_open:
        return []

    if scenario.use_reputation_pull:
        p_go = clamp(
            0.2
            + 0.4 * (pope.reputation / 100)
            + 0.3 * ((100 - 40) / 100)
            + (0.1 if day % 7 == 6 else 0),
            0,
            1,
        )
        return [i for i, _ in enumerate(residents) if rng.random() < p_go]

    return list(range(min(scenario.resident_attendees, len(residents))))


def run(scenario: Scenario) -> list[dict]:
    rng = random.Random(scenario.seed)
    p = Pope(hp=scenario.start_hp, reputation=scenario.start_rep)
    residents = [Resident() for _ in range(scenario.total_residents)]
    rows: list[dict] = []

    for day in range(1, scenario.days + 1):
        if not p.alive:
            break

        # --- day start ---
        if p.pending_mood_penalty:
            p.mood = clamp(p.mood - p.pending_mood_penalty, 0, 100)
            p.pending_mood_penalty = 0

        p.hp = clamp(p.hp - 0.7, 0, 100)
        if p.energy < 10:
            p.hp = clamp(p.hp - 1, 0, 100)
        if p.food < 20:
            p.hp = clamp(p.hp - 1, 0, 100)
        if p.sleep < 20:
            p.hp = clamp(p.hp - 1, 0, 100)
        if p.mood < 20:
            p.hp = clamp(p.hp - 1, 0, 100)

        if p.hp <= 0 or day == scenario.days:
            if day == scenario.days and p.hp > 0:
                p.hp = 0
            p.alive = False
            p.death_day = day
            rows.append(
                {
                    "day": day,
                    "event": "death",
                    "hp": p.hp,
                    "energy": p.energy,
                    "mood": p.mood,
                    "rep": p.reputation,
                    "wealth": p.wealth,
                    "belonging": p.belonging,
                    "food": p.food,
                    "sleep": p.sleep,
                    "comfort": p.comfort,
                    "N": 0,
                    "new_face": False,
                }
            )
            break

        is_saturday = day % 7 == 6
        attending = attendees_for_day(scenario, day, p, residents, rng)
        r = len(attending)
        tavern_open = p.tavern_open
        met_resident = r > 0

        # life ritual
        event = "life_ritual" if day in scenario.life_ritual_days else "normal"
        attended = None
        if day in scenario.life_ritual_days:
            if p.hp >= 50:
                attended = True
            else:
                p_attend = clamp(
                    0.2
                    + 0.4 * (p.hp / 100)
                    + 0.25 * (p.energy / 100)
                    + 0.15 * (p.mood / 100),
                    0.1,
                    0.95,
                )
                p_attend = clamp(p_attend + 0.1, 0.1, 0.95)
                attended = rng.random() < p_attend
            if attended:
                p.energy = clamp(p.energy - 10)
                p.mood = clamp(p.mood + 1)
            else:
                p.pending_mood_penalty = 20

        # needs (daily settlement)
        p.belonging = clamp(
            p.belonging
            - 10
            + (6 if tavern_open and r >= 1 else 0)
            + (2 if met_resident else 0)
            + (3 if scenario.visitor_per_day else 0)
        )
        p.food = clamp(p.food - 25 + 60)
        p.sleep = clamp(p.sleep - 20 + 40 + 15)
        p.comfort = clamp(
            p.comfort
            - 10
            + 10
            + (4 if tavern_open and p.wealth >= 0 else 0)
        )

        # energy (night sleep + nap - walk - tavern - ritual)
        energy_gain = 30 if p.sleep >= 50 else 15
        p.energy = clamp(
            p.energy
            + energy_gain
            + 10
            - 15
            - (20 if is_saturday and tavern_open else (10 if tavern_open else 0))
            - (10 if attended else 0)
        )

        # mood
        mood_delta = scenario.sing_mood_gain  # singing
        if tavern_open:
            if r == 0:
                mood_delta -= 2
            elif r < 3:
                mood_delta += 1
            else:
                mood_delta += 2
        if met_resident:
            mood_delta += 1
        if p.belonging < 20:
            mood_delta -= scenario.low_belonging_penalty
        if p.food < 20:
            mood_delta -= 2
        if p.sleep < 20:
            mood_delta -= 3
        if p.comfort < 20:
            mood_delta -= 2
        mood_delta += rng.randint(-2, 2)
        p.mood = clamp(p.mood + mood_delta)

        # reputation: N includes the Pope
        n = r
        new_face = False
        if tavern_open and n >= 3:
            new_face = any(
                residents[i].last_gathering_day is None
                or day - residents[i].last_gathering_day > 7
                for i in attending
            )
            base = 3 * min(1, 3 / n)
            factor = 1.0 if new_face else 0.5
            gain = round(base * factor) + (1 if is_saturday else 0)
            p.reputation = clamp(p.reputation + gain)
            for i in attending:
                residents[i].last_gathering_day = day

        # wealth
        income = r * (1.5 if is_saturday else 1.0) if tavern_open else 0
        p.wealth += income - (3 if tavern_open else 0)
        if p.wealth < 0:
            p.negative_wealth_days += 1
        else:
            p.negative_wealth_days = 0
        if scenario.wealth_feedback and p.negative_wealth_days >= 3:
            p.tavern_open = False

        rows.append(
            {
                "day": day,
                "event": event
                + ("" if attended is None else (":attended" if attended else ":missed"))
                + ("" if tavern_open else ":tavern_closed"),
                "hp": p.hp,
                "energy": p.energy,
                "mood": p.mood,
                "rep": p.reputation,
                "wealth": p.wealth,
                "belonging": p.belonging,
                "food": p.food,
                "sleep": p.sleep,
                "comfort": p.comfort,
                "N": r,
                "new_face": new_face,
            }
        )

    return rows


def show(scenario: Scenario) -> None:
    rows = run(scenario)
    print(f"\n=== {scenario.name} ===")
    print("day event                     HP  EN  MO  REP  WEA  BEL FOOD SLEEP COM  N NEW")
    for row in rows:
        if row["day"] in (1, 5, 10, 15, 20, 25, 30) or ":" in row["event"]:
            print(
                f"{row['day']:>3} {row['event']:<25} "
                f"{row['hp']:>5.1f} {row['energy']:>3.0f} {row['mood']:>3.0f} "
                f"{row['rep']:>4.0f} {row['wealth']:>4.0f} {row['belonging']:>4.0f} "
                f"{row['food']:>4.0f} {row['sleep']:>5.0f} {row['comfort']:>3.0f} "
                f"{row['N']:>3} {str(row['new_face'])[0]}"
            )


if __name__ == "__main__":
    show(Scenario("baseline: 3 residents, no visitor, low-belonging -8"))
    show(Scenario("baseline + daily visitor", visitor_per_day=True))
    show(Scenario("isolated: no residents", resident_attendees=0))
    show(Scenario("fragile: start HP 35", start_hp=35))
    show(
        Scenario(
            "social pull: 10 residents, reputation affects attendance",
            use_reputation_pull=True,
            visitor_per_day=False,
        )
    )
