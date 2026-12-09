# Lesson 6 done: Model tier drafted from his own five-task run

Brad ran `tiers_api.py` twice on 2026-11-28 and drafted Model tier as a claude.ai artifact (https://claude.ai/artifact/Uk6ykFVi61XnPApt1jbXJL). After one review round it's ready to convert to `dictionary/model-tier.qmd`. Model selection is covered inside this entry, which fits his preference for fewer, broader pages. This is the last of Checkpoint 1's eight terms.

**He shaped the experiment himself.** After the first run, every config passed all three tasks. He saw the ceiling effect and asked for harder tasks. He brought a scheduling prompt he had written with ChatGPT, and asked for its optimum to come from a real solver, using a solve offline, save to JSON, then grade workflow. The second run separated the tiers: on the schedule task, Haiku 5.5 hit the 16K token cap 6 of 6 times, while Opus 5.5 reached the optimal day 12 6 of 6 times. Haiku at high effort passed orders 1 of 3.

**Solid**: tier and effort as two dials (rung multiplies the price of every token; effort changes how many); cost per correct answer and its hidden assumption that you can detect failure; what doesn't separate current tiers (window, output cap), with the OpenAI cutoff exception he found himself; the three-sample limits callout; his own check of the calculator's maths; the leader questions, including watching the stop reason.

**Corrected in review**:
- *Evidence vs claim (third entry in a row)*: four places read the schedule result as "effort has a ceiling" or "needed the bigger rung", though every Haiku call was cut off at the cap. Softened to "didn't reach an answer within the 16,000-token cap". He chose to soften rather than run a 64K test.
- *Inference beyond the data*: "took the wrong runner-up" and "systematic slip" became "got the wrong answer twice". The final line can't tell those explanations apart.
- *Definition vs body*: effort is now "steers how much the model spends thinking and, therefore, how much it outputs".
- *Overclaims*: "effort works on all models" became "becoming more common in newer models". He removed a wrong claim that OpenAI's two pages list different prices, and a sentence about cutoff dates that didn't hold for these models.
- *Tokenizer assumption*: the calculator applies Opus's input-token counts to Haiku. He kept it, with a footnote linking to Tokenizer.

**Implications**: the "what does your data actually show?" question keeps catching overclaims, so keep asking it. Brad brings eval instincts unprompted (ceiling effect, solver-verified ground truth), so lessons 7–8 can hand him the experiment design. Lesson 8 can open with his own run-to-run differences. Lesson 14's cost-lever ranking can reuse this run, and lesson 15 can pick up the open question of whether Haiku would finish with a 64K cap, which is a latency trade-off.
