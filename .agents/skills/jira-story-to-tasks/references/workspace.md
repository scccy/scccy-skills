# Jira Idea workspace

All six Jira Idea skills share one persistent workspace per Idea. The first skill entered creates or locates it and records its location before saving anything; every stage reads the latest relevant saved upstream file from it, updates its own single Markdown file in place, and updates the top-level `README.md`. Saving the workspace is local only: it never writes to Jira, uploads attachments, invokes another skill, or counts as approval for a later stage. The three Idea context files (`clear.md`, `align.md`, `spec.md`) are written to stand alone for a Jira reader: the initial problem, sources, clarifications, confirmed alignment, and requirements must be understandable from those files themselves, not only from a local path or a private link.

## One Idea, one directory, one file per concern

One Idea has one stable directory and a fixed set of single files. Revisions update the same file in place with a short revision log; do not create per-round or per-revision directories, dated files, or copies of the same requirement.

```text
<root>/<readable-title-slug>-<idea-id>/
|-- README.md             # global index: links, state, revisions, keys, mapping, dependencies, batches, re-review
|-- clear.md              # one file: intake's initial problem & sources + every stable CL thread and round
|-- align.md              # one file: only the current aligned target, audience, boundaries, decisions & outcomes
|-- spec.md               # one file: the spec derived from the confirmed align.md baseline
|-- stories.md            # one file: Story delivery mapping and publish records (spec.md is the sole requirements source)
|-- tasks/
|   `-- <StoryKey or stable Story draft ID>.md   # one file per Story; T01 etc. are scoped to this file
`-- jira/
    |-- preview.md        # previews for ALL publish batches, appended by batch ID bNNN
    `-- result.md         # actual results/read-backs for ALL publish batches, appended by batch ID bNNN
```

- Create only files and directories that were actually produced. Do not create empty stage directories, placeholder files, or future results. An unexecuted preview has a section in `preview.md` and no entry in `result.md`; a blocked attempt before any preview may have a `result.md` entry with `NOT_WRITTEN` and no preview section.
- These single files replace the earlier stage/version directory layout. Never create `01-intake/`, `02-clear/`, `03-align/`, `04-spec/`, `05-publish/`, `06-tasks/`, `07-task-publish/`, `vNNN/`, `bNNN/`, `idea-context.md`, `clarifications.md`, or a separate `idea.md` for new work; those paths are only legacy inputs (see Legacy and mid-entry below).
- Name the business artifacts by content: `clear.md`, `align.md`, `spec.md`, `stories.md`, `tasks/<Story>.md`, `jira/preview.md`, `jira/result.md`. Never use `jira-idea-spec.md` or `jira-idea-create.md` as business filenames.
- `clear.md` is the only clarification record. Intake writes the initial problem, sources, scope, evidence, and assumptions into it. Clear keeps stable `CL` IDs (for example `CL01`) in the same file and threads multiple sources, consecutive Q&A rounds, evidence, decisions, superseded conclusions, and open items under each ID. Never renumber or delete an old CL; later answers append a round on the same CL or explicitly supersede an earlier conclusion.
- `align.md` is the only alignment target. It contains only the currently aligned target(s), audience, boundaries, key decisions, observable outcomes, and evidence, citing `CL` IDs and stable target IDs such as `G01`. It does not copy old discussion, proposals, or superseded targets; a short revision log records what changed and which downstream files/batches need re-review.
- `spec.md` is the only local specification and is derived only from the confirmed `align.md` baseline. It may cite `clear.md` evidence as needed but must not introduce requirements outside the confirmed alignment. Follow the spec template's Spec Kit-inspired structure; keep existing Story and spec `AC` IDs and mappings when adding `FR`/`SC` items.
- `stories.md` holds the Story delivery mapping and publish records, referring to `spec.md` as the sole requirements source; `tasks/<...>.md` holds one Story's Task draft. Both record their upstream revisions. Do not maintain the same requirement in multiple synonymous files.
- `jira/preview.md` and `jira/result.md` are append-only batch logs. Batch IDs `bNNN` are one sequence per Idea across all modes (Idea, Idea + Story, context attachment, Task); a batch may span multiple Stories. Append a new batch section without rewriting, deleting, or renumbering earlier batch sections. Record mode, upstream file revisions/fingerprints, target, exact approved scope, and actual submitted scope. Never use `result.md` before an actual execution attempt; never fabricate a result for an unexecuted preview.
- The local `spec.md` is the single current working spec. Jira attachments are immutable snapshots uploaded only for an approved batch; keep all existing Jira attachments and never delete or overwrite them. Earlier local content is retained only through the short revision log, `clear.md`/`align.md` provenance, and `jira/preview.md`/`result.md` batch records, not through duplicate local spec files.
- The three Idea context files are `clear.md`, `align.md`, and `spec.md`. They are the only files `jira-idea-create` may attach to an Idea. Never attach `stories.md`, `tasks/`, `jira/`, `README.md`, raw source material, or the whole workspace directory.
- A spec-containing Idea publish (new Idea, reuse/update, supplement, or revision) must attach all three — `clear.md`, `align.md`, and `spec.md` — to the same target Idea and verify each one. Never substitute the Idea Description or a summary for a file, never drop `clear.md` or `align.md`, and never treat `spec.md` alone as sufficient context. If any of the three is missing, stale, inconsistent with the current confirmed alignment, or not based on the current upstream revision, complete or reconcile it in place first; block the publish until all three are current.
- An early Idea without a spec attaches only the context of completed stages: `clear.md` once intake/clear context is saved, plus `align.md` only when alignment is completed and explicitly confirmed. Never fabricate `spec.md`, upload a placeholder, or describe the spec as complete. Once a spec exists, the full three-file rule applies.
- Jira readers must be able to follow the context from the attached files themselves. `clear.md` summarizes the initial intake, the relevant content of each source, and all clarification rounds; `align.md` states the current confirmed target and its provenance; `spec.md` contains the complete requirements derived from `align.md`. Merge legacy intake or upstream documents fully into the corresponding fixed files; do not rely only on local paths or private links, and do not attach raw private source material or whole conversations.
- Attachment deduplication is by target Idea + logical filename + content SHA-256. Reuse an existing attachment only when all three match; if content differs, add a distinguishable versioned attachment (for example `spec-r2.md`) while keeping the logical filename mapping, and preserve every old attachment. The preview shows the target Idea, logical filename, actual upload filename, document revision, byte size, SHA-256, action, and reviewable text or exact accessible file for each file. Read back each file's target Idea, attachment ID, filename, byte size, and downloaded SHA-256, and record per-file and whole-batch results. Partial, staged, timed-out, or unverifiable uploads cannot be reported as full success or allow dependent Story/relationship writes; retry reads the remote attachments first and uploads only missing files. Task-for-an-existing-Story batches never change an Idea's attachments.

## Root and Idea identity

Choose the first applicable root:

1. A location the user specified. Honor an exact directory or exact paths after safety checks; if only a root is given, use this layout.
2. An existing, documented convention in the current project. Do not add configuration or alter the repository to create one.
3. The existing safe user-level persistent root `${XDG_DATA_HOME:-$HOME/.local/share}/jira-idea-drafts/` (or an equivalent user data directory when `XDG_DATA_HOME` is unset or unavailable).

- The first stage creates the workspace and records its location before doing anything else. Report the accessible workspace directory, `README.md`, and this step's file paths on every delivery.
- Directory name: a readable title slug supporting Unicode and Chinese titles, sanitized to remove path separators, control characters, and leading dots, and never `.` or `..`, followed by `-` and a short stable `idea-id` generated once at creation (for example eight lowercase hex characters). Record `idea-id` in `README.md`.
- Title changes update the title and metadata in `README.md`; they never rename the directory. Binding a Jira Idea/Story key for a previously keyless draft updates `README.md`, `stories.md` (and the task file's metadata where relevant) without silently renaming the directory or task file.
- Same title with a different need, site, or project is a different Idea: use a new `idea-id` and directory. Never merge workspaces by similar title, recent modification, or guessed ownership. Find an existing workspace only by an explicit path, recorded `idea-id`, verified Jira key, or user-confirmed ownership. If ambiguous, ask or create a new workspace; never auto-merge.
- Support mid-entry at any stage, including a standalone installed skill. A standalone four-file pack, older Markdown, or a single Story can be imported or referenced non-destructively after ownership is clear. Record the source in `README.md`; do not fabricate clear/align history that never happened.
- Optionally keep one lightweight root index (for example `<root>/index.md`) listing `idea-id`, directory, current title, known keys, and current stage. It is only a lookup aid: match explicitly, never auto-merge by similarity or modification time. No extra dependencies, service, or daemon are required.
- Resolve every target path and confirm it stays under the selected root; reject `..` segments and symlink escapes. Never mix two Ideas in one directory.
- Never copy whole conversations, credentials, secrets, or unrelated private material into the workspace or skill files, and never attach raw private source material or whole conversations to Jira. Link or cite authorized sources with only the minimal necessary summary; put the context a Jira reader needs into the fixed context files themselves. Do not write personal paths or private business drafts into shared skill files. If the chosen root is inside a Git worktree, confirm the workspace is ignored or explicitly excluded; never stage or commit workspace files.

## Stage routing and baseline

- The manual, explicit-invocation routing is preserved: `intake` recommends `$jira-idea-clear` for a blocker or `$jira-idea-spec` when clear enough; `clear` recommends `$jira-idea-align` after blockers are resolved; `align` recommends `$jira-idea-spec` after explicit alignment; `spec` recommends `$jira-idea-create`; `story-to-tasks` recommends Task-mode `create` only after a verified Story. Never invoke another skill automatically; saving never enters the next stage.
- A confirmed `align.md` is the sole valid requirements baseline for `spec.md`. An explicitly supplied, unambiguous idea description with the same substance as an alignment (confirmed target/audience/boundaries/decisions/observable outcomes, with no unresolved material assumptions) is equally valid input for the older direct route. Before deriving `spec.md`, record that confirmed baseline in the single `align.md` with its provenance. Never turn an unconfirmed proposal, assumption, silence, or draft into `对齐状态：已确认`; if alignment is unknown, pending, or stale, stop and recommend `$jira-idea-align` (or `$jira-idea-clear` for a real blocker).
- Each file records `文档修订` as `R1`, `R2`, ... and the upstream file revision it used (for example `对齐输入：align.md R3 / G01`). Revisions update the file in place with a short revision log; they never create `v001/` or duplicate root files.

## Writes, conflicts, and recovery

- Use one workspace-local exclusive lock (for example a `.workspace.lock` directory created atomically). Before editing, read `README.md` and the target files and capture the `idea-id`, revisions, and current byte fingerprints. Acquire the lock, re-read and verify nothing changed; if another writer holds the lock or the state changed, stop and report instead of mixing or overwriting. Release only your own lock; do not wait indefinitely or start timers/background jobs.
- Update `clear.md`, `align.md`, `spec.md`, `stories.md`, and `tasks/*.md` in place: write the complete new content to a temporary sibling file, then atomically replace the target while holding the lock. Never leave partially written content presented as complete. For `jira/preview.md` and `jira/result.md`, validate the existing file, append a new batch section to the end, write a temp file, and atomically replace; the earlier bytes must remain unchanged.
- Read back every written file as UTF-8 and compare it with the intended content; confirm required headings, IDs, links, and mappings, and no `〈…〉` placeholders remain. Report the byte size and SHA-256 of each created or revised context file (`clear.md`, `align.md`, `spec.md`) and each other written file when relevant.
- If the chosen location is not writable or read-back fails, report the exact failure, keep the complete copyable Markdown in the reply, remove only temporary files from this attempt, and never claim files were saved. Preserve existing workspace files untouched on failure.
- Do not auto-commit, auto-push, or publish workspace content. Draft files never belong in a shared skill repository.

## Revisions, downstream invalidation, and approvals

- A material change to an upstream file produces a new in-place revision (for example `clear.md R2`, `align.md R3`, `spec.md R4`), records what changed and its source in the short revision log, and updates `README.md`'s `修订与复核` table. Mark affected downstream files and publish batches `需复核` or `已失效`, naming the changed upstream revision. Do not silently keep using stale specs or approvals.
- Each artifact records the upstream revision it was derived from. Before reading downstream or writing a new version, compare those recorded revisions and byte fingerprints with the current upstream files and `README.md`. On a mismatch, stop and re-review; a downstream file becomes current again only after it is explicitly updated in place from the new baseline and its revision advances.
- `jira/preview.md` records each batch's exact approved content scope and fingerprints (for each attached context file: logical filename, actual filename, revision, byte size, and SHA-256; for an early Idea, the completed-stage set), target, action, and approval state. Before any write, verify the current file bytes/hashes and effective upstream revisions match the approved preview and that `README.md` does not mark the batch stale. If content, revision, hash, target, action, upstream, or scope changed, or the preview was superseded, stop and create a new `bNNN` preview and obtain fresh approval. An old approval can never be replayed for changed content; an exact unchanged already-approved batch need not ask again.
- Keep status tokens truthful: `NEEDS_CLARIFICATION`, `READY_FOR_ALIGNMENT`, `READY_FOR_SPEC`, `READY_FOR_REVIEW`, `AWAITING_APPROVAL`, `NOT_WRITTEN`, `PARTIAL`, `UNVERIFIED`, `VERIFIED`. Save every clarification round, not-ready/blocked outcome, preview, and actual execution result as it occurs; never fabricate a later stage or a successful outcome.

## Legacy and mid-entry

- Older workspaces using the previous layout (for example `01-intake/vNNN/idea-context.md`, `02-clear/vNNN/{clarifications.md,idea-context.md}`, `03-align/vNNN/idea-context.md`, `04-spec/vNNN/{idea-context.md,idea.md,spec.md,stories.md}`, `05-publish/bNNN/...`, `06-tasks/<Story>/vNNN/tasks.md`, `07-task-publish/bNNN/...`), standalone four-file packs, existing Markdown, or a single Story are read-only legacy inputs until the user confirms ownership and wants to continue.
- Never bulk move, rename, overwrite, or delete existing user files. When the user explicitly continues or migrates after ownership is confirmed, merge selected content into the fixed root single files (`clear.md`, `align.md`, `spec.md`, `stories.md`, `tasks/<Story>.md`, `jira/preview.md`, `jira/result.md`) non-destructively, record the original paths and any remapped legacy batch IDs under `历史来源（非当前）` in `README.md`, and leave every old file untouched. Merge legacy intake or upstream documents fully into `clear.md` (and confirmed alignment into `align.md`, requirements into `spec.md`) so the fixed context files stand alone for a Jira reader; do not attach raw legacy source material. Do not fabricate intake/clear/align history that never existed.
- An old spec without a confirmed alignment is not confirmed: mark it as legacy/unreviewed and require align before deriving a new spec. A legacy batch whose original batch ID collides with another is recorded under a new unique `bNNN` with its original path/ID noted, never overwriting an existing batch section.
- If a later Jira key replaces a stable Story draft ID, keep the already-created `tasks/<name>.md` filename stable and record the binding in `README.md` and `stories.md`; do not silently move history. If a new Story is verified before its task file is created, use its promised Story key as the filename.

## `README.md`

On every workspace write, update the top-level `README.md` with:

- relative links to every existing artifact and batch log;
- current stage and status, plus current document revisions of existing files;
- known Jira site/project and Idea, Story, and Task keys;
- the draft-to-ticket mapping;
- dependencies and external blockers;
- publish batches with batch ID, mode, approval state, approved content fingerprints, preview/result links, and actual submission scope;
- revision and re-review notes marking affected downstream files and old approvals;
- legacy source paths that are not current.

Use this template when the workspace has no `README.md` yet (keep only rows for files that actually exist; do not create files just to fill rows):

```md
# 〈Idea 标题〉

- Idea ID：〈idea-id〉
- 当前阶段：〈阶段和状态〉
- 当前有效修订：〈clear.md R1；align.md R1；spec.md R1；stories.md R1；tasks/... R1；按实际存在填写〉
- 已知站点和项目：〈Jira 站点／项目；未知写待确认〉
- 已知 Key：〈Idea／Story／Task；无则写无〉

## 需求文件

| 文件 | 当前修订 | 状态 | 上游来源 | 备注 |
| --- | --- | --- | --- | --- |
| [clear.md](clear.md) | 〈R1〉 | 〈状态〉 | 〈intake／用户来源〉 | 〈索引说明〉 |

## 草稿到工单映射

| 本地草稿 | Jira 对象 | Key 和链接 | 发布批次 | 说明 |
| --- | --- | --- | --- | --- |

## 依赖

〈Story／Task 依赖、外部阻塞或无依赖说明〉

## 发布批次

| 批次 | 模式 | 预览 | 结果 | 批准状态 | 批准内容指纹 | 实际提交范围 |
| --- | --- | --- | --- | --- | --- | --- |
| 〈b001〉 | 〈模式〉 | [preview.md](jira/preview.md) | [result.md](jira/result.md) | 〈状态〉 | 〈clear.md／align.md／spec.md 的修订、字节数和 SHA-256 等；早期 Idea 填已完成阶段文件集〉 | 〈真实范围或未执行〉 |

## 修订与复核

| 修订 | 文件 | 变化摘要 | 受影响下游／批次 | 复核状态 |
| --- | --- | --- | --- | --- |

## 历史来源（非当前）

| 旧路径或来源 | 原批次／修订 | 说明 |
| --- | --- | --- |
```
