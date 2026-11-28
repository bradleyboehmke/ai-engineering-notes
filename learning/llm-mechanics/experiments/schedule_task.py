"""A sprint-scheduling task with an optimum proved by a solver.

Two parts:
  - check(text): pure Python. Parses a model's JSON schedule, lists every rule
    it breaks, and computes its real completion day. tiers_api.py uses this.
  - solve(): OR-Tools CP-SAT. Finds the minimum completion day and one optimal
    schedule. Run this file to (re)write schedule_solution.json:

        python schedule_task.py

Only solving needs OR-Tools (`pip install ortools`, experiment-only: not in
the repo's requirements.txt). Grading reads the saved optimum.

Rules, stated once here and used by the prompt, the solver, and the checker:
  - Days 1-14; day 1 is a Monday. Nobody works Saturday or Sunday.
  - Alex never works Tuesday or Thursday.
  - Blake and Casey never both work on the same day.
  - Nobody works more than 6 hours in a day (reviews count).
  - Each task has one owner and needs its stated whole hours, which may be
    split across any days.
  - A task may start only on a day after all its predecessors' last work day.
  - Drew reviews every task, his own included: 1 hour, on a day after the
    task's last work day.
  - Completion day = the last day with any work or review. Minimise it.
"""
import json
import re
from pathlib import Path

DEVS = ["Alex", "Blake", "Casey", "Drew"]
DAYS = range(1, 15)
WEEKDAY = {d: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][(d - 1) % 7] for d in DAYS}
CAP = 6
REVIEWER, REVIEW_HOURS = "Drew", 1

# task: (hours, predecessors)
TASKS = {
    "A": (12, []),
    "B": (10, ["A"]),
    "C": (18, []),
    "D": (8, ["B", "C"]),
    "E": (16, []),
    "F": (12, ["E"]),
    "G": (10, ["D", "F"]),
    "H": (14, ["C"]),
}
# Sized so the team's hours bind: task order alone allows day 11, the
# optimum is day 12. A plan that claims day 11 must break a rule.

SOLUTION = Path(__file__).with_name("schedule_solution.json")


def available(dev, day):
    if WEEKDAY[day] in ("Sat", "Sun"):
        return False
    return not (dev == "Alex" and WEEKDAY[day] in ("Tue", "Thu"))


def prompt():
    tasks = "\n".join(
        f"- Task {t}: {h} hours" + (f", after {' and '.join(p)}" if p else ", no predecessors")
        for t, (h, p) in TASKS.items())
    return (
        "Plan a two-week sprint (days 1 to 14; day 1 is a Monday) for four "
        "developers: Alex, Blake, Casey, and Drew.\n\nTasks:\n" + tasks + "\n\n"
        "Rules:\n"
        "- Nobody works Saturday or Sunday.\n"
        "- Alex never works Tuesday or Thursday.\n"
        "- Blake and Casey never both work on the same day.\n"
        "- Nobody works more than 6 hours in a day, reviews included.\n"
        "- Each task has exactly one owner and needs its stated hours, in whole "
        "hours, which may be split across any days.\n"
        "- A task may start only on a day after the last work day of every "
        "task it comes after.\n"
        "- Drew reviews every task, his own included: 1 hour, on a day after "
        "the task's last work day.\n"
        "- The completion day is the last day with any work or review.\n\n"
        "Minimise the completion day. Return only JSON in exactly this shape:\n"
        '{"assignments": {"A": "Name", ...}, '
        '"work": [{"day": 1, "developer": "Name", "task": "A", "hours": 6}, ...], '
        '"reviews": {"A": 3, ...}, "completion_day": N}')


# ---------------------------------------------------------------- checking --
def parse(text):
    """Pull the JSON object out of a reply (fences and prose tolerated)."""
    text = re.sub(r"```(?:json)?", "", text)
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        return None
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return None


def check(plan):
    """Return (violations, completion_day) for a parsed plan."""
    bad = []
    try:
        owner = plan["assignments"]
        work = plan["work"]
        reviews = plan["reviews"]
        claimed = plan["completion_day"]
    except (KeyError, TypeError):
        return ["missing keys"], None

    if set(owner) != set(TASKS) or not set(owner.values()) <= set(DEVS):
        bad.append("bad assignments")
    hours = {t: 0 for t in TASKS}
    days_on = {t: set() for t in TASKS}
    load = {}                                  # (dev, day) -> hours
    for w in work:
        try:
            d, dev, t, h = w["day"], w["developer"], w["task"], w["hours"]
        except (KeyError, TypeError):
            bad.append("bad work entry"); continue
        if t not in TASKS or dev not in DEVS or d not in DAYS or not isinstance(h, int) or h <= 0:
            bad.append(f"bad work entry {w}"); continue
        if owner.get(t) != dev:
            bad.append(f"{dev} works {t} but doesn't own it")
        if not available(dev, d):
            bad.append(f"{dev} works on day {d} ({WEEKDAY[d]})")
        hours[t] += h
        days_on[t].add(d)
        load[dev, d] = load.get((dev, d), 0) + h
    for t, (need, preds) in TASKS.items():
        if hours[t] != need:
            bad.append(f"{t} gets {hours[t]}h, needs {need}h")
    last = {t: max(ds, default=0) for t, ds in days_on.items()}
    for t, (_, preds) in TASKS.items():
        for p in preds:
            if days_on[t] and min(days_on[t]) <= last[p]:
                bad.append(f"{t} starts before {p} ends")
    if set(reviews) != set(TASKS):
        bad.append("not every task reviewed")
    for t, d in reviews.items():
        if t not in TASKS or d not in DAYS:
            bad.append(f"bad review {t}: {d}"); continue
        if d <= last[t]:
            bad.append(f"{t} reviewed on day {d}, not after day {last[t]}")
        if not available(REVIEWER, d):
            bad.append(f"review of {t} on day {d} ({WEEKDAY[d]})")
        load[REVIEWER, d] = load.get((REVIEWER, d), 0) + REVIEW_HOURS
    for (dev, d), h in load.items():
        if h > CAP:
            bad.append(f"{dev} has {h}h on day {d}")
    for d in DAYS:
        if load.get(("Blake", d)) and load.get(("Casey", d)):
            bad.append(f"Blake and Casey both work day {d}")
    real = max([d for ds in days_on.values() for d in ds] +
               [d for d in reviews.values() if d in DAYS], default=None)
    if claimed != real:
        bad.append(f"claims day {claimed}, actually {real}")
    return bad, real


def grade(text):
    """(passed, shown) for tiers_api.py: pass = no violations and optimal."""
    plan = parse(text)
    if plan is None:
        return False, "(no valid JSON)"
    bad, real = check(plan)
    best = json.loads(SOLUTION.read_text())["optimum"]
    if bad:
        return False, f"{len(bad)} broken: {bad[0]}"[:40]
    if real != best:
        return False, f"feasible, day {real} (opt {best})"
    return True, f"optimal, day {real}"


# ----------------------------------------------------------------- solving --
def chain_bound():
    """Lower bound from task order alone: unlimited people, 6h/day per task."""
    weekdays = [d for d in DAYS if WEEKDAY[d] not in ("Sat", "Sun")]
    end = {}
    for t in TASKS:                            # dict order is topological here
        h, preds = TASKS[t]
        after = max((end[p] for p in preds), default=0)
        days = [d for d in weekdays if d > after][: -(-h // CAP)]
        end[t] = days[-1]
    return max(next(d for d in weekdays if d > e) for e in end.values())


def solve(seconds=60):
    from ortools.sat.python import cp_model

    m = cp_model.CpModel()
    own = {(t, v): m.NewBoolVar(f"own_{t}_{v}") for t in TASKS for v in DEVS}
    w = {(t, v, d): m.NewIntVar(0, CAP if available(v, d) else 0, f"w_{t}_{v}_{d}")
         for t in TASKS for v in DEVS for d in DAYS}
    act = {(t, d): m.NewBoolVar(f"act_{t}_{d}") for t in TASKS for d in DAYS}
    start = {t: m.NewIntVar(1, 14, f"start_{t}") for t in TASKS}
    end = {t: m.NewIntVar(1, 14, f"end_{t}") for t in TASKS}
    rev = {t: m.NewIntVar(1, 14, f"rev_{t}") for t in TASKS}
    revon = {(t, d): m.NewBoolVar(f"revon_{t}_{d}") for t in TASKS for d in DAYS}
    busy = {(v, d): m.NewBoolVar(f"busy_{v}_{d}") for v in ("Blake", "Casey") for d in DAYS}
    done = m.NewIntVar(1, 14, "done")

    for t, (h, preds) in TASKS.items():
        m.AddExactlyOne(own[t, v] for v in DEVS)
        m.Add(sum(w[t, v, d] for v in DEVS for d in DAYS) == h)
        for v in DEVS:
            for d in DAYS:
                m.Add(w[t, v, d] <= CAP * own[t, v])
        for d in DAYS:
            day_hours = sum(w[t, v, d] for v in DEVS)
            m.Add(day_hours >= 1).OnlyEnforceIf(act[t, d])
            m.Add(day_hours == 0).OnlyEnforceIf(act[t, d].Not())
            m.Add(start[t] <= d).OnlyEnforceIf(act[t, d])
            m.Add(end[t] >= d).OnlyEnforceIf(act[t, d])
        for p in preds:
            m.Add(start[t] >= end[p] + 1)
        m.AddExactlyOne(revon[t, d] for d in DAYS)
        m.Add(rev[t] == sum(d * revon[t, d] for d in DAYS))
        m.Add(rev[t] >= end[t] + 1)
        m.Add(done >= rev[t])
        for d in DAYS:
            if not available(REVIEWER, d):
                m.Add(revon[t, d] == 0)

    for v in DEVS:
        for d in DAYS:
            extra = sum(REVIEW_HOURS * revon[t, d] for t in TASKS) if v == REVIEWER else 0
            m.Add(sum(w[t, v, d] for t in TASKS) + extra <= CAP)
    for v in ("Blake", "Casey"):
        for d in DAYS:
            total = sum(w[t, v, d] for t in TASKS)
            m.Add(total >= 1).OnlyEnforceIf(busy[v, d])
            m.Add(total == 0).OnlyEnforceIf(busy[v, d].Not())
    for d in DAYS:
        m.AddBoolOr([busy["Blake", d].Not(), busy["Casey", d].Not()])

    m.Minimize(done)
    s = cp_model.CpSolver()
    s.parameters.max_time_in_seconds = seconds
    status = s.Solve(m)
    plan = {
        "assignments": {t: v for t in TASKS for v in DEVS if s.Value(own[t, v])},
        "work": [{"day": d, "developer": v, "task": t, "hours": s.Value(w[t, v, d])}
                 for d in DAYS for v in DEVS for t in TASKS if s.Value(w[t, v, d])],
        "reviews": {t: s.Value(rev[t]) for t in TASKS},
        "completion_day": s.Value(done),
    }
    return s.StatusName(status), s.Value(done), plan, s.WallTime()


if __name__ == "__main__":
    status, best, plan, secs = solve()
    bad, real = check(plan)
    assert not bad and real == best, (bad, real, best)   # solver output passes our checker
    bound = chain_bound()
    print(f"status {status}, optimum day {best}, chain-only bound day {bound}, {secs:.1f}s")
    SOLUTION.write_text(json.dumps({
        "status": status, "optimum": best, "chain_bound": bound,
        "solve_seconds": round(secs, 2), "tasks": TASKS, "plan": plan}, indent=1))
    print(f"wrote {SOLUTION.name}")
