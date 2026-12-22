"""Temperature 0, different arithmetic: where non-determinism comes from.

Usage: python nondeterminism.py                          # default prompt, ~2-4 min on CPU
       python nondeterminism.py "Your prompt" --max-tokens 120
       python nondeterminism.py --batch-sizes "1;4;16"
       python nondeterminism.py --skip-precision          # faster
       python nondeterminism.py --device mps --dtype bfloat16   # Apple GPU, low precision:
                                                                # where batch effects showed on Brad's Mac

Runs offline on SmolLM2-360M-Instruct (the lesson 4 and 7 model). Every run
here is greedy (T = 0: always the argmax), so the sampler can't be the source
of any difference. If two runs disagree, the logits disagreed.

Four checks:

0. Floating point: (a + b) + c vs a + (b + c) in float32. Order matters.
1. Run to run: the same prompt, alone, twice. Same code, same shapes.
2. Batch: the same prompt decoded as row 0 of a batch that also holds other
   prompts (right-padded and masked, so row 0's maths is unchanged on paper).
   This is what a hosted server does with your request.
2b. Batch, the way servers decode: with a KV cache, each step feeds one
   new token per request, so the number of requests in the batch sets the
   shape of every matrix multiply. Row 0 of n identical copies vs alone.
   On Brad's Mac this flipped tokens only on mps in bfloat16.
3. Precision: the same prompt in float32 vs bfloat16. A stand-in for "a
   different GPU, kernel or numeric setting served this request".

For checks 1-3 it prints the largest logit difference at the first step, the
first output token where the greedy texts split (if any), the top-2 logit
margin there, and both continuations from that point. It also prints a
near-tie census of the reference run: how many steps had a top-2 margin small
enough for a tiny numeric difference to flip the argmax.

Generation recomputes the whole sequence each step (no KV cache), so every
run uses the same code path apart from what each check changes. That's slow
but simple. Brad: this script was written for you and not run by the job;
if it errors, that's a bug to fix together, not a result.
"""
import argparse
import copy

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

NAME = "HuggingFaceTB/SmolLM2-360M-Instruct"
DEFAULT_PROMPT = ("In about 120 words, explain to a new analyst why a churn "
                  "dashboard's numbers might not match the finance team's.")
FILLERS = [  # other people's requests sharing the batch
    "Summarise the plot of a heist film in three sentences.",
    "What is the difference between a list and a tuple in Python?",
    "Write a haiku about a late train.",
    "Give me five names for a bakery.",
    "Translate 'good morning, how are you?' into Spanish and French.",
    "Explain what a p-value is to a ten-year-old, in detail, with an example.",
    "List the planets in order from the sun.",
    "Draft a polite email declining a meeting on Friday.",
    "Why is the sky blue?",
    "Suggest a weekly workout plan for a beginner with no equipment.",
    "What are three common causes of a slow SQL query?",
    "Describe the water cycle.",
    "Write a limerick about a cat who learns to code.",
    "How do I convert Celsius to Fahrenheit?",
    "Give a short history of the printing press.",
]

ap = argparse.ArgumentParser()
ap.add_argument("prompt", nargs="?", default=DEFAULT_PROMPT)
ap.add_argument("--max-tokens", type=int, default=80)
ap.add_argument("--batch-sizes", default="8",
                help="semicolon-separated batch sizes for check 2 (max 16)")
ap.add_argument("--skip-precision", action="store_true")
ap.add_argument("--dtype", default="float32", choices=["float32", "bfloat16"],
                help="precision for checks 1-2; check 3 compares against the other one")
ap.add_argument("--device", default="cpu",
                help="cpu (default), mps (Apple GPU) or cuda. Batch effects may only show on a GPU.")
args = ap.parse_args()

tok = AutoTokenizer.from_pretrained(NAME)
DEV = args.device
# dtype must be explicit: without it this checkpoint loads as bfloat16.
DTYPE = getattr(torch, args.dtype)
OTHER = "bfloat16" if args.dtype == "float32" else "float32"
model32 = AutoModelForCausalLM.from_pretrained(NAME, dtype=DTYPE).to(DEV).eval()
END = {tok.eos_token_id, tok.convert_tokens_to_ids("<|im_end|>")}
PAD = tok.pad_token_id if tok.pad_token_id is not None else tok.eos_token_id


def encode(prompt):
    text = tok.apply_chat_template([{"role": "user", "content": prompt}],
                                   tokenize=False, add_generation_prompt=True)
    return tok(text, add_special_tokens=False).input_ids


def greedy(model, prompt_ids, fillers=()):
    """Greedy-decode prompt_ids as row 0 of a batch with the filler rows.

    Returns the output token ids, the float32 logits of row 0 at the first
    step, and the top-2 logit margin at every step.
    """
    out, margins, first = [], [], None
    for _ in range(args.max_tokens):
        rows = [prompt_ids + out] + list(fillers)
        width = max(len(r) for r in rows)
        ids = torch.full((len(rows), width), PAD, dtype=torch.long)
        mask = torch.zeros((len(rows), width), dtype=torch.long)
        for i, r in enumerate(rows):
            ids[i, :len(r)] = torch.tensor(r)
            mask[i, :len(r)] = 1
        with torch.no_grad():
            logits = model(input_ids=ids.to(DEV), attention_mask=mask.to(DEV)).logits
        row = logits[0, len(rows[0]) - 1].float().cpu()
        if first is None:
            first = row.clone()
        top2 = torch.topk(row, 2).values
        margins.append((top2[0] - top2[1]).item())
        nxt = int(row.argmax())
        if nxt in END:
            break
        out.append(nxt)
    return out, first, margins


def greedy_cached(model, prompt_ids, copies):
    """Greedy decode with a KV cache, `copies` identical rows, return row 0.

    This is how a server decodes: after the prompt, each step feeds one new
    token per request, so the batch size sets the shape of every matmul.
    Same return shape as greedy().
    """
    ids = torch.tensor([prompt_ids] * copies, device=DEV)
    past, out, margins, first = None, [], [], None
    for _ in range(args.max_tokens):
        with torch.no_grad():
            res = model(input_ids=ids, past_key_values=past, use_cache=True)
        past = res.past_key_values
        row = res.logits[0, -1].float().cpu()
        if first is None:
            first = row.clone()
        top2 = torch.topk(row, 2).values
        margins.append((top2[0] - top2[1]).item())
        nxt = int(row.argmax())
        if nxt in END:
            break
        out.append(nxt)
        ids = torch.full((copies, 1), nxt, device=DEV)
    return out, first, margins


def compare(label, ref, other):
    (a, la, ma), (b, lb, _) = ref, other
    print(f"=== {label} ===")
    print(f"  max |logit difference| at step 1: {(la - lb).abs().max().item():.3g}")
    split = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), None)
    if split is None and len(a) == len(b):
        print(f"  identical output ({len(a)} tokens)\n")
        return
    if split is None:
        split = min(len(a), len(b))
    print(f"  outputs split at output token {split + 1} of {len(a)}; "
          f"top-2 margin there in the reference run: {ma[split]:.3g}")
    before = tok.decode(a[max(0, split - 8):split])
    print(f"  ...{before!r}")
    print(f"     reference: {tok.decode(a[split:split + 20])!r}")
    print(f"     this run:  {tok.decode(b[split:split + 20])!r}\n")


prompt_ids = encode(args.prompt)
fillers = [encode(p) for p in FILLERS]
print(f"Prompt: {args.prompt!r}\nModel: {NAME}, greedy, up to {args.max_tokens} tokens, "
      f"device {DEV}, torch {torch.__version__}\n")

print("=== 0. Floating point is not associative (float32) ===")
a, b, c = (torch.tensor(x, dtype=torch.float32) for x in (0.1, 1e8, -1e8))
print(f"  (0.1 + 1e8) - 1e8 = {((a + b) + c).item()}")
print(f"  0.1 + (1e8 - 1e8) = {(a + (b + c)).item()}")
xs = torch.randn(100_000, generator=torch.Generator().manual_seed(0))
fwd, rev = xs.sum().item(), xs.flip(0).sum().item()
print(f"  sum of 100,000 numbers, two orders: {fwd!r} vs {rev!r} "
      f"({'same' if fwd == rev else 'different'})\n")

ref = greedy(model32, prompt_ids)
print(f"Reference run (alone, {args.dtype}):")
print(f"  {tok.decode(ref[0])!r}\n")
m = ref[2]
print(f"  near-tie census over {len(m)} steps: top-2 margin < 0.01 at "
      f"{sum(x < 0.01 for x in m)}, < 0.1 at {sum(x < 0.1 for x in m)}, "
      f"< 0.5 at {sum(x < 0.5 for x in m)}; smallest {min(m):.3g} "
      f"at output token {m.index(min(m)) + 1}\n")

compare("1. Run to run: alone again", ref, greedy(model32, prompt_ids))

for size in (int(s) for s in args.batch_sizes.split(";")):
    if size <= 1:
        continue
    compare(f"2. Batch: row 0 of a batch of {size}", ref,
            greedy(model32, prompt_ids, fillers[:size - 1]))

# 2b. The serving path: KV-cache decode, where batch size changes matmul shapes.
cached_ref = greedy_cached(model32, prompt_ids, 1)
compare("2b. Cached decode, alone, vs the reference above (code path only)", ref, cached_ref)
for size in (int(s) for s in args.batch_sizes.split(";")):
    if size <= 1:
        continue
    compare(f"2b. Cached decode: row 0 of {size} identical copies, vs cached alone",
            cached_ref, greedy_cached(model32, prompt_ids, size))

if not args.skip_precision:
    model16 = copy.deepcopy(model32).to(getattr(torch, OTHER))
    compare(f"3. Precision: {OTHER} instead of {args.dtype}", ref,
            greedy(model16, prompt_ids))
