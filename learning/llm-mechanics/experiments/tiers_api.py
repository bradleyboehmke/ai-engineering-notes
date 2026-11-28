"""Same tasks on two tiers at two efforts: compare quality, time, and cost.

Usage: python tiers_api.py                      # 5 tasks x 4 configs x 3 repeats = 60 calls
       python tiers_api.py --repeats 1          # 20 calls, about a third of the cost
       python tiers_api.py --tasks orders       # one task (comma-separate for several)
Needs: pip install anthropic, and ANTHROPIC_API_KEY set (or `ant auth login`).

Cost (pricing page read 2026-11-27; Haiku 5.5 $0.10 / $0.50, Opus 5.5 $4 / $20
per MTok): the first three tasks cost $0.25 at 3 repeats on 2026-11-28. Expect
the full run around $1 (schedule is the unknown). Worst case, if every Opus
call used its whole output cap, about $6.

The question this answers: for each task, what is the cheapest config that
passes? Is raising effort on the small model enough, or do you need the big
one? Each task has a checkable answer, so grading is automatic.

  tickets  easy:   label six support tickets (billing / bug / feature / account)
  churn    medium: precision/recall arithmetic in three steps
  codes    hard:   a counting problem; 670 means a constraint was dropped
  orders   harder: filter, group, and median over a 60-row table of orders.
                   East means the date filter was dropped; a gap of 72.91
                   means the status filter was dropped.
  schedule hardest: an 8-task, 4-person sprint plan as JSON, minimising the
                   completion day. Graded by schedule_task.py: every rule
                   checked, and the day compared with the CP-SAT optimum in
                   schedule_solution.json (day 12; task order alone allows 11).

Answer-line tasks are graded on the reply's last line that parses as an answer,
after stripping markdown (* _ `), so "answer: **538**" or a closing code fence
doesn't fail a correct answer. The wrong-answers column shows what was parsed,
or for schedule, the first broken rule or the gap to the optimum.
"""
import datetime as dt
import random
import re
import statistics as st
import sys
import time

from anthropic import Anthropic

import schedule_task

client = Anthropic()

# name, model id, effort, $ in / MTok, $ out / MTok (prompts <= 100K tokens)
CONFIGS = [
    ("Haiku 5.5 low",   "claude-haiku-5-5", "low",    0.10, 0.50),
    ("Haiku 5.5 high",  "claude-haiku-5-5", "high",   0.10, 0.50),
    ("Opus 5.5 low",    "claude-opus-5-5",  "low",    4.00, 20.00),
    ("Opus 5.5 medium", "claude-opus-5-5",  "medium", 4.00, 20.00),
]


# ---- the orders table: fixed seed, so every run sends the same prompt ----
def make_orders():
    rng = random.Random(6)
    start = dt.date(2026, 6, 20)
    statuses = ["completed"] * 7 + ["refunded", "cancelled"]
    rows = []
    for i in range(60):
        day = (start + dt.timedelta(days=rng.randrange(0, 115))).isoformat()
        region = rng.choice(["North", "South", "East", "West"])
        rows.append((1001 + i, region, day, rng.choice(statuses),
                     round(rng.uniform(40, 900), 2)))
    return rows


ORDERS = make_orders()
ORDERS_CSV = "order_id,region,order_date,status,amount\n" + "\n".join(
    f"{i},{r},{d},{s},{a:.2f}" for i, r, d, s, a in ORDERS)


def orders_answer():
    """The expected answer, computed from the same rows the model sees."""
    keep = [o for o in ORDERS if o[3] == "completed"
            and "2026-07-01" <= o[2] <= "2026-09-30"]
    med = {g: st.median(o[4] for o in keep if o[1] == g)
           for g in {o[1] for o in keep}}
    top, second = sorted(med, key=med.get, reverse=True)[:2]
    count = sum(1 for o in keep if o[1] == top and o[4] > 500)
    return top.lower(), round(med[top] - med[second], 2), count


ORDERS_WANT = orders_answer()          # ('west', 82.46, 7)


# ---- parsers: line -> parsed answer, or None if the line isn't an answer ----
def parse_tickets(line):
    got = dict(re.findall(r"(\d)\s*:\s*(billing|bug|feature|account)", line))
    return got if len(got) == 6 else None


def parse_churn(line):
    m = re.search(r"churned:\s*([\d,]+).*missed:\s*([\d,]+).*precision:\s*([\d.]+)", line)
    return (int(m[1].replace(",", "")), int(m[2].replace(",", "")),
            float(m[3])) if m else None


def parse_codes(line):
    m = re.search(r"answer:\s*([\d,]+)", line)
    return int(m[1].replace(",", "")) if m else None


def parse_orders(line):
    m = re.search(r"region:\s*([a-z]+).*gap:\s*\$?([\d,.]+).*count:\s*(\d+)", line)
    return (m[1], float(m[2].replace(",", "")), int(m[3])) if m else None


TICKETS_WANT = {"1": "billing", "2": "bug", "3": "feature",
                "4": "account", "5": "bug", "6": "billing"}

def by_line(parse, check):
    """Grader for answer-line tasks: the last line that parses is the answer."""
    def grade(text):
        for line in reversed(text.lower().splitlines()):
            line = re.sub(r"[*_`]", "", line).strip()
            if not line:
                continue
            parsed = parse(line)
            if parsed is not None:
                return check(parsed), line[:40]
        return False, "(no answer line)"
    return grade


# name, grade(text) -> (passed, shown), prompt, max_tokens (thinking included)
TASKS = [
    ("tickets", by_line(parse_tickets, lambda a: a == TICKETS_WANT),
     "Label each support ticket as billing, bug, feature, or account.\n"
     "1. My card was charged twice for the March invoice.\n"
     "2. The export button does nothing when I click it in Firefox.\n"
     "3. Could you add a dark mode to the dashboard?\n"
     "4. I need to change the email address on my login.\n"
     "5. Charts still show yesterday's data after I refresh, since Tuesday's update.\n"
     "6. Please refund the unused months of my annual plan.\n"
     "End with one line: '1: X, 2: X, 3: X, 4: X, 5: X, 6: X'.", 8000),
    ("churn", by_line(parse_churn,
     lambda a: a[0] == 2000 and a[1] == 600 and abs(a[2] - 28.33) < 0.06),
     "A churn model scored 50,000 customers and flagged 8% of them. Of the "
     "flagged customers, 35% actually churned (precision). The model caught "
     "70% of all customers who churned (recall).\n"
     "(a) How many customers churned in total? (b) How many churners did the "
     "model miss? (c) The threshold is lowered: now 12% of customers are "
     "flagged and recall rises to 85%. What is the new precision, as a "
     "percentage to two decimal places?\n"
     "End with one line: 'churned: N, missed: N, precision: P%'.", 8000),
    ("codes", by_line(parse_codes, lambda a: a == 538),
     "How many 4-digit codes from 0000 to 9999 have digits that sum to 18 "
     "and never repeat a digit in two adjacent positions (so 1899 is out, "
     "but 9090 is fine)?\n"
     "End with one line: 'answer: N'.", 8000),
    ("orders", by_line(parse_orders,
     lambda a: a[0] == ORDERS_WANT[0] and abs(a[1] - ORDERS_WANT[1]) < 0.006
     and a[2] == ORDERS_WANT[2]),
     "Here are 60 orders as CSV:\n\n" + ORDERS_CSV + "\n\n"
     "Use only completed orders placed in Q3 2026 (July 1 to September 30, "
     "inclusive). For each region, compute the median order amount. Which "
     "region has the highest median, by how much does it exceed the "
     "second-highest region's median (to the cent), and how many of the top "
     "region's qualifying orders are over $500?\n"
     "End with one line: 'region: X, gap: N, count: N'.", 8000),
    ("schedule", schedule_task.grade, schedule_task.prompt(), 16000),
]


if __name__ == "__main__":
    repeats = 3
    if "--repeats" in sys.argv:
        repeats = int(sys.argv[sys.argv.index("--repeats") + 1])
    tasks = TASKS
    if "--tasks" in sys.argv:
        wanted = sys.argv[sys.argv.index("--tasks") + 1].split(",")
        tasks = [t for t in TASKS if t[0] in wanted]

    print(f"{repeats} repeat(s) per cell. Cost and time are means over repeats.\n")
    print(f"{'task':<9}{'config':<17}{'pass':>6}{'out tok':>9}{'sec':>7}"
          f"{'$ / call':>11}{'$ / pass':>11}  wrong answers seen")

    grand = 0.0
    for task, grade, prompt, cap in tasks:
        for name, model, effort, p_in, p_out in CONFIGS:
            passes, outs, secs, costs, wrong = 0, [], [], [], []
            for _ in range(repeats):
                t0 = time.perf_counter()
                r = client.messages.create(
                    model=model,
                    max_tokens=cap,           # thinking counts toward this cap
                    output_config={"effort": effort},
                    messages=[{"role": "user", "content": prompt}],
                )
                secs.append(time.perf_counter() - t0)
                u = r.usage
                cost = (u.input_tokens * p_in + u.output_tokens * p_out) / 1e6
                costs.append(cost)
                outs.append(u.output_tokens)
                text = next((b.text for b in r.content if b.type == "text"), "")
                ok, shown = grade(text)
                if r.stop_reason != "end_turn":
                    ok, shown = False, f"[{r.stop_reason}] {shown}"
                if ok:
                    passes += 1
                else:
                    wrong.append(shown)
            grand += sum(costs)
            per_pass = sum(costs) / passes if passes else float("inf")
            print(f"{task:<9}{name:<17}{passes:>3}/{repeats:<2}{st.mean(outs):>9.0f}"
                  f"{st.mean(secs):>7.1f}{st.mean(costs):>11.5f}{per_pass:>11.5f}"
                  f"  {' | '.join(wrong)}")
        print()

    print(f"Total spent: ${grand:.4f}")
    print("$ / pass = total cost of the cell / passing calls: the cost of one correct")
    print("answer if you retried until it passed (and could tell when it had).")
