# scccy-skills

[中文审计版：Jira Idea 分流](docs/zh-CN/jira-idea-intake.md)（仅供人工审阅，不参与安装）

Reusable agent skills for turning ideas into work that can be checked. The first release is draft-only: it doesn't write to Jira.

| Skill | Input | Output |
| --- | --- | --- |
| [jira-idea-intake](.agents/skills/jira-idea-intake/SKILL.md) | A Jira Idea or a rough request | An Epic draft with acceptance evidence, or one clarification question |

## Install in Codex

**This skill is standalone.** It reads the two bundled upstream references when the intake needs them. There is no separate upstream installation. No plugin, Jira connection, or other skill is required to turn text into a draft.

### One command from a terminal

Run this from the project where you want to use the skill (requires Node.js/npm):

```sh
npx --yes skills add https://github.com/scccy/scccy-skills --skill jira-idea-intake --agent codex --yes
```

The [Skills CLI](https://github.com/vercel-labs/skills) installs only `jira-idea-intake` for Codex in the current project. It doesn't install the upstream projects linked below.

### From inside Codex instead

If your Codex client has the built-in [Skill Installer](https://github.com/openai/skills/tree/main/skills/.system/skill-installer), paste:

```text
$skill-installer Install only https://github.com/scccy/scccy-skills/tree/main/.agents/skills/jira-idea-intake
```

### Try it

```text
$jira-idea-intake Triage this Idea: "Make monthly reports easier to use."
```

Expect one question rather than an Epic draft for this example.

## Scope

Epic → Story and Story → Task planning are not included yet. Examples are fictional. This repository contains no company-specific Jira configuration.

## Bundled upstream methods

- [Matt Pocock's agent skills](https://github.com/mattpocock/skills): clarify the decisions that affect the work.
- [Lauren Tan's pstack](https://github.com/cursor/plugins/blob/main/pstack/README.md): make acceptance observable and evidence-based.

The original files and MIT notices are in [the bundled references](.agents/skills/jira-idea-intake/references/upstream/PROVENANCE.md). These references travel with the intake skill, but are not separately discovered or installed as skills. The intake uses their methods without granting permission to edit a workspace or write to Jira.
