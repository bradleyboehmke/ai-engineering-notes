"""Temperature 0 on a hosted model: same request n times, count what comes back.

Usage: python nondeterminism_api.py                       # Sonnet 4.6 at T=0, 20 calls, ~11 cents
       python nondeterminism_api.py "Your prompt" --n 30
       python nondeterminism_api.py --parallel 10          # send 10 at a time
       python nondeterminism_api.py --default-model claude-haiku-5-5   # contrast: T can't be set
       python nondeterminism_api.py --save out.jsonl       # keep every output to commit
       python nondeterminism_api.py --openai gpt-...       # optional: OpenAI, T=0 and a seed
Needs: pip install anthropic (and openai for --openai); ANTHROPIC_API_KEY set
or `ant auth login`; OPENAI_API_KEY for --openai.

What it does:

1. Sends the prompt n times to Claude Sonnet 4.6, pinned to API version
   2023-06-01 so temperature=0 is accepted (Study 0007). Sonnet 4.6 retires
   no sooner than 2027-02-17, so this step has an expiry date.
2. Optional (--default-model): the same n calls to a current model with no
   sampling parameters (temperature 1.0), for contrast.
3. Optional (--openai MODEL): n calls via Chat Completions with
   temperature=0 and seed=42, printing system_fingerprint. Whether current
   OpenAI models accept temperature or seed wasn't checked (docs unreachable
   on 2026-12-10); a rejection is itself a result, so record it.

For each run it prints: distinct outputs of n, the most common output's share,
output-token spread (min / mean / max), and for every output that differs from
the most common one, the word where it first splits from it.

Prices (pricing page read 2026-12-10, $ per MTok in / out): Sonnet 4.6
3 / 15, Haiku 5.5 0.10 / 0.50. The default prompt asks for about 250 words,
roughly 350 output tokens, so 20 Sonnet calls cost about 20 x 350 x $15/M =
$0.11. A longer prompt or larger n scales that linearly. OpenAI cost: check
its pricing page first.
"""
import argparse
import collections
import concurrent.futures
import json

DEFAULT_PROMPT = ("In about 250 words, explain to a new analyst why a churn "
                  "dashboard's numbers might not match the finance team's "
                  "numbers, and what to check first.")
PRICES = {"claude-sonnet-4-6": (3.00, 15.00), "claude-haiku-5-5": (0.10, 0.50)}

ap = argparse.ArgumentParser()
ap.add_argument("prompt", nargs="?", default=DEFAULT_PROMPT)
ap.add_argument("--n", type=int, default=20, help="calls per run")
ap.add_argument("--parallel", type=int, default=1, help="calls in flight at once")
ap.add_argument("--max-tokens", type=int, default=600)
ap.add_argument("--default-model", help="also run this model with no sampling parameters")
ap.add_argument("--openai", help="also run this OpenAI model at temperature 0, seed 42")
ap.add_argument("--save", help="append every output to this JSONL file")
args = ap.parse_args()


def run_many(fn):
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.parallel) as pool:
        return list(pool.map(lambda _: fn(), range(args.n)))


def first_split(mode, other):
    a, b = mode.split(), other.split()
    i = next((k for k, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    return i, " ".join(a[max(0, i - 6):i]), " ".join(a[i:i + 6]), " ".join(b[i:i + 6])


def report(label, results, prices=None):
    texts = [r["text"] for r in results]
    outs = [r["out"] for r in results]
    counts = collections.Counter(texts)
    mode, mode_n = counts.most_common(1)[0]
    line = (f"  distinct: {len(counts)}/{args.n}   most common: {mode_n / args.n:.0%}   "
            f"output tokens min/mean/max: {min(outs)}/{sum(outs) / len(outs):.0f}/{max(outs)}")
    if prices:
        cost = sum(r["in"] * prices[0] + r["out"] * prices[1] for r in results) / 1e6
        line += f"   cost: ${cost:.4f}"
    print(f"=== {label} ===\n{line}")
    fps = collections.Counter(r.get("fingerprint") for r in results if r.get("fingerprint"))
    if fps:
        print(f"  system_fingerprint values: {dict(fps)}")
    print(f"  most common ({mode_n}x), {len(mode.split())} words: {mode[:90]!r}...")
    for text, c in counts.most_common()[1:]:
        i, before, m, o = first_split(mode, text)
        print(f"  {c}x splits at word {i + 1}: ...{before} | mode: {m!r} | this: {o!r}")
    print()
    if args.save:
        with open(args.save, "a") as f:
            for r in results:
                f.write(json.dumps({"run": label, "prompt": args.prompt, **r}) + "\n")


print(f"Prompt: {args.prompt!r}\n{args.n} calls per run, {args.parallel} in flight\n")

import anthropic  # noqa: E402

client = anthropic.Anthropic()


def claude(model, temperature=None, headers=None):
    r = client.messages.create(
        model=model, max_tokens=args.max_tokens,
        messages=[{"role": "user", "content": args.prompt}],
        extra_body={"temperature": temperature} if temperature is not None else None,
        extra_headers=headers)
    text = "".join(b.text for b in r.content if b.type == "text").strip()
    return {"text": text, "in": r.usage.input_tokens, "out": r.usage.output_tokens,
            "stop": r.stop_reason}


try:
    res = run_many(lambda: claude("claude-sonnet-4-6", 0.0, {"anthropic-version": "2023-06-01"}))
    report("Sonnet 4.6, temperature 0 (API version 2023-06-01)", res, PRICES["claude-sonnet-4-6"])
except anthropic.APIStatusError as e:
    print(f"Sonnet 4.6 at T=0 failed: {e.status_code} {e.message}\n")

if args.default_model:
    res = run_many(lambda: claude(args.default_model))
    report(f"{args.default_model}, no sampling parameters (temperature 1.0)", res,
           PRICES.get(args.default_model))

if args.openai:
    import openai

    oa = openai.OpenAI()

    def gpt():
        r = oa.chat.completions.create(
            model=args.openai, temperature=0, seed=42,
            max_completion_tokens=args.max_tokens,
            messages=[{"role": "user", "content": args.prompt}])
        return {"text": (r.choices[0].message.content or "").strip(),
                "in": r.usage.prompt_tokens, "out": r.usage.completion_tokens,
                "fingerprint": r.system_fingerprint}

    try:
        report(f"OpenAI {args.openai}, temperature 0, seed 42", run_many(gpt))
    except openai.APIStatusError as e:
        print(f"OpenAI {args.openai} at T=0 with a seed failed: {e.status_code} {e.message}\n")
