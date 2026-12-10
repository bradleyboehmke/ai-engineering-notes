---
status: accepted
date: 2026-12-09
---

# Learning happens here; publishing moves to ds-ai-field-guide

This repo stops being a published site and becomes the place where I learn.
ds-ai-field-guide already planned to take this repo's content as its
`ai-engineering` path (its ADR 0001 and `MIGRATION_PLAN.md`), so keeping both
would publish the same subject in two places. From now on, write-ups for other
people are drafted in the field guide, and this repo holds Studies, learning
records, experiments and my rough drafts. This supersedes the "Form" and
"Content types and folders" sections of ADR-0001.

How learning works now (#21):

- **A scheduled job writes one Study a day at most**, from the next row of the
  theme's `PATH.md`, adapted to the last learning record. It writes nothing
  while the previous Study is open, so lessons keep adapting and no backlog
  builds up. Instructions: `docs/agents/study-job.md`.
- **Each Study arrives as a PR plus a private claude.ai artifact.** The repo
  file is the source, and the artifact is the copy I read on my phone. My
  questions go in artifact comments, and their answers go into the learning
  record. A Study closes when its PR merges with my learning record and my
  experiment output.
- **The job never runs experiments.** Every result in a Study comes from my
  own run.
- **Term and page drafts go in `learning/<theme>/drafts/`.** "I draft first"
  covers those drafts here. *Amended 2026-12-10:* it no longer covers the
  write-ups in the field guide, where an agent drafts from my direction and I
  review (ds-ai-field-guide decision 11, issue #29). Writing definitions here
  is how I check my understanding; the field guide write-up is the polished
  version.
- **Each tool lives where its output goes.** Learning tools (the Study job, the
  radar, `/review`) stay here. Publishing tools (the auto-linker, `/define`,
  graders for write-ups) are built in the field guide.
- **The site, dictionary, views and their checks stay until the field guide
  migration moves the dictionary terms,** then they retire. Nothing new is
  published here meanwhile.

## Considered options

- **Keep publishing here and migrate later, as planned.** Rejected: every new
  term written here would have to be migrated again, and readers would find
  two sites on one subject.
- **Keep the site for raw learning material** (Studies and experiments).
  Rejected: agent-written teaching material isn't something I want to publish,
  and it would compete with the field guide.
- **A new lesson every day regardless of progress.** Rejected: the next lesson
  could no longer adapt to the previous record, and missed days would pile up.
- **Build every tool in the field guide.** Rejected: a learning tool that
  lives there but writes into this repo splits one tool across two repos.
