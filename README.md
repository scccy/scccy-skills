# scccy-skills

[中文审计版：Jira Idea 四阶段流程](docs/zh-CN/jira-idea-intake.md)（供人工审阅，不参与安装）

Four independent Codex skills for moving from a rough Idea to reviewed Jira work. Install the whole workflow or pick just the stages you use.

| Skill | Result |
| --- | --- |
| [jira-idea-intake](.agents/skills/jira-idea-intake/SKILL.md) | **Idea Context v1** and a recommendation: run clear if there is a blocker, otherwise run spec. |
| [jira-idea-clear](.agents/skills/jira-idea-clear/SKILL.md) | Updated Idea Context after one decision-changing question or a targeted evidence check. |
| [jira-idea-spec](.agents/skills/jira-idea-spec/SKILL.md) | **Jira Draft Pack v1**: Idea text, a reviewable spec, and independently testable Story drafts. |
| [jira-idea-create](.agents/skills/jira-idea-create/SKILL.md) | A Jira write preview; publishes only the approved Idea or Idea and Stories, and reads back the outcome. |

`intake → clear (if needed) → spec → create`

The first three stages are read-only. No stage runs its successor automatically. Copy the Markdown handoff between sessions; no separate service stores it. An incomplete Idea may go straight to create for **Idea-only registration**, without Stories. Only create needs Jira access for discovery and publication; it requires approval of the proposed write batch. Technical Tasks are out of scope.

## Install in Codex

From your project directory, with Node.js/npm:

```sh
npx --yes skills add https://github.com/scccy/scccy-skills --skill jira-idea-intake jira-idea-clear jira-idea-spec jira-idea-create --agent codex --yes
```

To install only one stage, put just its name after `--skill`. For example, `--skill jira-idea-intake`. The [Skills CLI](https://github.com/vercel-labs/skills) installs the chosen skills, with their local references, in the current project.

If your Codex client has the built-in [Skill Installer](https://github.com/openai/skills/tree/main/skills/.system/skill-installer), request individual folders by URL, for example:

```text
$skill-installer Install only https://github.com/scccy/scccy-skills/tree/main/.agents/skills/jira-idea-intake
```

Try `$jira-idea-intake Triage this Idea: "Make monthly reports easier to use."` Expected: a context block marked `NEEDS_CLARIFICATION` and a recommendation to run `$jira-idea-clear`.

## Bundled upstream methods

No upstream plugin or separate upstream skill installation is needed. Each original is packaged as a local reference and subject to the enclosing skill's boundaries. See [intake provenance](.agents/skills/jira-idea-intake/references/upstream/PROVENANCE.md), [clear provenance](.agents/skills/jira-idea-clear/references/upstream/grilling/PROVENANCE.md), and [spec provenance](.agents/skills/jira-idea-spec/references/upstream/to-spec/PROVENANCE.md) for source revisions and licenses. Examples are fictional; the skills don't bundle a company's Jira configuration.
