# Saving the spec and Story draft files

Use this when the current `align.md` is confirmed (`READY_FOR_SPEC`) and the complete `spec.md` and `stories.md` drafts are ready. Saving files is a local drafting step and never authorizes Jira writes or attachment uploads.

## Location and workspace

Follow [workspace.md](workspace.md). Choose the first applicable root:

1. A location the user specified. Honor an exact directory or exact file paths after safety checks; if only a root is given, still use the per-Idea workspace layout unless the user chose an exact layout.
2. An existing, documented convention in the current project. Do not add configuration or change the repository to create one.
3. The existing safe user-level persistent root `${XDG_DATA_HOME:-$HOME/.local/share}/jira-idea-drafts/` (or an equivalent user data directory when `XDG_DATA_HOME` is unset or unavailable).

One Idea has one stable workspace `<readable-title-slug>-<idea-id>/` containing fixed single files:

```text
<root>/<readable-title-slug>-<idea-id>/
|-- README.md
|-- clear.md                 （已有则保留；本技能不重写澄清历史）
|-- align.md                 （唯一有效需求基线；本技能只在缺失/明确同等确认输入时记录来源）
|-- spec.md                  （唯一规格文件，原位修订）
|-- stories.md               （唯一 Story 交付映射与发布记录）
|-- tasks/<StoryKey或稳定ID>.md
`-- jira/
    |-- preview.md
    `-- result.md
```

- Never create `01-intake`…`07-task-publish`, `vNNN` directories, `idea-context.md`, `idea.md`, `draft-pack.md`, dated copies, or duplicate synonymous spec/Story files. Revise the existing `spec.md` and `stories.md` in place.
- Support Unicode and Chinese titles in the readable slug. Sanitize path separators, control characters, and leading dots; reject `.` and `..`. Generate a short stable `idea-id` once and keep the directory stable across title changes, key binding, and later revisions.
- Match an existing workspace only by explicit path, recorded `idea-id`, verified Jira key, or user-confirmed ownership. Never auto-merge by similar title or recent modification; same title with a different need, site, or project gets a new `idea-id` and workspace.
- Resolve every target path and confirm it stays under the chosen root. Reject `..` segments and symlink escapes. Never mix two Ideas in one directory.
- If the chosen root is inside a Git worktree, verify that the workspace is ignored or explicitly excluded. Never stage or commit drafts. Never write credentials, personal paths, private business drafts, or backups into shared skill files.
- If a workspace has no `README.md`, create it from the template in [workspace.md](workspace.md) before or with the stage save. If write permission is missing or read-back fails, report exactly what failed, keep the complete copyable drafts in the reply, and do not create placeholder files.

## Write and read back

1. Keep `spec.md` and `stories.md` consistent for one document revision: both carry the same Idea workspace identity and revision references; `spec.md` has `S`/`AC` plus `FR`/`SC` IDs; every Story in `stories.md` maps to existing `spec.md` AC IDs and no requirement text is duplicated.
2. Preserve existing stable `S` and `AC` IDs and their mapping. A material requirement revision revises both files in place, increments the revision (`R2`, ...), appends a short revision log entry, and marks downstream `tasks/<Story>.md`, `jira/preview.md` approval entries, and affected publish batches or keys in `README.md` as `需复核`. Old approvals do not validate revised content.
3. Write UTF-8 without altering the intended Markdown. Use temporary sibling files plus the workspace lock from [workspace.md](workspace.md), then rename atomically; do not present partially written content as a complete revision. If concurrent editing changed the file after it was read, re-read and merge/report rather than silently overwriting another change.
4. Read back each file from its final path, decode as UTF-8, and compare with the intended content. Confirm both files exist, are non-empty, no `〈…〉` placeholders remain, required headings/IDs/status tokens are present, every Story AC maps to an existing spec AC, and every spec AC has a Story mapping or an explicitly reported coverage gap.
5. Update the workspace `README.md`: current stage and revision, relative links to `spec.md` and `stories.md`, known site/project and keys, draft-to-ticket mapping, dependencies, publish batch status, and stale/re-review notes. Report the workspace directory, `README.md`, and obtainable file paths or links. Include byte size and SHA-256 of `spec.md` so the next stage can preview the exact attachment.
6. If the location is inaccessible, a write fails, or read-back differs, report which files are missing or unverified, do not call them saved or complete, keep the complete copyable drafts in the reply, and remove only temporary files created during this attempt.

## Legacy packs and mid-entry

An old standalone four-file pack (`<idea-slug>/vNNN/{idea-context.md, idea.md, spec.md, stories.md}`), old stage layout, or existing Markdown may be used as input when ownership is confirmed. Read it non-destructively; create/update the single `align.md` (with provenance) and `spec.md`/`stories.md` in the confirmed workspace, and record the source path in `README.md` and the revision log. Leave all old files untouched; do not bulk move, overwrite, or delete them, and do not fabricate intake/Clear/Align history that never existed. Record that the workspace starts at the imported spec stage. If the workspace already has different `spec.md`/`stories.md`, do not overwrite silently: require confirmation or report the collision.

## Readiness and boundaries

- If the input is not ready, do not create or overwrite `spec.md`/`stories.md` with speculative content. Save only the confirmed baseline information if appropriate, mark the stage blocked or incomplete in `README.md`, and give the recommendation (`$jira-idea-align` or `$jira-idea-clear`).
- Drafting and saving do not call Jira, upload attachments, or invoke `$jira-idea-create` automatically. No timers, daemons, or background sync are used; only act on the current request. Local `spec.md` revisions never overwrite or delete existing Jira attachments; Jira uploads occur only after exact preview and explicit approval in `$jira-idea-create`.