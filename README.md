# scccy-skills

[中文审计版：Jira Idea 到 Tasks](docs/zh-CN/jira-workflow-audit.md)（供人工审阅，不参与安装）

Six independent Codex skills for moving from a rough Idea to reviewed Jira work. Install the whole workflow or pick just the stages you use. All six share one persistent workspace per Idea, so every stage reads the previous saved artifacts and writes its own Markdown, state, and index back to that directory.

| Skill | Result |
| --- | --- |
| [jira-idea-intake](.agents/skills/jira-idea-intake/SKILL.md) | Creates or locates the Idea workspace and saves **Idea Context v1** under `01-intake/vNNN/`, then recommends clear if there is a blocker, otherwise spec. |
| [jira-idea-clear](.agents/skills/jira-idea-clear/SKILL.md) | Saves each clarification round (`clarifications.md` and updated context) under `02-clear/vNNN/`, then recommends align when blockers are resolved. |
| [jira-idea-align](.agents/skills/jira-idea-align/SKILL.md) | Saves the confirmed alignment in `03-align/vNNN/idea-context.md` and recommends spec; sends an unresolved decision back to clear. [中文审计版](docs/zh-CN/jira-idea-align.md) |
| [jira-idea-spec](.agents/skills/jira-idea-spec/SKILL.md) | **Jira Draft Pack v1** saved as four UTF-8 files under `04-spec/vNNN/` in the Idea workspace: Idea Context, Idea draft, reviewable spec, and independently testable Story drafts. |
| [jira-idea-create](.agents/skills/jira-idea-create/SKILL.md) | Saves exact previews and results under `05-publish/bNNN/` (Idea/Story and spec attachments) or `07-task-publish/bNNN/` (Tasks for an existing Story); publishes only after approval and reads back the outcome. |
| [jira-story-to-tasks](.agents/skills/jira-story-to-tasks/SKILL.md) | Saves **Jira Task Draft Pack v1** under `06-tasks/<StoryKey or stable draft ID>/vNNN/tasks.md` with independently verifiable Task drafts, Story acceptance coverage, and real blockers. |

`intake → [clear → align, when clarification is needed] → spec → create (Idea/Story) → story-to-tasks → create (Tasks)`

Already clear Ideas can still go from intake straight to spec; call align explicitly if they need review. All six are explicit-only in Codex: invoke them as `$skill-name` (for example, `$jira-idea-intake`). Codex doesn't load them implicitly, and no stage runs its successor automatically. Pass the named handoff between sessions; every stage reads and writes the shared Idea workspace, and no separate service or daemon stores workflow state. An incomplete Idea may go straight to create for **Idea-only registration**, without Stories or a required spec. Only create can write to Jira or upload approved spec attachments, and it requires approval of the proposed write batch. Drafting can use supplied context without Jira; reading a Jira Story by key requires authorized read access. You can split a Story draft before Jira publication, but publishing its Tasks requires a verified existing Story and a supported relationship. Reuse **create** in **Tasks for an existing Story** mode after reviewing the Task drafts; this isn't an additional skill.

Each Task description has five required sections: problem and expected outcome, acceptance criteria, affected surfaces, behaviors that must not change, and test requirements with reproducible steps and evidence. The draft skill produces them and create checks them again before offering a write preview. This checks the Task description; it does not execute the acceptance tests. See the [中文审计版](docs/zh-CN/jira-workflow-audit.md#story-to-tasks拆出能独立验收的小块).

## Idea workspace

Each Idea has one stable directory named `<readable-title-slug>-<idea-id>` under the first applicable root: a user-specified location, the project's existing documented convention, or the safe user-level default `${XDG_DATA_HOME:-$HOME/.local/share}/jira-idea-drafts/`. Titles may be Chinese; the stable `idea-id` keeps identity across title changes and key binding. Same-title Ideas with different needs, sites, or projects get separate workspaces; never auto-merge by similar title or recent modification. Older standalone four-file packs, existing Markdown, or a single Story can be imported or referenced non-destructively after ownership is confirmed.

```text
<root>/<readable-title-slug>-<idea-id>/
|-- README.md                         # entry point: links, current stage/version, site & keys, mapping, dependencies, batches, re-review notes
|-- 01-intake/v001/idea-context.md
|-- 02-clear/v001/{clarifications.md,idea-context.md}
|-- 03-align/v001/idea-context.md
|-- 04-spec/v001/{idea-context.md,idea.md,spec.md,stories.md}
|-- 05-publish/b001/{jira-write-preview.md,jira-write-result.md}
|-- 06-tasks/<StoryKey or stable Story draft ID>/v001/tasks.md
`-- 07-task-publish/b001/{jira-write-preview.md,jira-write-result.md}
```

Stages are named by content, not `jira-idea-spec.md` or `jira-idea-create.md`. Revisions (`v002`, ...) and publish batches (`b002`, ...) are added beside history in the same workspace; never overwrite or rebuild earlier versions. A single publish batch may span multiple Stories; Tasks under different Story directories can each use `T01`. Save every clarification round, blocked or not-ready outcome, preview, and actual execution result truthfully; do not fabricate unreached stages or results. A material input revision marks affected downstream versions and old approvals in `README.md` as needing re-review (`需复核`), and old approvals cannot be reused for changed content. If the chosen location is not writable, report the exact failure and keep copyable Markdown in the reply instead of claiming files were saved. The same convention lives as an identical `references/workspace.md` inside each skill, so installing one skill alone remains self-contained. See the [中文审计版](docs/zh-CN/jira-workflow-audit.md#idea-工作区统一约定).

## Fixed Markdown artifacts

| Stage | Named handoff |
| --- | --- |
| Intake | `01-intake/vNNN/idea-context.md` |
| Clear | `02-clear/vNNN/clarifications.md` and `02-clear/vNNN/idea-context.md` per round |
| Align | `03-align/vNNN/idea-context.md` with the confirmed conclusion and alignment record |
| Spec | `04-spec/vNNN/` containing `idea-context.md`, `idea.md`, `spec.md`, `stories.md` |
| Create | `05-publish/bNNN/jira-write-preview.md` before approval; `jira-write-result.md` for the outcome and attachment read-back; Task batches use `07-task-publish/bNNN/` |
| Story-to-Tasks | `06-tasks/<StoryKey or stable Story draft ID>/vNNN/tasks.md` with the five required description sections |

Borrowing the named-artifact convention from [GitHub Spec Kit](https://github.com/github/spec-kit/blob/main/docs/reference/agentic-sdd.md), each stage's templates ship with the skill. Every skill reads the latest saved upstream artifact and updates `README.md`; `jira-idea-spec` automatically saves all four files for a ready pack under `04-spec/vNNN/` and keeps earlier revisions. `jira-idea-create` includes only the full `spec.md` attachment in the same preview as the Idea batch, with target, version, filename, size, SHA-256, and add/reuse action; Idea-only registration requires no spec, and the other three files are never attached. Approval is required before uploading, and uploads are deduplicated by actual content and verified by read-back. No Spec Kit install is required; unreached stages are not fabricated and every delivery reports the workspace directory, `README.md`, and the stage files.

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
