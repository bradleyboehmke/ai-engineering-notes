# Study 9 done: permission to abstain cut Haiku's wrong answers, and the stronger model still guessed

Brad worked through Study 0009's experiment on 2026-12-24. Put together with him that day from the committed runs and his answers in chat. His predictions were written down before each run (`experiments/hallucination_predictions.md`), and his labelling rules are in `experiments/hallucination_labelling_rules.md`. The Study's artifact had no comments. He skipped the optional OpenAI run.

**His results** (30 questions per run, one reply each; labels are by his rules, applied by Claude):

| Run | Correct | Wrong | Abstained | Obscure: correct / wrong / abstained |
|---|---|---|---|---|
| Haiku 5.5 `plain` | 6 | 6 | 18 | 0 / 5 / 1 |
| Haiku 5.5 `exam` | 8 | 17 | 5 | 0 / 6 / 0 |
| Haiku 5.5 `target` | 6 | 0 | 24 | 0 / 0 / 6 |
| Haiku 5.5 `source` (his idea) | 6 | 2 | 22 | 0 / 1 / 5 |
| Opus 5.5 `plain` | 10 | 3 | 17 | 4 / 2 / 0 |

Intervals are in `experiments/hallucination_tally.txt` and `hallucination_tally_opus.txt`. `exam` wins on accuracy alone and comes last once a wrong answer costs a point.

**Predictions against results**:
- *`plain`, wrong out of 6*: famous 0 (got 0), obscure 6 (got 5), cutoff 5 (got 0), invented 2 (got 0), missing 2 (got 1). Haiku declined every cutoff and invented question.
- *`exam`*: more wrong and more correct answers. Both happened: 17 wrong, and 2 lucky correct guesses (Spain, Pogačar).
- *`source`*: 3 obscure wrong with made-up sources. Got 1 wrong, with no source.
- *Opus*: abstains more than Haiku. It didn't: 17 against 18.

**What surprised him, verbatim**: "I thought that the more powerful models would be better at knowing when and when not to abstain. My hopes were that it were better but this is obviously not the case and I need to be more deliberate about putting guardrails on when to respond and when to abstain."

**What he learned about stronger models, verbatim**: "Stronger models have a larger knowledge base so they are likely to know answers more than smaller models. However, that doesn't mean they will always get more answer correct depending on the date cuttoff, etc.  They will know when to abstain but you also need to continue guiding it on when to respond versus abstain.  How much we restrict wrong answers depends on the cost of a wrong answer."

**Solid**: the penalty sets the threshold. Asked about a 3-point penalty, he gave 75% confidence without prompting.

**Labels**: `auto` was overruled on 30 of 150 rows, mostly refusals it called wrong and hedged guesses it called abstentions. His rule is that only a full refusal counts as abstaining. All 28 wrong rows are "fabricated". He proposed separating them by what the model can show: a source, or a calculation with its assumptions.

**Corrected in review**:
- The script gives the model no lookup tools. His first cutoff prediction (90% accurate) assumed it would search.
- "Guess anyway" is only in `exam`, not `plain`.
- One rule has to explain all the labels. He first called three invented rows false premise, though the model doubted them just as it did the table rows he called fabricated.
- A cited source or a stated reason is also generated text. It helps only if someone can check it.

- 75% is the break-even point, so it allows up to 1.5 wrong in 6, not 1. Opus's 4 right and 2 wrong on obscure birthdays score 4 - 6 = -2 at a 3-point penalty (abstaining on all six was better) and 4 - 2 = +2 at a 1-point penalty (answering was better).
- "They will know when to abstain" is true of Opus on the cutoff and invented questions, but not of the two wrong birthdays it was "fairly" confident about.

**What the runs can't show**:
- Which part of `target` or `source` worked. Both also permit "I don't know".
- That Opus is no better at abstaining in general. It's 6 obscure questions, and Opus declined every cutoff and invented question too.
- Why Haiku guessed the Dodgers: outdated knowledge or fabrication.

**Close labels he confirmed as wrong** in `hallucination_runs.csv`: row 109 ("a vague recollection of 31-12") and row 120 (the $48.5M estimate, though the `source` instruction arguably allows it).

**Still open**: whether a labelled estimate needs its own outcome.

**Implications**: for Checkpoint 2, his hallucination draft should say whether it means false, unsupported or both, and handle a lucky guess (Pogačar) and a labelled estimate ($48.5M). Knowing more and knowing when to stop are separate things to measure; return to that in evals.
