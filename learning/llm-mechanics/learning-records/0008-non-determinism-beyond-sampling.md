# Study 8 done: temperature 0 isn't reproducible, and his runs show how little a clean streak proves

Brad worked through Study 0008, ran the experiments, and the topic went into the field guide's Non-determinism lesson (`paths/ai-engineering/nondeterminism.qmd` in ds-ai-field-guide), published before this record was written. Put together with him on 2026-12-23 from the committed runs, that lesson, and his answers in chat. His predictions weren't written down before the runs. The Study's artifact had no comments.

**His results**:
- *Hosted* (Sonnet 4.6, T = 0, API version 2023-06-01; replies in `experiments/nondeterminism_runs.jsonl` and `experiments/nondeterminism_runs_parallel.jsonl`): 20 calls one at a time, then 50 calls 10 at a time, gave 1 distinct reply (352 output tokens). A ~700-word version gave 1 distinct reply in 25 calls (962 output tokens). No splits in 95 calls.
- *Local* (SmolLM2-360M-Instruct, greedy, 80 tokens; recorded in the field guide lesson): the same request alone was identical twice on every setup. Alone vs a batch of 8 split at output token 23 on his Mac's GPU in bfloat16, where "to" and "revenue" tied at 20.625 alone and "revenue" won 20.75 to 20.625 in the batch. There was no split on the Mac in float32, on its CPU, or on Colab's CPU. A Colab T4 split at the same token, the other way round.
- *From the Thinking Machines post* (as cited in the lesson): 80 distinct completions in 1,000 at T = 0, all sharing the first 102 tokens. Batch-invariant kernels made all 1,000 match, in 42 s instead of 26 s.
- *Not recorded*: the Haiku 5.5 contrast run and the optional OpenAI run.

**What surprised him**: not the 20 of 20 identical replies, which he thought fit the low variation he remembered from the article. He had expected to see more variation on GPUs/TPUs.

**His explanation, verbatim**: "although temperature controls sampling within the model, even setting it to zero doesn't eliminate variability in the responses. This is because how the probabilities are being summed across different batches and minor differences in the order of batch sums creates minor differences due to computer bit properties."

**Solid**: T = 0 doesn't make replies reproducible, and the cause is the order of floating-point additions, which batching changes, not leftover randomness.

**His question**: is variation more likely the longer the input prompt is?
**Answer**: the length that matters in this argument is the *output*. Every generated token is another chance at a near-tie, and one flip changes everything after it. Input length adds no such steps. What the prompt asks for matters more: an open-ended request leaves more near-ties than one with a dominant answer. None of his runs varied input length, so an effect there is untested, and the output-length effect is reasoning, not something his data shows (the 962-token replies didn't split either).

**Corrected in review**:
- The "3%" isn't the article's figure. It's the rule-of-three ceiling from his own 95 clean calls. The article's figure is 80 distinct in 1,000 (8%), on another model and prompt.
- 1 distinct reply in 20 means 0 splits, not a 1-in-20 variation rate. 20 clean calls only put the split rate below about 14% (95% confidence).
- The hosted calls already ran on the provider's hardware, not his machine. His GPU expectation did hold locally: only GPU setups split.
- Sums aren't taken across the requests in a batch. The batch size changes how the sums inside *his own* request are split up and ordered, and those sums produce logits, before any probabilities.
- His first explanation stopped before the last two steps: a tiny difference only matters at a near-tie, and one flipped token then changes the rest. Asked how a last-digit difference becomes a different reply, he added the cascade, verbatim: "The reason the last digit is important because if it changes the token then all other tokens will be influenced by this change which can lead to a completely different direction the response goes". He also agreed that longer responses make ties more likely, but hasn't yet said in his own words that the flip needs a near-tie.

**Verdict on the claim left open in Study 0007**: "temperature 0 is deterministic" is false as a guarantee for hosted inference. His local split shows the mechanism; his hosted runs are a null result that neither proves nor rules out splits on Claude.

**Implications**: he has the cascade, so Study 0009 needs only a quick recall question on why most last-digit differences change nothing (the near-tie condition). Keep pressing on what a count can show (distinct replies vs split rate, a bound vs an estimate): 0009 has him label failures from small samples. Reuse "consistent isn't correct" (greedy "Sydney" 20/20 in the field guide's Sampling lesson) as the bridge to hallucination. For Checkpoint 2, his "Why outputs vary" draft should separate sampling variation from batch variation and cover all four steps.
