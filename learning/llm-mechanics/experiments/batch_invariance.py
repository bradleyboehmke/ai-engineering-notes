"""Where non-sampling variance comes from, on your own machine (free, offline).

Usage: python batch_invariance.py                       # all three parts, float32
       python batch_invariance.py --dtype bfloat16      # lower precision: more ties break
       python batch_invariance.py "Your prompt" --batches "2;8;32" --max-tokens 80
       python batch_invariance.py --part 2              # one part only

Three parts, each a step closer to a hosted model:

1. Floating-point addition is not associative. The same 100,000 numbers,
   summed in three orders, can give three different answers. (No model.)
2. One row through a matrix multiply, alone vs inside a batch of B rows. If
   the kernel reduces in a different order for a different B, the row's
   result changes even though its inputs didn't. (No model.)
3. Greedy decoding on SmolLM2-360M-Instruct (the lesson 4 model, cached),
   with the prompt run alone vs sharing a batch with B-1 other sequences of
   random tokens. Greedy has no randomness, so any difference in the output
   comes from the numerics alone. Prints the largest logit difference, the
   first step where the chosen token differs, and both continuations.

The honest outcome may be "no difference". CPU kernels for these shapes are
often batch-invariant; GPU inference servers tuned for throughput often are
not (Thinking Machines, 2025). If part 2 or 3 prints zero, that is a result:
it tells you this kernel and this batch size reduce in the same order. Try
--dtype bfloat16, larger --batches, and a longer, more open prompt.

Each run is seeded (--seed), so a rerun reproduces it.
"""
import argparse
import math
import random

import torch

NAME = "HuggingFaceTB/SmolLM2-360M-Instruct"
DEFAULT_PROMPT = "Write a short paragraph about the history of the bicycle."
DTYPES = {"float32": torch.float32, "bfloat16": torch.bfloat16}

ap = argparse.ArgumentParser()
ap.add_argument("prompt", nargs="?", default=DEFAULT_PROMPT)
ap.add_argument("--part", type=int, choices=(1, 2, 3), help="run one part only")
ap.add_argument("--dtype", choices=DTYPES, default="float32")
ap.add_argument("--batches", default="2;8;32", help="semicolon-separated batch sizes to compare with batch 1")
ap.add_argument("--max-tokens", type=int, default=60)
ap.add_argument("--seed", type=int, default=0)
args = ap.parse_args()
DTYPE = DTYPES[args.dtype]
BATCHES = [int(b) for b in args.batches.split(";")]


def part1():
    print("=== Part 1: the same numbers, summed in different orders ===")
    rng = random.Random(args.seed)
    xs = [rng.uniform(-1, 1) * 10 ** rng.randint(-6, 6) for _ in range(100_000)]
    orders = {"as generated": xs, "sorted ascending": sorted(xs),
              "sorted by size, largest first": sorted(xs, key=abs, reverse=True)}
    exact = math.fsum(xs)
    for label, seq in orders.items():
        s = 0.0
        for x in seq:
            s += x
        print(f"  {label:<32} {s!r:>26}   error vs exact: {s - exact:+.3e}")
    print(f"  {'exact (math.fsum)':<32} {exact!r:>26}\n")


def part2():
    print(f"=== Part 2: one row alone vs inside a batch ({args.dtype}) ===")
    gen = torch.Generator().manual_seed(args.seed)
    a = torch.randn(max(BATCHES), 2048, generator=gen).to(DTYPE)
    w = torch.randn(2048, 2048, generator=gen).to(DTYPE)
    alone = a[:1] @ w
    for b in BATCHES:
        batched = (a[:b] @ w)[:1]
        diff = (batched.float() - alone.float()).abs().max().item()
        same = torch.equal(batched, alone)
        print(f"  batch {b:>4}: row 0 {'bit-identical' if same else 'DIFFERS'}"
              f"   max abs difference {diff:.3e}")
    print()


def part3():
    from transformers import AutoModelForCausalLM, AutoTokenizer

    print(f"=== Part 3: greedy decoding, alone vs batched ({args.dtype}) ===")
    tok = AutoTokenizer.from_pretrained(NAME)
    model = AutoModelForCausalLM.from_pretrained(NAME, torch_dtype=DTYPE).eval()
    end = {tok.eos_token_id, tok.convert_tokens_to_ids("<|im_end|>")}
    text = tok.apply_chat_template([{"role": "user", "content": args.prompt}],
                                   tokenize=False, add_generation_prompt=True)
    prompt_ids = tok(text, return_tensors="pt", add_special_tokens=False).input_ids
    vocab = model.config.vocab_size

    def greedy(batch):
        """Greedy-decode row 0 (the prompt); rows 1.. are random-token neighbours."""
        gen = torch.Generator().manual_seed(args.seed)
        others = torch.randint(0, vocab, (batch - 1, prompt_ids.shape[1]), generator=gen)
        ids, past, out, trace = torch.cat([prompt_ids, others]), None, [], []
        for _ in range(args.max_tokens):
            with torch.no_grad():
                res = model(ids, past_key_values=past, use_cache=True)
            past = res.past_key_values
            logits = res.logits[0, -1].float()
            trace.append(logits)
            nxt = logits.argmax()
            if nxt.item() in end:
                break
            out.append(nxt.item())
            filler = torch.randint(0, vocab, (batch - 1, 1), generator=gen)
            ids = torch.cat([nxt.view(1, 1), filler])
        return out, trace

    ref, ref_trace = greedy(1)
    print(f"Prompt: {args.prompt!r}")
    print(f"  batch    1: {tok.decode(ref)[:300]!r}\n")
    for b in BATCHES:
        out, trace = greedy(b)
        steps = min(len(ref_trace), len(trace))
        first = next((i for i in range(min(len(ref), len(out))) if ref[i] != out[i]), None)
        if first is None and len(ref) != len(out):
            first = min(len(ref), len(out))
        upto = steps if first is None else first + 1
        diff = max((trace[i] - ref_trace[i]).abs().max().item() for i in range(upto))
        print(f"  batch {b:>4}: max logit difference {diff:.3e} over the first {upto} steps; "
              + ("same tokens throughout" if first is None else f"first different token at step {first + 1}"))
        if first is not None:
            top2 = torch.topk(ref_trace[first], 2)
            gap = (top2.values[0] - top2.values[1]).item()
            print(f"    at that step, alone: top-2 logit gap {gap:.3e} "
                  f"({tok.decode(top2.indices[0])!r} vs {tok.decode(top2.indices[1])!r})")
            print(f"    batched: {tok.decode(out)[:300]!r}")
        print()


for n, fn in ((1, part1), (2, part2), (3, part3)):
    if args.part in (None, n):
        fn()
