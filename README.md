# scccy-skills

[中文审计版：Jira Idea 到 Tasks](docs/zh-CN/jira-workflow-audit.md)（供人工审阅，不参与安装）

Six independent Codex skills for moving from a rough Idea to reviewed Jira work. Install the whole workflow or pick just the stages you use.

| Skill | Result |
| --- | --- |
| [jira-idea-intake](.agents/skills/jira-idea-intake/SKILL.md) | **Idea Context v1** and a recommendation: run clear if there is a blocker, otherwise run spec. |
| [jira-idea-clear](.agents/skills/jira-idea-clear/SKILL.md) | Updated Idea Context after one decision-changing question or a targeted evidence check, then recommends align when blockers are resolved. |
| [jira-idea-align](.agents/skills/jira-idea-align/SKILL.md) | Restates and confirms the Idea after clear, or sends an unresolved decision back to clear. [中文审计版](docs/zh-CN/jira-idea-align.md) |
| [jira-idea-spec](.agents/skills/jira-idea-spec/SKILL.md) | **Jira Draft Pack v1** saved as four UTF-8 files under an Idea and revision: Idea Context, Idea draft, reviewable spec, and independently testable Story drafts. |
| [jira-idea-create](.agents/skills/jira-idea-create/SKILL.md) | A Jira write preview; publishes approved Ideas or Stories, attaches the approved full `spec.md` to an Idea when supplied, or publishes reviewed Tasks for an existing Story, and reads back the outcome. |
| [jira-story-to-tasks](.agents/skills/jira-story-to-tasks/SKILL.md) | **Jira Task Draft Pack v1**: independently verifiable Task drafts, Story acceptance coverage, and real blockers. |

`intake → [clear → align, when clarification is needed] → spec → create (Idea/Story) → story-to-tasks → create (Tasks)`

Already clear Ideas can still go from intake straight to spec; call align explicitly if they need review. All six are explicit-only in Codex: invoke them as `$skill-name` (for example, `$jira-idea-intake`). Codex doesn't load them implicitly, and no stage runs its successor automatically. Pass the named handoff between sessions; `jira-idea-spec` saves its ready draft pack locally, and no separate service stores workflow state. An incomplete Idea may go straight to create for **Idea-only registration**, without Stories or a required spec. Only create can write to Jira or upload approved spec attachments, and it requires approval of the proposed write batch. Drafting can use supplied context without Jira; reading a Jira Story by key requires authorized read access. You can split a Story draft before Jira publication, but publishing its Tasks requires a verified existing Story and a supported relationship. Reuse **create** in **Tasks for an existing Story** mode after reviewing the Task drafts; this isn't an additional skill.

Each Task description has five required sections: problem and expected outcome, acceptance criteria, affected surfaces, behaviors that must not change, and test requirements with reproducible steps and evidence. The draft skill produces them and create checks them again before offering a write preview. This checks the Task description; it does not execute the acceptance tests. See the [中文审计版](docs/zh-CN/jira-workflow-audit.md#story-to-tasks拆出能独立验收的小块).

## Fixed Markdown artifacts

| Stage | Named handoff |
| --- | --- |
| Intake, Clear, Align | `idea-context.md` (updated in place in the handoff, not separate documents) |
| Clear also returns | `clarification-checklist.md` as a review aid; accepted answers go back into the same context |
| Spec | `idea-context.md`, `idea.md`, `spec.md`, `stories.md` in one Jira Draft Pack, saved as four UTF-8 files under an Idea/version directory |
| Create | `jira-write-preview.md` before approval; `jira-write-result.md` for the outcome and attachment read-back |
| Story-to-Tasks | `tasks.md` with the five required description sections |

Borrowing the named-artifact convention from [GitHub Spec Kit](https://github.com/github/spec-kit/blob/main/docs/reference/agentic-sdd.md), each stage's templates ship with the skill. `jira-idea-spec` automatically saves all four files for a ready pack, choosing the user's location, the project's convention, or an independent user-level directory, and keeps earlier revisions. `jira-idea-create` includes only the full `spec.md` attachment in the same preview as the Idea batch, with target, version, filename, size, SHA-256, and add/reuse action; Idea-only registration requires no spec, and the other three files are never attached. Approval is required before uploading, and uploads are deduplicated by actual content and verified by read-back. No Spec Kit install is required; other stages return copyable Markdown.

[See the Chinese audit for what to pass to the next stage](docs/zh-CN/jira-workflow-audit.md#阶段交接).

## Install in Codex

From your project directory, with Node.js/npm:

```sh
npx --yes skills add https://github.com/scccy/scccy-skills --skill jira-idea-intake jira-idea-clear jira-idea-align jira-idea-spec jira-idea-create jira-story-to-tasks --agent codex --yes
```

To install only one stage, put just its name after `--skill`. For example, `--skill jira-idea-intake`. The [Skills CLI](https://github.com/vercel-labs/skills) installs the chosen skills, with their local references, in the current project.

If your Codex client has the built-in [Skill Installer](https://github.com/openai/skills/tree/main/skills/.system/skill-installer), request individual folders by URL, for example:

```text
$skill-installer Install only https://github.com/scccy/scccy-skills/tree/main/.agents/skills/jira-idea-intake
```

Try `$jira-idea-intake Triage this Idea: "Make monthly reports easier to use."` Expected: a context block marked `NEEDS_CLARIFICATION` and a recommendation to run `$jira-idea-clear`.

## Bundled upstream methods

No upstream plugin or separate upstream skill installation is needed. [Align bundles eight Poteto originals](.agents/skills/jira-idea-align/references/upstream/PROVENANCE.md) behind one entry point. Each original is packaged as a local reference and subject to the enclosing skill's boundaries. See [intake provenance](.agents/skills/jira-idea-intake/references/upstream/PROVENANCE.md), [clear provenance](.agents/skills/jira-idea-clear/references/upstream/grilling/PROVENANCE.md), [spec provenance](.agents/skills/jira-idea-spec/references/upstream/to-spec/PROVENANCE.md), and [Task splitting provenance](.agents/skills/jira-story-to-tasks/references/upstream/to-tickets/PROVENANCE.md) for source revisions and licenses. Examples are fictional; the skills don't bundle a company's Jira configuration.
