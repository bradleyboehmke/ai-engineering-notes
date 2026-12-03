"""Temperature on a hosted model: where you can still set it, and what it changes.

Usage: python sampling_api.py                     # 10 calls per setting, about $0.02
       python sampling_api.py --n 20
       python sampling_api.py "Your prompt" --expect canberra
       python sampling_api.py --settings "0;1.0"
Needs: pip install anthropic, and ANTHROPIC_API_KEY set (or `ant auth login`).

Three steps:

1. Send temperature to Claude Haiku 5.5. It should come back as a 400 error.
   On API version 2026-10-21 (what this SDK sends), temperature, top_p and
   top_k are rejected on every model. On the older 2023-06-01 version they're
   still rejected on the Claude 5 family and Opus 4.7+. A failed request is
   not billed.
2. Run the prompt n times on Haiku 5.5 with no sampling parameters, which
   means its default temperature of 1.0.
3. Run it n times on Claude Sonnet 4.6, pinned to API version 2023-06-01,
   at each temperature in --settings. Sonnet 4.6 still accepts non-default
   values there. It is retiring (not sooner than 2027-02-17), so this step
   has an expiry date.

The SDK no longer has a temperature argument, so the script sends it through
extra_body. Prints distinct outputs out of n, the most common output's share,
mean output tokens, and the cost of the step.

Prices (pricing page read 2026-11-29, $ per MTok in / out): Haiku 5.5
0.10 / 0.50; Sonnet 4.6 3 / 15. With the default prompt each Sonnet call is
roughly 40 tokens in and 10 out, so 30 calls cost under a cent.
"""
import argparse
import collections

import anthropic

DEFAULT_PROMPT = ("Suggest a name for a new internal dashboard that tracks "
                  "customer churn. Reply with the name only.")
PRICES = {"claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-4-6": (3.00, 15.00)}

ap = argparse.ArgumentParser()
ap.add_argument("prompt", nargs="?", default=DEFAULT_PROMPT)
ap.add_argument("--n", type=int, default=10, help="calls per setting")
ap.add_argument("--settings", default="0;0.5;1.0", help="semicolon-separated temperatures for Sonnet 4.6")
ap.add_argument("--expect", help="count outputs containing this text (case-insensitive) as correct")
ap.add_argument("--max-tokens", type=int, default=1024)
args = ap.parse_args()

client = anthropic.Anthropic()
OLD_VERSION = {"anthropic-version": "2023-06-01"}


def call(model, temperature=None, headers=None):
    extra = {"temperature": temperature} if temperature is not None else None
    r = client.messages.create(
        model=model, max_tokens=args.max_tokens,
        messages=[{"role": "user", "content": args.prompt}],
        extra_body=extra, extra_headers=headers)
    text = "".join(b.text for b in r.content if b.type == "text").strip()
    return text, r.usage.input_tokens, r.usage.output_tokens


def run(label, model, temperature=None, headers=None):
    outs, tin, tout = [], 0, 0
    for _ in range(args.n):
        try:
            text, i, o = call(model, temperature, headers)
        except anthropic.BadRequestError as e:
            print(f"=== {label} ===\n  400 error: {e.message}\n")
            return
        outs.append(text); tin += i; tout += o
    pin, pout = PRICES[model]
    cost = (tin * pin + tout * pout) / 1e6
    counts = collections.Counter(outs)
    print(f"=== {label} ===")
    print(f"  distinct: {len(counts)}/{args.n}   most common: "
          f"{counts.most_common(1)[0][1] / args.n:.0%}   mean output tokens: "
          f"{tout / args.n:.0f}   cost: ${cost:.4f}"
          + (f"   correct: {sum(args.expect.lower() in o.lower() for o in outs)}/{args.n}"
             if args.expect else ""))
    for o, c in counts.most_common(3):
        print(f"  {c:>3}x  {o[:70]!r}")
    print()


print(f"Prompt: {args.prompt!r}\n")

print("Step 1: send temperature=0 to Haiku 5.5 (expect a 400; not billed)")
try:
    call("claude-haiku-5-5", 0.0)
    print("  Accepted. The docs say this should fail. Check the API version and model.\n")
except anthropic.BadRequestError as e:
    print(f"  400 error: {e.message}\n")

print("Step 2: Haiku 5.5, no sampling parameters (default temperature 1.0)")
run("Haiku 5.5, default", "claude-haiku-5-5")

print("Step 3: Sonnet 4.6 on API version 2023-06-01, temperature set")
for t in (float(x) for x in args.settings.split(";")):
    run(f"Sonnet 4.6, T={t:g}", "claude-sonnet-4-6", t, OLD_VERSION)
