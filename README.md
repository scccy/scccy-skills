# scccy-skills

[中文审计版：Jira Idea 到 Tasks](docs/zh-CN/jira-workflow-audit.md)（供人工审阅，不参与安装）

Six independent Codex skills for moving from a rough Idea to reviewed Jira work. Install the whole workflow or pick just the stages you use. All six share one persistent workspace per Idea: every stage reads the previous saved artifacts from it, updates its own single Markdown file in place, and updates the top-level `README.md` index.

| Skill | Result |
| --- | --- |
| [jira-idea-intake](.agents/skills/jira-idea-intake/SKILL.md) | Creates or locates the Idea workspace, records the initial problem, sources, scope, and evidence in the unique root `clear.md`, then recommends clear if there is a blocker, otherwise spec. |
| [jira-idea-clear](.agents/skills/jira-idea-clear/SKILL.md) | Threads multiple sources, consecutive Q&A rounds, evidence, decisions, superseded conclusions, and open items under stable `CL` IDs in the same `clear.md`; recommends align when blockers are resolved. |
| [jira-idea-align](.agents/skills/jira-idea-align/SKILL.md) | Maintains the unique root `align.md` with only the currently aligned target, audience, boundaries, key decisions, and observable outcomes, citing `CL` IDs and stable `G` IDs; recommends spec once explicitly confirmed. [中文审计版](docs/zh-CN/jira-idea-align.md) |
| [jira-idea-spec](.agents/skills/jira-idea-spec/SKILL.md) | Derives the unique root `spec.md` from the confirmed `align.md` baseline, following the Spec Kit-inspired structure with prioritized independently testable Stories, Given/When/Then AC, FR, and SC IDs, and saves Story delivery mapping and publish records in `stories.md`. |
| [jira-idea-create](.agents/skills/jira-idea-create/SKILL.md) | Appends exact previews and actual results/read-backs as `bNNN` sections in the same `jira/preview.md` and `jira/result.md` for all modes (Idea/Story/context attachment/Task); publishes only after approval and attaches approved Idea context: all three `clear.md`, `align.md`, and `spec.md` when a spec exists, or completed-stage context only for an early Idea, verifying each by read-back. |
| [jira-story-to-tasks](.agents/skills/jira-story-to-tasks/SKILL.md) | Saves one `tasks/<StoryKey or stable Story draft ID>.md` per Story with independently verifiable Task drafts, Story acceptance coverage, and real blockers. |

`intake → [clear → align, when clarification is needed] → spec → create (Idea/Story) → story-to-tasks → create (Tasks)`

Already clear Ideas can still go from intake straight to spec; call align explicitly if they need review. All six are explicit-only in Codex: invoke them as `$skill-name` (for example, `$jira-idea-intake`). Codex doesn't load them implicitly, and no stage runs its successor automatically. Pass the named handoff between sessions; every stage reads and writes the shared Idea workspace, and no separate service or daemon stores workflow state. An incomplete Idea may go straight to create for **Idea-only registration**, without Stories or a required spec; it still attaches the completed-stage context (`clear.md`, plus `align.md` only when alignment is completed and explicitly confirmed). Only create can write to Jira or upload approved context attachments, and it requires approval of the proposed write batch. Drafting can use supplied context without Jira; reading a Jira Story by key requires authorized read access. You can split a Story draft before Jira publication, but publishing its Tasks requires a verified existing Story and a supported relationship. Reuse **create** in **Tasks for an existing Story** mode after reviewing the Task drafts; this isn't an additional skill.

Each Task description has five required sections: problem and expected outcome, acceptance criteria, affected surfaces, behaviors that must not change, and test requirements with reproducible steps and evidence. The draft skill produces them and create checks them again before offering a write preview. This checks the Task description; it does not execute the acceptance tests. See the [中文审计版](docs/zh-CN/jira-workflow-audit.md#story-to-tasks拆出能独立验收的小块).

## Idea workspace

Each Idea has one stable directory named `<readable-title-slug>-<idea-id>` under the first applicable root: a user-specified location, the project's existing documented convention, or the safe user-level default `${XDG_DATA_HOME:-$HOME/.local/share}/jira-idea-drafts/`. Titles may be Chinese; the stable `idea-id` keeps identity across title changes and key binding. Same-title Ideas with different needs, sites, or projects get separate workspaces; never auto-merge by similar title or recent modification. Older standalone four-file packs, existing Markdown, or a single Story can be imported or referenced non-destructively after ownership is confirmed.

The workspace keeps **one clear file, one align file, one spec file**. `clear.md` is the single clarification record: intake puts the initial problem and sources there, and clear threads every source link, clarification round, evidence, decision, superseded conclusion, and open item under stable `CL` IDs. `align.md` is the single alignment target: it contains only the current aligned goal, audience, boundaries, key decisions, and observable outcomes, citing `CL`/`G` IDs, not old discussion or solution hypotheses. `spec.md` is the single local specification derived from the confirmed `align.md` baseline; `stories.md` records Story delivery mapping and publish records without duplicating requirements; `tasks/<StoryKey or stable Story draft ID>.md` holds one Story's Tasks; `jira/preview.md` and `jira/result.md` append every `bNNN` batch in the same files. The three context files (`clear.md`, `align.md`, `spec.md`) must stand alone for a Jira reader: merge legacy intake/upstream content fully into them, do not rely only on local paths or private links, and never attach raw private source material or whole conversations.

```text
<root>/<readable-title-slug>-<idea-id>/
|-- README.md                 # global index: links, current stage, revisions, site & keys, draft-to-ticket mapping, dependencies, batches, re-review notes
|-- clear.md                  # one file: intake's initial problem & sources + all CL threads and clarification rounds
|-- align.md                  # one file: only the current aligned targets, boundaries, decisions & observable outcomes (cites CL/G IDs)
|-- spec.md                   # one file: Spec Kit-inspired spec derived from the confirmed align.md baseline
|-- stories.md                # one file: Story delivery mapping and publish records
|-- tasks/
|   `-- <StoryKey or stable Story draft ID>.md   # one file per Story; T01 etc. are scoped to this file
`-- jira/
    |-- preview.md            # previews for ALL publish batches, appended by batch ID bNNN
    `-- result.md             # actual results/read-backs for ALL publish batches, appended by batch ID bNNN
```

Do not create per-round/per-revision directories (`01-intake/` … `07-task-publish/`, `vNNN/`, `bNNN/`), dated copies, additional `idea-context.md`, a separate `idea.md`, or duplicate synonymous files for one Idea. Revisions update the same file in place (`R1`, `R2`, …) with a short revision log; batch IDs `bNNN` form one sequence across Idea/Story/context attachment/Task modes and batch sections are append-only. A batch may span multiple Stories; identical `T01` IDs in different Story files do not conflict. Save each clarification round, blocked or not-ready outcome, preview, and actual execution result truthfully; do not fabricate unreached stages or results. A material input revision marks affected downstream revisions and old approvals in `README.md` as needing re-review (`需复核`); old approvals cannot be replayed for changed content or scope. Existing Jira attachments are kept as immutable snapshots; the local `spec.md` remains the single working spec. Idea context attachments are limited to `clear.md`, `align.md`, and `spec.md`: a spec-containing publish (new, update, supplement, or revision) must attach all three to the same Idea and verify each; an early Idea without a spec attaches completed-stage context only and never fabricates `spec.md`; `stories.md`, `tasks/`, `jira/`, `README.md`, raw source material, and the whole directory are never attached. Attachment deduplication is by target Idea + logical filename + content SHA-256; previews list every file's target, logical/actual filename, revision, size, SHA-256, action, and reviewable text or exact accessible file; read-back confirms each file's target Idea, attachment ID, filename, size, and downloaded SHA-256. Partial, staged, timed-out, or unverifiable uploads cannot report full success or allow dependent Story/relationship writes; retries read remote attachments first and upload only missing files. If the chosen location is not writable, report the exact failure and keep copyable Markdown in the reply instead of claiming files were saved. The same convention lives as an identical `references/workspace.md` inside each skill, so installing one skill alone remains self-contained. See the [中文审计版](docs/zh-CN/jira-workflow-audit.md#idea-工作区统一约定).

## Fixed Markdown artifacts

| Stage | Named handoff |
| --- | --- |
| Intake | `clear.md` (initial problem, sources, scope, evidence, status, open items) |
| Clear | `clear.md` (same file; stable `CL` IDs threading multiple sources and rounds) |
| Align | `align.md` (current aligned target only, with `G` IDs, confirmation status, and `CL` references) |
| Spec | `spec.md` (Spec Kit-inspired spec: prioritized independently testable Stories, Given/When/Then AC, edge cases, FR, key entities, SC, assumptions) and `stories.md` (delivery mapping and publish records) |
| Create | `jira/preview.md` (exact preview plus approval state) and `jira/result.md` (actual submission scope and attachment read-back), both appended per `bNNN` batch across all modes |
| Story-to-Tasks | `tasks/<StoryKey or stable Story draft ID>.md` per Story with the five required description sections |

The `spec.md` template follows the organization of [GitHub Spec Kit's spec template](https://github.com/github/spec-kit/blob/main/templates/spec-template.md) (pinned copy used for this revision: [commit 756d632](https://github.com/github/spec-kit/blob/756d63212987152564ed0a52ddfd7f8e9b504e09/templates/spec-template.md)), adapted into this project's own user-language template; no Spec Kit installation, branch, or extra workflow is required. Existing Story and spec AC IDs and mappings are preserved when FR/SC items are added. Every stage's templates ship with the skill. Every skill reads the latest single upstream file and updates `README.md`; `jira-idea-spec` automatically saves `spec.md` and `stories.md` in place for a ready pack and reports both files' size and SHA-256. `jira-idea-create` includes the required Idea context attachment(s) in the same preview as the Idea batch, with target, logical and actual filename, revision, size, SHA-256, and add/reuse action. For a spec-containing Idea, `clear.md`, `align.md`, and `spec.md` must all be attached to the same Idea and verified file by file; an early Idea without a spec attaches only completed-stage context (`clear.md`, plus `align.md` only when alignment is completed and explicitly confirmed) and never fabricates `spec.md`. `stories.md`, `tasks/`, `jira/`, `README.md`, raw source material, and the whole workspace are never attached. Approval is required before uploading; dedup is by target Idea + logical filename + content SHA-256; every file's attachment ID, filename, size, and downloaded SHA-256 are read back. Missing, stale, or inconsistent context blocks publish; partial, staged, timed-out, or mismatched results cannot be reported as full success or allow dependent Story/relationship writes.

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

Try `$jira-idea-intake Triage this Idea: "Make monthly reports easier to use."` Expected: `clear.md` created in the workspace with `NEEDS_CLARIFICATION` and a recommendation to run `$jira-idea-clear`.

## Bundled upstream methods

No upstream plugin or separate upstream skill installation is needed. [Align bundles eight Poteto originals](.agents/skills/jira-idea-align/references/upstream/PROVENANCE.md) behind one entry point. Each original is packaged as a local reference and subject to the enclosing skill's boundaries. See [intake provenance](.agents/skills/jira-idea-intake/references/upstream/PROVENANCE.md), [clear provenance](.agents/skills/jira-idea-clear/references/upstream/grilling/PROVENANCE.md), [spec provenance](.agents/skills/jira-idea-spec/references/upstream/to-spec/PROVENANCE.md), and [Task splitting provenance](.agents/skills/jira-story-to-tasks/references/upstream/to-tickets/PROVENANCE.md) for source revisions and licenses. Examples are fictional; the skills don't bundle a company's Jira configuration.
