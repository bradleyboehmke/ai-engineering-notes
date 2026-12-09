# Roadmap

Version 1. Stages are my private sequencing; the public site organizes pages by
theme. Order is a default, not a rule: if work needs a later stage sooner, move it.
Each stage suggests a tool. A tool lives in the repo its output goes to:
learning tools here, publishing tools in ds-ai-field-guide (ADR-0003).

Status values: `planned`, `learning`, `written`.

## Stages

Each stage covers one theme. The theme slug is used in page metadata, in
`learning/<theme>/`, and as the `theme:<slug>` issue label.

| Stage | Theme (slug) | Core concepts | Suggested tool (repo) | Contrast prototype (open data) | Status |
|---|---|---|---|---|---|
| 1 | LLM mechanics for builders (`llm-mechanics`) | Tokens, context windows, sampling, non-determinism, caching, cost | Term auto-linker (field guide) | Token and cost budget for a typical analytics question | learning |
| 2 | Building with model APIs (`model-apis`) | Structured output, tool calling, streaming, prompt and context design | `/define`: I draft a term, the agent challenges it and helps me edit and link it (field guide) | Classify line items into a spend taxonomy | planned |
| 3 | Evals (`evals`) | Datasets, code-based and model-based graders, error analysis, regression checks in CI | Graders for `/define` output (field guide) and radar picks (here) | Golden questions with answers computed from the data | planned |
| 4 | Context engineering and retrieval (`context-and-retrieval`) | Embeddings, search, RAG, memory, semantic layers | Q&A over my own Studies and learning records (here) | Text-to-SQL over a semantic layer (structured retrieval) | planned |
| 5 | Agents (`agents`) | Agent loop, tools, MCP, skills, subagents, sandboxing, long-running work | `/radar`: weekly curation of posts and papers into `inbox/` (here) | Analyst agent with query tools | planned |
| 6 | Production (`production`) | Tracing, latency and cost, prompt injection and security, deployment as services | Tracing and cost tracking for the Study job and radar; `/review` for spaced repetition (here) | Access control; guarding against invented numbers | planned |

## Themes without a stage

Learned alongside the stages rather than in sequence.

| Theme (slug) | What it covers | Output |
|---|---|---|
| AI-assisted engineering (`ai-assisted-engineering`) | Working with coding agents: specs, handoffs, review | Practiced by building this repo; pages on what worked |
| Leading AI engineering teams (`leading-teams`) | Cross-cutting leadership: scoping, team standards, reviewing agent-written code, build versus buy | Leader pages that don't belong to a single theme |

Leader material tied to one theme (e.g. eval-driven planning) belongs to that
theme, not to `leading-teams`.

## Definition of done for a stage

1. Every Study on the theme's path is closed (its learning record and my
   experiment output merged), from cited primary sources.
2. The checkpoint drafts are written by me in `learning/<theme>/drafts/`.
3. The stage's suggested tool is filed as an issue in the repo it belongs to.

Building the tool and writing up for the field guide are tracked separately:
each write-up starts from a "Write up: <topic>" issue in ds-ai-field-guide that
links the Studies and learning records it draws on.

## How learning runs

A scheduled job (`docs/agents/study-job.md`) writes at most one Study a day for
the stage marked `learning`, from that theme's `PATH.md`. When a path runs out,
it stops: I plan the next theme's path in a `/teach` session and mark that
stage `learning`.

## Before Stage 1: site skeleton

A live site skeleton on GitHub Pages
(<https://bradleyboehmke.github.io/ai-engineering-notes/>): one sample page of each type; the Path,
Theme, Recent, and Type views working from metadata; a link checker in CI; and
a Start Here page. Out of scope: the auto-linker, the radar, `/define`,
`/review`, and real learning content beyond the sample pages.

## Radar additions

New concepts the radar surfaces get added here as rows or as planned topics
under an existing theme, with a one-line reason tied to `MISSION.md`.
