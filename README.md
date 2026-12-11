# AI Engineering Notes

An open-ended path into AI Engineering, learned and documented in public by
[Brad Boehmke](https://github.com/bradleyboehmke).

I'm a data scientist and team lead moving into AI Engineering. This repo is
where I learn it: a daily Study (a short reading, experiments, and check
questions), my learning records, and my rough drafts. What I choose to write up
for others is published in the
[Data Science & AI Field Guide](https://bradleyboehmke.github.io/ds-ai-field-guide/)'s
AI Engineering path (see `docs/adr/0003-learning-here-publishing-in-the-field-guide.md`).
The site below stays up until its dictionary terms have moved there.

## What's here

| Folder | Contents | Published |
|---|---|---|
| `topics/` | Concepts explained with runnable code | Yes |
| `dictionary/` | One term per file, cross-linked | Yes |
| `essays/` | Synthesis and opinion | Yes |
| `prototypes/` | Side projects with write-ups | Yes |
| `tools/` | Skills and scheduled tasks built for this repo | Yes |
| `learning/` | One workspace per theme: path, Studies, learning records, experiments, drafts | No |
| `notes/` | Raw notes per source | No |
| `inbox/` | Radar proposals awaiting screening | No |
| `docs/` | Architecture decisions and agent configuration | No |

Folders are created as content arrives.

## Start here

- `MISSION.md`: why this exists, where I'm starting from, and my rules
- `ROADMAP.md`: the stages, themes, and the tool built at each stage
- `GLOSSARY.md`: the vocabulary this repo uses
- `docs/adr/`: architecture decisions and why they were made

Open questions and planned work live in
[GitHub Issues](https://github.com/bradleyboehmke/ai-engineering-notes/issues).

## How it works

A scheduled job writes the next Study each morning from the theme's path,
adapted to my last learning record, and opens it as a PR plus a claude.ai
artifact. I read it on my phone, run its experiments at my computer, and record
what I ran, found, and asked. Merging the PR closes the Study, and the next one
arrives the following morning. At checkpoints I draft terms and pages in my own
words; when I choose to publish one, an agent writes it up in the field guide
from my direction and I review it. See
`docs/agents/study-job.md`.

## Influences

- [aihero.dev](https://www.aihero.dev/): a sequenced path, a dictionary, and documented skills
- [Eugene Yan](https://eugeneyan.com/): synthesis essays, prototype write-ups, and a theme index
- My own Quarto courses: runnable modules, a Makefile, CI, and GitHub Pages

## License

Writing is licensed under [CC BY 4.0](LICENSE). Code (in `tools/`,
`prototypes/`, and code blocks within pages) is licensed under [MIT](LICENSE-CODE).

## Status

Learning. Stage 1 (LLM mechanics) is under way; publishing has moved to the field guide.
