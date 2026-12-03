"""One prompt, many samples, several sampling settings: watch the output spread.

Usage: python sampling.py                         # default prompt, 20 samples per setting
       python sampling.py "Your prompt" --n 30
       python sampling.py --settings "0;0.7;1.0;1.5;1.0,0.9"
       python sampling.py "What is the capital of Australia? Answer in one word." --expect canberra
       python sampling.py --dump out.json         # record first-token logits for the lesson widget

Runs offline on SmolLM2-360M-Instruct (the lesson 4 model, already cached).
The prompt goes through the chat template, like an API call would.

A setting is "T" or "T,top_p". T = 0 means greedy (always the argmax).
Each step of the loop does exactly what the lesson describes:

    logits / T  ->  softmax  ->  keep the smallest top set with mass >= top_p
                ->  renormalise  ->  draw one token

Every sample uses its own seed (0, 1, 2, ...), so a rerun gives the same
table. Change --seed to draw a fresh set.

Prints, per setting: how many distinct outputs out of n, the share of the most
common output, the mean length, the three most common outputs, and with --expect, how many
samples contain the expected answer.
"""
import argparse
import collections
import json
import math

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

NAME = "HuggingFaceTB/SmolLM2-360M-Instruct"
DEFAULT_PROMPT = ("Suggest a name for a new internal dashboard that tracks "
                  "customer churn. Reply with the name only.")

ap = argparse.ArgumentParser()
ap.add_argument("prompt", nargs="?", default=DEFAULT_PROMPT)
ap.add_argument("--n", type=int, default=20, help="samples per setting")
ap.add_argument("--settings", default="0;0.5;1.0;1.5;1.0,0.9",
                help='semicolon-separated "T" or "T,top_p"')
ap.add_argument("--max-tokens", type=int, default=24)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--expect", help="count outputs containing this text (case-insensitive) as correct")
ap.add_argument("--dump", help="write first-token logits to this JSON file and exit")
args = ap.parse_args()

tok = AutoTokenizer.from_pretrained(NAME)
model = AutoModelForCausalLM.from_pretrained(NAME).eval()
END = {tok.eos_token_id, tok.convert_tokens_to_ids("<|im_end|>")}

text = tok.apply_chat_template([{"role": "user", "content": args.prompt}],
                               tokenize=False, add_generation_prompt=True)
prompt_ids = tok(text, return_tensors="pt", add_special_tokens=False).input_ids


def next_distribution(logits, temperature, top_p):
    """Logits -> the distribution we actually draw from."""
    if temperature == 0:                         # greedy: all mass on the argmax
        probs = torch.zeros_like(logits)
        probs[logits.argmax()] = 1.0
        return probs
    probs = torch.softmax(logits / temperature, dim=-1)
    if top_p < 1.0:
        sorted_p, order = probs.sort(descending=True)
        cum = sorted_p.cumsum(-1)
        keep = (cum - sorted_p) < top_p          # smallest top set reaching top_p
        mask = torch.zeros_like(probs, dtype=torch.bool)
        mask[order[keep]] = True
        probs = torch.where(mask, probs, torch.zeros_like(probs))
        probs = probs / probs.sum()
    return probs


def sample(temperature, top_p, seed):
    gen = torch.Generator().manual_seed(seed)
    ids, past, out = prompt_ids, None, []
    for _ in range(args.max_tokens):
        with torch.no_grad():
            res = model(ids, past_key_values=past, use_cache=True)
        past = res.past_key_values
        probs = next_distribution(res.logits[0, -1].float(), temperature, top_p)
        nxt = torch.multinomial(probs, 1, generator=gen)
        if nxt.item() in END:
            break
        out.append(nxt.item())
        ids = nxt.view(1, 1)
    return tok.decode(out).strip()


if args.dump:
    # First-token logits for assets/sampler.js. The widget only gets the top
    # 40 tokens, so we also store the exact mass of the other ~49K tokens at
    # each temperature on a grid; the widget shows it as "all other tokens".
    with torch.no_grad():
        logits = model(prompt_ids).logits[0, -1].float()
    top = torch.topk(logits, 40)
    grid = [round(0.1 * k, 1) for k in range(1, 21)]
    rest = []
    for t in grid:
        p = torch.softmax(logits / t, dim=-1)
        rest.append(round(1 - p[top.indices].sum().item(), 6))
    data = {"prompt": args.prompt, "model": NAME,
            "tokens": [[tok.decode(i), round(v.item(), 4)]
                       for v, i in zip(top.values, top.indices)],
            "restGrid": grid, "rest": rest}
    with open(args.dump, "w") as f:
        json.dump(data, f, ensure_ascii=False)
    print(f"wrote {args.dump}: top token {data['tokens'][0][0]!r}, "
          f"other-token mass at T=1: {rest[9]:.1%}")
    raise SystemExit


print(f"Prompt: {args.prompt!r}")
print(f"Model: {NAME}, {args.n} samples per setting, seeds {args.seed}..{args.seed + args.n - 1}\n")
for spec in args.settings.split(";"):
    parts = [float(x) for x in spec.split(",")]
    t, p = parts[0], (parts[1] if len(parts) > 1 else 1.0)
    outs = [sample(t, p, args.seed + i) for i in range(args.n)]
    counts = collections.Counter(outs)
    label = f"T={t:g}" + (f", top_p={p:g}" if p < 1 else "") + (" (greedy)" if t == 0 else "")
    mean_len = sum(len(tok(o).input_ids) for o in outs) / len(outs)
    print(f"=== {label} ===")
    print(f"  distinct: {len(counts)}/{args.n}   most common: "
          f"{counts.most_common(1)[0][1] / args.n:.0%}   mean tokens: {mean_len:.1f}"
          + (f"   correct: {sum(args.expect.lower() in o.lower() for o in outs)}/{args.n}"
             if args.expect else ""))
    for o, c in counts.most_common(3):
        print(f"  {c:>3}x  {o[:70]!r}")
    print()
