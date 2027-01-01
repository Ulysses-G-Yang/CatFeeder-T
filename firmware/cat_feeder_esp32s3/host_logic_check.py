#!/usr/bin/env python3
"""Host-side checks for CatFeeder-T firmware logic (R1-R4). Not a hardware test."""
from math import floor

GRAMS_PER_POCKET = 2.5
STEPS_PER_REV = 4096
POCKET_COUNT = 6
JAM_REVERSE_STEPS = 227
JAM_MAX_RETRIES = 3
STEPPER_MIN_DELAY_US = 1800
STEPPER_MAX_DELAY_US = 1000
JAM_TIMEOUT_MS = 6000


def grams_to_pockets(g):
    n = int(floor(g / GRAMS_PER_POCKET + 0.5))
    return max(1, min(8, n))


def round_nearest_div(numerator, denominator):
    return (numerator + denominator // 2) // denominator


def steps_for_pocket(pocket_index):
    i = pocket_index % POCKET_COUNT
    nxt = round_nearest_div((i + 1) * STEPS_PER_REV, POCKET_COUNT)
    prv = round_nearest_div(i * STEPS_PER_REV, POCKET_COUNT)
    return nxt - prv


def steps_for_pockets(n, start_index=0):
    return sum(steps_for_pocket(start_index + i) for i in range(n))


def revolution_time_ms(steps=STEPS_PER_REV):
    total_us = 0
    ramp_n = 200
    for done in range(steps):
        remain = steps - done
        ramp = done if done < ramp_n else (remain if remain < ramp_n else ramp_n)
        us = STEPPER_MIN_DELAY_US - (STEPPER_MIN_DELAY_US - STEPPER_MAX_DELAY_US) * ramp // ramp_n
        total_us += us
    return total_us / 1000.0


def simulate_run(n, jam_at_steps, recover_after_reverses=None):
    """Simulate remaining-step retry. jam_at_steps is a set of forward-step counts
    at which a jam is reported if that attempt has not yet recovered.
    recover_after_reverses: jam clears after this many reverse attempts.
    """
    remaining = steps_for_pockets(n)
    jams = 0
    reverses = 0
    completed = 0
    events = []
    while remaining > 0:
        moved = 0
        jammed = False
        while moved < remaining:
            moved += 1
            completed += 1
            if jam_at_steps and completed in jam_at_steps:
                if recover_after_reverses is None or reverses < recover_after_reverses:
                    jammed = True
                    break
        remaining -= moved
        if not jammed:
            break
        events.append(("jam", remaining, jams + 1))
        jams += 1
        if jams > JAM_MAX_RETRIES:
            return "JAM", events, remaining
        remaining += JAM_REVERSE_STEPS
        reverses += 1
        events.append(("reverse_retry", remaining, reverses))
    return "OK", events, remaining


def main():
    fails = []

    def check(name, cond, detail=""):
        if cond:
            print(f"PASS  {name}")
        else:
            print(f"FAIL  {name}  {detail}")
            fails.append(name)

    check("R1 10g -> 4 pockets", grams_to_pockets(10.0) == 4, grams_to_pockets(10.0))
    check("R1 5g -> 2", grams_to_pockets(5.0) == 2)
    check("R1 8g -> 3", grams_to_pockets(8.0) == 3)
    check("R1 15g -> 6", grams_to_pockets(15.0) == 6)
    check("R1 20g -> 8", grams_to_pockets(20.0) == 8)
    check("R1 clamp low", grams_to_pockets(0.1) == 1)
    check("R1 clamp high", grams_to_pockets(100.0) == 8)

    seq = [steps_for_pocket(i) for i in range(6)]
    check("R2 six pockets", seq == [683, 682, 683, 683, 682, 683], seq)
    check("R2 six pockets sum 4096", sum(seq) == 4096, sum(seq))
    check("R2 8 pockets from 0", steps_for_pockets(8) == 4096 + 683 + 682)
    check("R2 wrap after 4 then 2", steps_for_pockets(4, 0) + steps_for_pockets(2, 4) == 4096)
    check("R2 two full turns", steps_for_pockets(6, 0) + steps_for_pockets(6, 6) == 2 * 4096)

    status, events, remaining = simulate_run(4, jam_at_steps={100}, recover_after_reverses=1)
    check("R3 jam then retry to success", status == "OK" and remaining == 0 and any(e[0] == "reverse_retry" for e in events), (status, events, remaining))
    status, events, remaining = simulate_run(4, jam_at_steps=set(range(50, 5000, 40)), recover_after_reverses=None)
    check("R3 persistent jam returns JAM", status == "JAM" and remaining > 0, (status, events[-3:], remaining))
    status, events, remaining = simulate_run(4, jam_at_steps=set(), recover_after_reverses=0)
    check("R3 clean run success", status == "OK" and remaining == 0 and events == [])

    rev_ms = revolution_time_ms()
    check("R4 one-rev estimate < jam timeout", rev_ms < JAM_TIMEOUT_MS, f"{rev_ms:.1f} ms vs {JAM_TIMEOUT_MS}")
    print(f"INFO  one revolution commanded step time ≈ {rev_ms:.1f} ms; JAM_TIMEOUT_MS = {JAM_TIMEOUT_MS}")

    if fails:
        print(f"{len(fails)} FAIL")
        return 1
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
