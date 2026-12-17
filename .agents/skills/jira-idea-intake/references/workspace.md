# Jira Idea workspace

All six Jira Idea skills share one persistent workspace per Idea. The first stage creates or locates it; every stage reads the latest relevant saved upstream artifact from it, writes its own Markdown and state into the workspace, and updates the top-level `README.md`. Saving the workspace is local only: it never writes to Jira, uploads attachments, invokes another skill, or counts as approval for a later stage.

## Directory layout

One Idea has one stable directory. The six skills cover seven stages because `jira-idea-create` publishes Idea/Story batches and Task batches separately:

```text
<root>/<readable-title-slug>-<idea-id>/
|-- README.md
|-- 01-intake/vNNN/idea-context.md
|-- 02-clear/vNNN/clarifications.md
|-- 02-clear/vNNN/idea-context.md
|-- 03-align/vNNN/idea-context.md
|-- 04-spec/vNNN/idea-context.md
|-- 04-spec/vNNN/idea.md
|-- 04-spec/vNNN/spec.md
|-- 04-spec/vNNN/stories.md
|-- 05-publish/bNNN/jira-write-preview.md
|-- 05-publish/bNNN/jira-write-result.md
|-- 06-tasks/<StoryKey or stable Story draft ID>/vNNN/tasks.md
|-- 07-task-publish/bNNN/jira-write-preview.md
`-- 07-task-publish/bNNN/jira-write-result.md
```

- `README.md` is the entry point and authoritative index for this Idea.
- Name artifacts by their content. Never name a business artifact `jira-idea-spec.md` or `jira-idea-create.md`.
- `vNNN` is a per-stage revision (`v001`, `v002`, ...); under `06-tasks` it is also per Story. `bNNN` is a publish batch (`b001`, `b002`, ...). A single batch can include multiple Stories.
- Create only directories and files that are really produced. Do not create empty stage directories or placeholder artifacts for stages not reached. Within a publish batch, write the preview before approval and write `jira-write-result.md` only after an actual execution attempt (including a blocked attempt); an unexecuted preview has no result file.
- Never reuse, overwrite, or rebuild an existing version or batch. Keep all earlier versions, batches, and history in the same Idea directory.
- Under `06-tasks`, use the verified Story key when known; otherwise use a stable Story draft ID. Task IDs such as `T01` are scoped to their Story directory, so different Stories can each have a `T01`. Keep an existing Story directory name stable and record a later key mapping in `README.md` instead of silently moving history.

## Root and Idea identity

Choose the first applicable root:

1. A location the user specified. Honor an exact directory or exact paths after safety checks; if only a root is given, use this layout.
2. An existing, documented convention in the current project. Do not add configuration or alter the repository to create one.
3. The existing safe user-level persistent root `${XDG_DATA_HOME:-$HOME/.local/share}/jira-idea-drafts/` (or an equivalent user data directory when `XDG_DATA_HOME` is unset or unavailable).

- The first stage creates the workspace and records its location before doing anything else. Report the accessible workspace directory, `README.md`, and this step's file paths on every delivery.
- Directory name: a readable title slug that supports Unicode and Chinese titles, sanitized to remove path separators, control characters, and leading dots, and never `.` or `..`, followed by `-` and a short stable `idea-id` generated once at creation (for example eight lowercase hex characters). Record `idea-id` in `README.md`.
- Title changes update the title and metadata in `README.md`; they do not rename the directory. Binding a Jira Idea or Story key for a previously keyless draft updates the mapping in `README.md`; it does not rename the directory.
- Same title with a different need, site, or project is a different Idea: use a new `idea-id` and directory. Never merge workspaces by similar title, recent modification, or guessed ownership. Find an existing workspace only by an explicit path, recorded `idea-id`, verified Jira key, or user-confirmed ownership. If ambiguous, ask or create a new workspace; do not auto-merge.
- Support mid-entry from any stage, including a standalone installed skill. Allow starting from an old standalone four-file pack, existing Markdown, or a single Story: create or locate a workspace, copy or reference the inputs into the matching stage/version non-destructively, record the source in `README.md`, and write only after ownership is clear. Do not delete or overwrite the source. Do not fabricate stages that never ran; record that history began at the imported stage.
- Optionally keep a lightweight root index (for example `<root>/index.md`) listing `idea-id`, directory, current title, known keys, and current stage. It is only a lookup aid: match explicitly, never auto-merge by similarity or modification time, and never let one workspace update overwrite another.
- Resolve every target path and confirm it stays under the selected root; reject `..` segments and symlink escapes.
- Never copy whole conversations, credentials, secrets, or unrelated private material into the workspace or skill files. Do not write personal paths or private business drafts into shared skill files. If the chosen root is inside a Git worktree, confirm the workspace is ignored or explicitly excluded; never stage or commit workspace files.

## Writes and concurrency

- Keep one Idea per workspace. Before adding a version or batch, verify the workspace `idea-id` and confirm the target directory does not already exist. Choose the next unused revision or batch, or report the collision; never overwrite.
- Serialize workspace edits with a workspace-local exclusive lock (for example a no-clobber `.lock` file or atomic directory creation). For `README.md`, read, validate `idea-id`, update relative links and state together, then write atomically. Release only your own lock. If another writer holds the lock, stop and report instead of mixing or overwriting; do not wait indefinitely or start timers/background jobs.
- Write a new version or batch in a temporary sibling directory and rename it into place atomically. Never leave partially written content presented as a complete version.
- If the chosen location is not writable or read-back fails, report the exact failure, keep the complete copyable Markdown in the reply, and never claim the files were saved.

## Stage revisions and stale approvals

- Each saved artifact belongs to a version directory and records the upstream version it used. Before writing, read the latest relevant saved artifact from the workspace; prefer the latest confirmed alignment or spec version when available. Do not silently work from a stale downstream artifact after an upstream change.
- When an input changes materially, write a new version directory and mark affected downstream versions in `README.md` as needing re-review (`需复核`), including specs, Stories, Tasks, and publish approvals based on the old version. An old approval cannot be reused for changed content; only an unchanged exact batch may reuse its existing approval. Preserve the old versions and approvals as history.
- Save each clarification round, every not-ready or blocked outcome, every preview, and every actual execution result truthfully with the template's status tokens. Do not fabricate future stages or successful outcomes.

## `README.md`

On every workspace write, update the top-level `README.md` with:

- relative links to all saved artifacts;
- current stage and the current version of each stage;
- known Jira site/project and Idea, Story, and Task keys;
- the draft-to-ticket mapping;
- dependencies and external blockers;
- publish batches with mode, preview/result links, approval state, and actual submission scope;
- revision and re-review notes for downstream versions.

Use this template when the workspace has no `README.md` yet:

```md
# 〈Idea 标题〉

- Idea ID：〈idea-id〉
- 当前阶段：〈阶段和状态〉
- 当前版本：〈各阶段当前 vNNN／bNNN，或见下表〉
- 已知站点和项目：〈Jira 站点／项目；未知写待确认〉
- 已知 Key：〈Idea／Story／Task；无则写无〉

## 阶段与版本

| 阶段 | 当前版本 | 状态 | 产物（相对链接） |
| --- | --- | --- | --- |
| 01-intake | 〈v001〉 | 〈状态〉 | [idea-context.md](01-intake/v001/idea-context.md) |

## 草稿到工单映射

| 草稿／版本 | Jira 对象 | Key 和链接 | 说明 |
| --- | --- | --- | --- |

## 依赖

〈Story／Task 依赖、外部阻塞或无依赖说明〉

## 发布批次

| 批次 | 模式 | 预览 | 结果 | 批准状态 | 实际提交范围 |
| --- | --- | --- | --- | --- | --- |

## 修订与复核

| 修订 | 原因 | 需复核的下游版本 | 说明 |
| --- | --- | --- | --- |
```