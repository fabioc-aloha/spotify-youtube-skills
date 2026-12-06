# Authoring Claude Skills

A condensed guide to creating Agent Skills, distilled from the longer
tutorials this repo used to carry. The two skills in this repo
(`spotify-api/`, `youtube-api/`) are working examples. The full format
specification is in [agent-skills-spec.md](agent-skills-spec.md), and
`examples/` holds pattern write-ups for common skill shapes.

Tooling: `tools/init_skill.py` scaffolds a new skill,
`tools/validate_skill.py` checks structure and frontmatter, and
`tools/package_skill.py` builds a distributable package.

## What a skill is

A skill is a folder that teaches Claude a specialized workflow: a required
`SKILL.md` with YAML frontmatter (name, description) plus optional bundled
resources.

```
skill-name/
├── SKILL.md          # required: frontmatter + instructions
├── scripts/          # optional: executable code Claude runs
├── references/       # optional: docs Claude reads on demand
└── assets/           # optional: templates and files used in output
```

Skills load by progressive disclosure, which should shape how you write:

1. Metadata (name and description, about 100 words) is always in context and
   decides whether the skill triggers. Write the description for selection:
   what the skill does and when to use it.
2. SKILL.md (keep under about 500 lines) loads when the skill triggers.
3. References and scripts load or run only when needed. Scripts execute
   without entering context at all.

Do not add a README, changelog, or install guide inside a skill folder.
Everything Claude needs belongs in SKILL.md or references/.

## Principles

- **Concise is key.** The context window is shared with the system prompt,
  the conversation, and other skills. Add only what Claude does not already
  know. Prefer a short example over a paragraph of explanation.
- **Match freedom to fragility.** Give text guidance when many approaches
  are valid, pseudocode with parameters when a pattern should be followed,
  and an exact script when the operation is fragile or must be consistent.
- **One home per fact.** A workflow lives in SKILL.md, endpoint detail in
  references/, logic in scripts/. Duplicated documentation drifts; this repo
  spent its 1.0 release removing duplicates that had already diverged.
- **Describe capabilities honestly.** If the underlying API removes a
  feature, the skill docs must lose it in the same change. A capability list
  that promises dead endpoints teaches the model to fail confidently.

## The creation process

1. **Understand with concrete examples.** List real requests the skill
   should handle ("make a playlist of Radiohead songs", "what is playing
   now?"), the variations, and the constraints (rate limits, auth, quota).
2. **Plan the resources.** Decide what becomes a script (repeated,
   deterministic code), what becomes a reference (detail consulted on
   demand), and what stays as SKILL.md prose. Sketch a feature matrix:
   use case, trigger phrase, resources needed.
3. **Scaffold.** `python tools/init_skill.py my-skill --path ./` creates the
   folder and a template SKILL.md.
4. **Write the scripts first.** Implement and test the deterministic parts
   before writing prose around them. Handle credentials through environment
   variables or a `.env` file, never literals.
5. **Write SKILL.md.** Overview, core capabilities, quick start with a
   runnable example, the common workflows in the order users ask for them,
   and pointers to references for depth.
6. **Validate and package.** `python tools/validate_skill.py ./my-skill`,
   fix what it flags, then `python tools/package_skill.py ./my-skill`.

## Planning template

From the old workbook, the questions worth answering before writing code:

- Skill name (lowercase, hyphens) and one-sentence purpose
- Five example user requests, verbatim style
- For each: what Claude must know, call, or read to complete it
- Constraints: auth model, rate limits or quota, network access, cost
- Resources: scripts to write, references to include, assets to bundle
- Out of scope: what the skill deliberately will not do

## Patterns

Four shapes cover most skills (see `examples/` for longer write-ups,
including document processing and multi-domain variants):

- **API client wrapper** (both skills in this repo): a tested client in
  scripts/, a thin SKILL.md with workflows, endpoint detail in references/.
- **Guide with references**: prose-led skill where SKILL.md carries the
  workflow and references/ holds the deep material.
- **Domain organization**: one folder per domain under references/ when a
  skill spans distinct areas.
- **Workflow with templates**: assets/ holds output templates the skill
  fills in.

## Checklist

- Frontmatter name matches the folder name; description says what and when.
- Every capability named in SKILL.md exists in the code today.
- Quick start example actually runs.
- No credentials, tokens, or personal data anywhere in the folder.
- validate_skill.py passes.
