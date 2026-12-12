"""Same request, many times: how much does a hosted model's output vary, and where?

Usage: python nondeterminism_api.py                        # default prompt, 20 calls per model
       python nondeterminism_api.py "Your prompt" --n 30
       python nondeterminism_api.py --prompt-file my_prompt.txt --expect "answer"
       python nondeterminism_api.py --models sonnet --parallel 10 --out runs.jsonl
Needs: pip install anthropic, and ANTHROPIC_API_KEY set (or `ant auth login`).

Two configurations, both with thinking off so only the answer varies:

  haiku   Claude Haiku 5.5 at its defaults. You can't set temperature on it
          (Study 0007), so this is sampling variance plus everything else:
          what production sees.
  sonnet  Claude Sonnet 4.6 at temperature 0, pinned to API version 2023-06-01
          (the last model that accepts it; retiring not sooner than
          2027-02-17). Sampling is switched off, so whatever varies here comes
          from somewhere else.

For each, prints distinct outputs out of n, the most common output's share,
output length (min / mean / max tokens), and where the outputs first part
ways: the word position at which each output stops matching the most common
one, and the two wordings at the earliest split. With --expect, also counts
outputs containing that text. --out saves every output to a JSONL file, which
is the experiment output to commit.

--parallel K sends K requests at once instead of one at a time. Your requests
are a tiny share of the server's batch, so don't expect this to control batch
composition. It's there so you can test that expectation.

Cost (pricing page read 2026-12-12, $ per MTok in / out): Haiku 5.5 0.10 /
0.50; Sonnet 4.6 3 / 15. The default prompt asks for about 250 words (~330
output tokens), so 20 Sonnet calls cost about 10 cents and 20 Haiku calls
well under 1 cent. Total for the default run: about 11 cents. Cost scales
with --n and with how long your prompt asks the answer to be.
"""
import argparse
import collections
import concurrent.futures
import json
import statistics

import anthropic

DEFAULT_PROMPT = (
    "In about 250 words, explain to a new analyst how to decide whether a "
    "customer counts as churned for a subscription business. Mention at least "
    "two edge cases."
)
PRICES = {"claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-4-6": (3.00, 15.00)}
CONFIGS = {
    "haiku": dict(label="Haiku 5.5, defaults (can't set temperature)",
                  model="claude-haiku-5-5", body={"thinking": {"type": "disabled"}},
                  headers=None),
    "sonnet": dict(label="Sonnet 4.6, temperature 0, API version 2023-06-01",
                   model="claude-sonnet-4-6", body={"temperature": 0.0},
                   headers={"anthropic-version": "2023-06-01"}),
}

ap = argparse.ArgumentParser()
ap.add_argument("prompt", nargs="?", default=DEFAULT_PROMPT)
ap.add_argument("--prompt-file", help="read the prompt from this file instead")
ap.add_argument("--n", type=int, default=20, help="calls per model")
ap.add_argument("--models", default="haiku,sonnet", help="comma-separated: haiku, sonnet")
ap.add_argument("--max-tokens", type=int, default=1024)
ap.add_argument("--parallel", type=int, default=1, help="requests in flight at once")
ap.add_argument("--expect", help="count outputs containing this text (case-insensitive) as correct")
ap.add_argument("--out", help="append every output to this JSONL file")
args = ap.parse_args()
prompt = open(args.prompt_file).read().strip() if args.prompt_file else args.prompt

client = anthropic.Anthropic()


def call(cfg):
    r = client.messages.create(
        model=cfg["model"], max_tokens=args.max_tokens,
        messages=[{"role": "user", "content": prompt}],
        extra_body=cfg["body"], extra_headers=cfg["headers"])
    text = "".join(b.text for b in r.content if b.type == "text").strip()
    return {"text": text, "in": r.usage.input_tokens, "out": r.usage.output_tokens,
            "stop": r.stop_reason, "id": r.id}


def split_point(a, b):
    """Index of the first word where a and b differ (None if identical)."""
    wa, wb = a.split(), b.split()
    for i, (x, y) in enumerate(zip(wa, wb)):
        if x != y:
            return i
    return None if len(wa) == len(wb) else min(len(wa), len(wb))


def run(key):
    cfg = CONFIGS[key]
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.parallel) as pool:
        try:
            rows = list(pool.map(lambda _: call(cfg), range(args.n)))
        except anthropic.BadRequestError as e:
            print(f"=== {cfg['label']} ===\n  400 error: {e.message}\n")
            return
    outs = [r["text"] for r in rows]
    counts = collections.Counter(outs)
    mode = counts.most_common(1)[0][0]
    lens = [r["out"] for r in rows]
    pin, pout = PRICES[cfg["model"]]
    cost = sum(r["in"] * pin + r["out"] * pout for r in rows) / 1e6

    print(f"=== {cfg['label']} ===")
    print(f"  distinct: {len(counts)}/{args.n}   most common: {counts[mode] / args.n:.0%}"
          f"   output tokens min/mean/max: {min(lens)}/{statistics.mean(lens):.0f}/{max(lens)}"
          f"   cost: ${cost:.4f}"
          + (f"   correct: {sum(args.expect.lower() in o.lower() for o in outs)}/{args.n}"
             if args.expect else ""))
    if any(r["stop"] != "end_turn" for r in rows):
        print(f"  stop reasons: {dict(collections.Counter(r['stop'] for r in rows))}")

    splits = [s for o in counts if o != mode and (s := split_point(mode, o)) is not None]
    if splits:
        first = min(splits)
        other = next(o for o in counts if o != mode and split_point(mode, o) == first)
        wm, wo = mode.split(), other.split()
        lead = " ".join(wm[max(0, first - 8):first])
        print(f"  outputs that differ from the most common one first split at word "
              f"{sorted(s + 1 for s in splits)} (of ~{len(wm)})")
        print(f"  earliest split, word {first + 1}: ...{lead} "
              f"[{' '.join(wm[first:first + 4])} | {' '.join(wo[first:first + 4])}]")
    print(f"  most common output starts: {mode[:120]!r}\n")

    if args.out:
        with open(args.out, "a") as f:
            for r in rows:
                f.write(json.dumps({"config": key, "model": cfg["model"],
                                    "prompt": prompt, **r}) + "\n")


print(f"Prompt: {prompt!r}\n{args.n} calls per model, {args.parallel} in flight\n")
for key in args.models.split(","):
    run(key.strip())
