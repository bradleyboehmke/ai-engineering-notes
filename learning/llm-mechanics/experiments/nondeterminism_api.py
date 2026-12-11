"""Temperature 0 on a hosted model, many times: how many distinct outputs, and where do they split?

Usage: python nondeterminism_api.py                         # Sonnet 4.6, T = 0, 30 calls, ~15 cents
       python nondeterminism_api.py "Your prompt" --n 50
       python nondeterminism_api.py --parallel 10           # fire 10 at once instead of one by one
       python nondeterminism_api.py --model claude-haiku-5-5 --temperature none
       python nondeterminism_api.py --save experiments/samples/nondeterminism-sonnet46.json
Needs: pip install anthropic, and ANTHROPIC_API_KEY set (or `ant auth login`).

By default it calls Claude Sonnet 4.6 pinned to API version 2023-06-01, the
one place on the Anthropic API you can still set temperature (retiring not
sooner than 2027-02-17). `--temperature none` sends no sampling parameter,
which is the only option on the Claude 5 family; then you're measuring
sampling at the default T = 1 plus everything else.

The default prompt asks for a ~200-word answer on purpose: Study 0007's
one-word prompt gave a few tokens and one obvious answer, so there was
almost no room for two runs to differ. Write your own.

Prints: distinct outputs out of n, the most common output's share, mean
output tokens, cost, and for each output that differs from the most common
one, the word where it first splits off (with the words around it). Distinct
counts are exact string matches, as in Study 0007.

Prices (pricing page read 2026-11-29, $ per MTok in / out): Sonnet 4.6
3 / 15; Haiku 5.5 0.10 / 0.50. 30 Sonnet calls at ~250 output tokens each
is about 7,500 output tokens: roughly 11 cents, plus a cent of input.
"""
import argparse
import collections
import concurrent.futures
import json

import anthropic

DEFAULT_PROMPT = ("Explain to a new analyst, in about 200 words, why customer "
                  "churn is hard to predict.")
PRICES = {"claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-4-6": (3.00, 15.00)}

ap = argparse.ArgumentParser()
ap.add_argument("prompt", nargs="?", default=DEFAULT_PROMPT)
ap.add_argument("--model", default="claude-sonnet-4-6")
ap.add_argument("--temperature", default="0", help='a number, or "none" to send no sampling parameter')
ap.add_argument("--n", type=int, default=30, help="number of calls")
ap.add_argument("--parallel", type=int, default=1, help="calls in flight at once")
ap.add_argument("--max-tokens", type=int, default=600)
ap.add_argument("--save", help="write every output and its usage to this JSON file")
args = ap.parse_args()

client = anthropic.Anthropic()
temperature = None if args.temperature.lower() == "none" else float(args.temperature)
# Sampling parameters are rejected on API version 2026-10-21 (what the SDK
# sends), so a temperature means pinning the old version.
headers = {"anthropic-version": "2023-06-01"} if temperature is not None else None
extra = {"temperature": temperature} if temperature is not None else None


def call(_):
    r = client.messages.create(
        model=args.model, max_tokens=args.max_tokens,
        messages=[{"role": "user", "content": args.prompt}],
        extra_body=extra, extra_headers=headers)
    text = "".join(b.text for b in r.content if b.type == "text").strip()
    return {"text": text, "input_tokens": r.usage.input_tokens,
            "output_tokens": r.usage.output_tokens, "stop_reason": r.stop_reason}


print(f"Model: {args.model}   temperature: {args.temperature}   n: {args.n}   "
      f"parallel: {args.parallel}")
print(f"Prompt: {args.prompt!r}\n")

try:
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.parallel) as pool:
        runs = list(pool.map(call, range(args.n)))
except anthropic.BadRequestError as e:
    raise SystemExit(f"400 error: {e.message}\n(Claude 5 models reject temperature: "
                     f"try --temperature none.)")

texts = [r["text"] for r in runs]
counts = collections.Counter(texts)
mode, mode_n = counts.most_common(1)[0]
tin = sum(r["input_tokens"] for r in runs)
tout = sum(r["output_tokens"] for r in runs)
cost = ""
if args.model in PRICES:
    pin, pout = PRICES[args.model]
    cost = f"   cost: ${(tin * pin + tout * pout) / 1e6:.3f}"
truncated = sum(r["stop_reason"] == "max_tokens" for r in runs)

print(f"distinct: {len(counts)}/{args.n}   most common: {mode_n}/{args.n}   "
      f"mean output tokens: {tout / args.n:.0f}{cost}"
      + (f"   hit max_tokens: {truncated}" if truncated else ""))

mode_words = mode.split()
print(f"\nMost common output ({len(mode_words)} words), first 30 words:\n  "
      + " ".join(mode_words[:30]) + " ...\n")

if len(counts) > 1:
    print("Where each other distinct output splits from the most common one:")
    for text, c in counts.most_common()[1:]:
        words = text.split()
        k = next((i for i, (x, y) in enumerate(zip(mode_words, words)) if x != y),
                 min(len(mode_words), len(words)))
        before = " ".join(words[max(0, k - 6):k])
        print(f"  {c:>3}x  word {k:>3}: ...{before} [{' '.join(mode_words[k:k + 3])}] "
              f"vs [{' '.join(words[k:k + 3])}]")

if args.save:
    with open(args.save, "w") as f:
        json.dump({"model": args.model, "temperature": args.temperature,
                   "prompt": args.prompt, "parallel": args.parallel, "runs": runs},
                  f, indent=1)
    print(f"\nSaved {len(runs)} runs to {args.save}")
