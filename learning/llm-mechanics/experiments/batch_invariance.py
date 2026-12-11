"""Same input, different batch size: does your row's answer change?

Usage: python batch_invariance.py                      # default prompt, float32
       python batch_invariance.py --dtype bfloat16      # the precision the weights ship in
       python batch_invariance.py "Your prompt" --batches "1;3;8;32" --gen-batches "1;8"

Runs offline on SmolLM2-360M-Instruct (the lesson 4 model, already cached).
No sampling anywhere: everything here is greedy (temperature 0).

Three parts, each asking the question Study 0008 is about. A hosted model
serves your request inside a batch with other people's requests, and the
batch size depends on load. If a kernel's arithmetic depends on the batch
size, your row's numbers depend on other people's traffic.

1. Arithmetic. Python floats summed in two orders, then one matrix multiply:
   row 0 computed alone (a[:1] @ b) vs row 0 computed inside a batch
   ((a[:B] @ b)[:1]). Prints the largest difference for each B.
2. Logits. The same prompt repeated B times as identical rows. Row 0's
   next-token logits are compared with the batch-of-1 run: the largest
   difference, whether the argmax changed, and the gap between the top two
   logits (a difference bigger than that gap would flip greedy decoding).
3. Greedy text. Row 0 decoded greedily for --max-tokens tokens at each batch
   size in --gen-batches, compared with batch 1: the first position where
   the text diverges, if it does.

Your CPU may well give zero differences everywhere: CPU kernels often pick
the same reduction order for every batch size at these shapes. That is a
result too. The hosted run (nondeterminism_api.py) is the real test. Takes
about 1 to 3 minutes; the 32-row logits pass is the slow part.
"""
import argparse

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

NAME = "HuggingFaceTB/SmolLM2-360M-Instruct"
DEFAULT_PROMPT = ("Explain to a new analyst, in about 100 words, why customer "
                  "churn is hard to predict.")

ap = argparse.ArgumentParser()
ap.add_argument("prompt", nargs="?", default=DEFAULT_PROMPT)
ap.add_argument("--dtype", choices=["float32", "bfloat16"], default="float32")
ap.add_argument("--batches", default="1;2;4;8;16;32", help="batch sizes for parts 1 and 2")
ap.add_argument("--gen-batches", default="1;4;8", help="batch sizes for part 3")
ap.add_argument("--max-tokens", type=int, default=60)
args = ap.parse_args()

DTYPE = getattr(torch, args.dtype)
BATCHES = [int(x) for x in args.batches.split(";")]
GEN_BATCHES = [int(x) for x in args.gen_batches.split(";")]
torch.set_grad_enabled(False)

# ---- Part 1: arithmetic -------------------------------------------------------
print("Part 1: arithmetic\n")
print(f"  (0.1 + 1e20) - 1e20 = {(0.1 + 1e20) - 1e20}")
print(f"  0.1 + (1e20 - 1e20) = {0.1 + (1e20 - 1e20)}")

g = torch.Generator().manual_seed(0)
a = torch.randn(max(BATCHES), 2048, generator=g).to(DTYPE)
b = torch.randn(2048, 2048, generator=g).to(DTYPE)
alone = a[:1] @ b
print(f"\n  Matrix multiply, {args.dtype}, row 0 alone vs inside a batch of B:")
for B in BATCHES:
    diff = ((a[:B] @ b)[:1].float() - alone.float()).abs().max().item()
    print(f"    B={B:>3}: largest difference {diff:.3g}")

# ---- Part 2: logits -----------------------------------------------------------
tok = AutoTokenizer.from_pretrained(NAME)
model = AutoModelForCausalLM.from_pretrained(NAME, dtype=DTYPE).eval()
END = {tok.eos_token_id, tok.convert_tokens_to_ids("<|im_end|>")}
ids = tok.apply_chat_template([{"role": "user", "content": args.prompt}],
                              add_generation_prompt=True, return_tensors="pt")
if not torch.is_tensor(ids):          # some versions return a BatchEncoding
    ids = ids["input_ids"]

print(f"\nPart 2: next-token logits, {args.dtype}, prompt {ids.shape[1]} tokens, "
      f"identical rows\n")
base = model(ids).logits[0, -1].float()
top2 = torch.topk(base, 2)
gap = (top2.values[0] - top2.values[1]).item()
print(f"  Batch 1: top token {tok.decode(top2.indices[0])!r}, "
      f"runner-up {tok.decode(top2.indices[1])!r}, gap {gap:.4g}")
for B in BATCHES[1:] if BATCHES[0] == 1 else BATCHES:
    row0 = model(ids.repeat(B, 1)).logits[0, -1].float()
    diff = (row0 - base).abs().max().item()
    same = row0.argmax().item() == base.argmax().item()
    print(f"    B={B:>3}: largest logit difference {diff:.3g}   argmax "
          f"{'same' if same else 'CHANGED'}")


# ---- Part 3: greedy text ------------------------------------------------------
def greedy(B):
    """Decode row 0 greedily with B identical rows, using the KV cache."""
    batch = ids.repeat(B, 1)
    out = model(batch, use_cache=True)
    past, logits, row0 = out.past_key_values, out.logits[:, -1], []
    for _ in range(args.max_tokens):
        nxt = logits.argmax(-1, keepdim=True)        # greedy, every row
        row0.append(nxt[0, 0].item())
        if row0[-1] in END:
            break
        out = model(nxt, past_key_values=past, use_cache=True)
        past, logits = out.past_key_values, out.logits[:, -1]
    return row0


print(f"\nPart 3: greedy text, up to {args.max_tokens} tokens, row 0\n")
ref = greedy(1)
print(f"  Batch 1: {tok.decode(ref, skip_special_tokens=True)!r}\n")
for B in GEN_BATCHES:
    if B == 1:
        continue
    got = greedy(B)
    if got == ref:
        print(f"    B={B:>3}: identical to batch 1")
        continue
    k = next((i for i, (x, y) in enumerate(zip(ref, got)) if x != y), min(len(ref), len(got)))
    print(f"    B={B:>3}: diverges at token {k}: batch 1 has "
          f"{tok.decode(ref[k:k + 3])!r}, B={B} has {tok.decode(got[k:k + 3])!r}")
    print(f"           shared prefix: {tok.decode(ref[:k], skip_special_tokens=True)[-60:]!r}")
