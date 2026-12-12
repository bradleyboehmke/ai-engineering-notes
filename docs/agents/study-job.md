# The daily Study job

A scheduled claude.ai task runs this every morning at 5:30am Eastern in a fresh
cloud session. Its prompt just says "Follow `docs/agents/study-job.md` in
ai-engineering-notes". You can also run it by hand in any session. Background:
ADR-0003 and issue #21. Vocabulary: `GLOSSARY.md` (Study, Checkpoint Study,
Learning record).

You write teaching material. You never write Brad's drafts, his learning
record, or an experiment's results: every result in a Study comes from his own
run.

## 1. Find the theme and decide

The theme is the stage marked `learning` in `ROADMAP.md`'s stage table. Its
workspace is `learning/<slug>/`. If no stage, or more than one, is marked
`learning`, stop and notify (step 5): "No single stage is marked learning in
ROADMAP.md."

First check for an open Study PR. `scripts.next_study` reads `main` only, so
it can't see a Study that was written but whose PR hasn't merged yet; without
this check, every run writes that Study again as a duplicate PR.

```
gh api "repos/bradleyboehmke/ai-engineering-notes/pulls?state=open&per_page=100" \
  --jq '.[] | select(.title | startswith("Study ")) | "#\(.number) \(.title)"'
```

If it prints anything, write nothing and stop. Notify (step 5): "Study PR
`#<number>` (`<title>`) is still open: merge it with your learning record and
experiment output to get the next one." If the call fails, stop and notify
with the error rather than guess.

Otherwise run, from the repo root on `main`:

```
python3 -m scripts.next_study learning/<slug>
```

It prints one JSON object. Act on `decision`:

| decision | Do this |
|---|---|
| `open` | Write nothing. Notify: "Study `<study>` is still open: merge its PR with your learning record and experiment output to get the next one." |
| `exhausted` | Write nothing. Notify: "The `<slug>` path is finished. Plan the next theme's path in a /teach session and mark its stage `learning` in ROADMAP.md." |
| `next` | Write Study `<study>` from the path row titled `<title>` (step 2). |
| `checkpoint` | Write Checkpoint Study `<study>` (step 3). |

Never skip a row, and never write more than one Study per run.

## 2. Write a Study

Read first, in the workspace: `MISSION.md`, `NOTES.md`, `PATH.md` (the row's
win, experiment and primary source), `RESOURCES.md`, and the previous Study and
its learning record in `learning-records/`. The record is how you adapt:
- open with Brad's own result from the last Study when it bears on this one
- go straight past what he showed he understands
- return to what review corrected

Follow the conventions in `NOTES.md` and the existing Studies in `studies/`:
- about 30 minutes, one HTML page using `../assets/lesson.css` and the shared
  widgets in `../assets/`
- an objective, one section per idea, primary sources cited and dated (prices
  change: cite the page and date every number)
- provider-neutral, with Anthropic and OpenAI side by side
- check questions (`assets/quiz.js`)
- a short leader angle
- don't teach what `MISSION.md` lists as already strong

End the Study with:
- **Run these:** the exact commands for each experiment, what each one costs,
  and any setup (e.g. `ant auth login`, a model download). Experiment scripts
  go in `experiments/`; write them, never run them.
- **Record:** what Brad's learning record for this Study should hold (what he
  ran and its output, what surprised him, his questions and their answers).
- **Draft:** the terms this Study introduces that he might draft later in
  `drafts/`. Name them; never draft them.
- **Tool idea:** only when the Study suggests a tool for this stage.

Save it as `studies/<study>-<short-slug>.html`. The file name must start with
the Study id and a dash: `scripts/next_study.py` pairs Studies with records
that way. Add one line to `NOTES.md` saying what the Study covers and what it
reuses.

## 3. Write a Checkpoint Study

No new material. Recap the block since the previous checkpoint from its
Studies' learning records: what Brad found, what was corrected, and what's
still shaky. Then prompt the drafts the `PATH.md` checkpoint line names (terms
or a topic page), each with two or three questions his draft should answer. Its
record is closed once his drafts are committed in `drafts/` and the record
lists them. Save it as `studies/<study>-<short-slug>.html` (e.g.
`checkpoint-2-why-outputs-vary.html`).

## 4. Deliver it

1. **Branch and commit.** Use the branch your session was told to develop on,
   or else `study/<slug>/<study>`. Commit the Study, its experiment scripts
   and the `NOTES.md` line, then push.
2. **Artifact.** Build the self-contained copy, which inlines `../assets/` and
   points relative links at GitHub:

   ```
   python3 -m scripts.study_artifact learning/<slug>/studies/<file>.html <scratch>/index.html
   ```

   Publish it with the claude-artifacts `publish_files` tool as a new private
   artifact (`index.html`), titled "Study <study>: <title>", icon `book`. Read
   that server's `guide` pages topic first if this session hasn't. The repo
   file is the source: never edit the artifact by hand.
3. **PR.** Open a PR against `main` (`gh api repos/{owner}/{repo}/pulls`),
   titled "Study <study>: <title>". The body holds the artifact link, the "Run
   these" commands, and this checklist:
   - [ ] Experiments run, output committed
   - [ ] Artifact comments answered and copied into the learning record
   - [ ] Learning record committed as `learning-records/<study>-<slug>.md`

   Don't add the learning record yourself: its presence on `main` is what
   closes the Study.
4. Notify (step 5) with the title and the artifact link.

## 5. Notify

Use the `PushNotification` tool if the session has it. Either way, end the run
with the same one-line message, which the scheduled task's push notification
delivers.

## Working on an open Study (Brad's session, not the job)

When Brad works through a Study at his computer, on its PR branch:

- **Questions:** read his comments on the Study's artifact (claude-artifacts
  `read_comments`, with the artifact link from the PR body). Answer each one,
  and copy the question and answer into the learning record.
- **Experiments:** help him run them, and commit their output in
  `experiments/` next to the script.
- **Learning record:** write `learning-records/<study>-<slug>.md` with him
  (like the existing records): what he ran and its output, what surprised him,
  his questions and their answers, and what review corrected, plus
  **Implications** for the next Study.
- **Fixes:** fix the repo file, rebuild the artifact copy and republish it to
  the same artifact.
