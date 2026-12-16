# scccy-skills

Reusable agent skills for turning ideas into work that can be checked. The first release is draft-only: it doesn't write to Jira.

| Skill | Input | Output |
| --- | --- | --- |
| [jira-idea-intake](.agents/skills/jira-idea-intake/SKILL.md) | A Jira Idea or a rough request | An Epic draft with acceptance evidence, or one clarification question |

## Try it in Codex

Clone or open this repository as a Codex workspace. The skill lives under [the repository skill directory](https://learn.chatgpt.com/docs/build-skills), `.agents/skills/`. Invoke it explicitly, for example:

> $jira-idea-intake Triage this Idea: “Make monthly reports easier to use.”

To use it in another workspace, copy the single `jira-idea-intake` directory into that workspace's `.agents/skills/`. Updating a copied directory is separate from pulling new commits into a clone of this repository.

## Scope

Epic → Story and Story → Task planning are not included yet. Examples are fictional. This repository contains no company-specific Jira configuration.

## Inspiration

- [Matt Pocock's agent skills](https://github.com/mattpocock/skills): clarify the decisions that affect the work.
- [Lauren Tan's pstack](https://github.com/cursor/plugins/blob/main/pstack/README.md): make acceptance observable and evidence-based.

This implementation is written independently; it does not bundle either upstream.
