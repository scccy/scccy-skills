# Saving Jira Draft Pack files

Use this when a `READY_FOR_REVIEW` Jira Draft Pack v1 has all four complete sections. Saving files is a local drafting step and never authorizes Jira writes or attachment uploads.

## Location and workspace

Follow [workspace.md](workspace.md). Choose the first applicable root:

1. A location the user specified. Honor an exact directory or exact file paths after safety checks; if only a root is given, still use the per-Idea workspace layout unless the user chose an exact layout.
2. An existing, documented convention in the current project. Do not add configuration or change the repository to create one.
3. The existing safe user-level persistent root `${XDG_DATA_HOME:-$HOME/.local/share}/jira-idea-drafts/` (or an equivalent user data directory when `XDG_DATA_HOME` is unset or unavailable).

One Idea has one stable workspace `<readable-title-slug>-<idea-id>/`; the spec revision lives under `04-spec/vNNN/`:

```text
<root>/<readable-title-slug>-<idea-id>/
|-- README.md
`-- 04-spec/vNNN/
    |-- idea-context.md
    |-- idea.md
    |-- spec.md
    `-- stories.md
```

- Support Unicode and Chinese titles in the readable slug. Sanitize path separators, control characters, and leading dots; reject `.` and `..`. Generate a short stable `idea-id` once and keep the directory stable across title changes, key binding, and later revisions.
- Match an existing workspace only by explicit path, recorded `idea-id`, verified Jira key, or user-confirmed ownership. Never auto-merge by similar title or recent modification; same title with a different need, site, or project gets a new `idea-id` and workspace.
- Resolve every target path and confirm it stays under the chosen root. Reject `..` segments and symlink escapes. Never mix two Ideas in one directory.
- Use the next unused `vNNN` revision (`v001`, `v002`, ...). Never overwrite or reuse a version directory; report a collision instead.
- If the chosen root is inside a Git worktree, verify that the workspace is ignored or explicitly excluded. Never stage or commit drafts. Never write credentials, personal paths, private business drafts, or backups into shared skill files.
- If a workspace has no `README.md`, create it from the template in [workspace.md](workspace.md) before or with the stage save. If write permission is missing or read-back fails, report exactly what failed, keep the complete copyable drafts in the reply, and do not create placeholder files.

## Write and read back

1. Keep all four files in sync for one revision. Each carries the same version, the upstream version it is based on, and the spec AC table remains linked from every Story AC.
2. Write the four files as UTF-8 without altering the intended Markdown. Use a temporary sibling directory or staging directory, then rename it to the final `04-spec/vNNN/`; do not leave partially written content presented as a complete pack. Use the workspace lock in [workspace.md](workspace.md) when updating `README.md`.
3. Read back every file from its final path, decode it as UTF-8, and compare it with the intended content. Confirm all four filenames exist, each file is non-empty, no `〈…〉` placeholders remain, the required template headings/IDs/status tokens are present, and:
   - every Story AC points to an existing spec AC;
   - every spec AC has a Story mapping or an explicitly reported coverage gap.
4. Update the workspace `README.md`: current stage and revision, relative links to all four files, known site/project and keys, draft-to-ticket mapping, dependencies, and revision/re-review notes. Report to the user the workspace directory, `README.md`, and obtainable file paths or links. Include the byte size and SHA-256 of `spec.md` so the next stage can preview the exact attachment; other file hashes are optional.
5. If the location is inaccessible, a write fails, or read-back differs, report which files are missing or unverified, do not call the pack saved or complete, keep the complete copyable drafts in the reply, and remove only temporary files created during this attempt.

## Requirement revisions

When the user revises the requirements, create a new `04-spec/vNNN/` version directory in the same workspace and update all four files together. Update `spec.md` and `stories.md` mappings, carry forward stable IDs unless the changed scope requires a new one, and record the upstream version. Mark affected downstream versions and publish approvals in `README.md` as needing re-review (`需复核`); an approval of the old spec or Stories cannot be reused for the changed content. Preserve every earlier version unchanged; never edit history in place. Re-run the read-back checks and report the new paths.

## Legacy packs and mid-entry

An old standalone four-file pack (`<idea-slug>/vNNN/{idea-context.md, idea.md, spec.md, stories.md}`) or existing Markdown may be used as input. Create or locate the workspace only after ownership is confirmed, copy or reference the files into `04-spec/vNNN/` non-destructively, record the source path in `README.md`, and leave the old pack untouched. Do not fabricate `01-intake`, `02-clear`, or `03-align` history that never existed; record that the workspace starts at the imported spec stage. If the target version directory already exists with different content, choose the next unused version or report the collision rather than overwriting.

## Readiness and boundaries

- If the input is not ready, do not create a four-file pack or a complete spec revision. Save only the unready `idea-context.md` in a new `04-spec/vNNN/` (or return it copyable if writing fails), mark the stage blocked or incomplete in `README.md`, and give the recommendation.
- Drafting and saving do not call Jira, upload attachments, or invoke `$jira-idea-create` automatically. No timers, daemons, or background sync are used; only act on the current request.