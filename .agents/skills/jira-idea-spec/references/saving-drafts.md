# Saving Jira Draft Pack files

Use this when a `READY_FOR_REVIEW` Jira Draft Pack v1 has all four complete sections. Saving files is a local drafting step and never authorizes Jira writes or attachment uploads.

## Choose the location

Use the first applicable root:

1. A location the user specified. Honor an exact directory or exact file paths after safety checks; if only a root is given, still use the per-Idea version layout below unless the user chose an exact layout.
2. An existing, documented convention in the current project. Do not add configuration or change the repository to create one.
3. An independent persistent user-level directory outside the repository, for example `${XDG_DATA_HOME:-$HOME/.local/share}/jira-idea-drafts/` (or an equivalent user data directory when `XDG_DATA_HOME` is unset or unavailable).

Default layout:

```text
<root>/<idea-slug>/vNNN/
|-- idea-context.md
|-- idea.md
|-- spec.md
`-- stories.md
```

- Derive `<idea-slug>` from the Idea title with a short stable hash of the Idea identity or source to avoid collisions. Keep it filesystem-safe: replace path separators, control characters, and leading dots; reject `.` and `..`; do not expose unrelated private data.
- Resolve every target path and confirm it stays under the chosen root. Reject `..` segments and symlink escapes. Never mix two Ideas in one directory.
- Use the revision label from the draft (`v001`, `v002`, ...). On a new Idea use the first unused version; if a requested directory already has files, choose the next version or report the collision rather than overwriting.
- If the chosen root is inside a Git worktree, verify that the draft path is ignored or explicitly excluded. Never stage or commit drafts. Never write credentials, personal paths, private business drafts, or backups into shared skill files.

## Write and read back

1. Keep all four files in sync for one revision. Each carries the same version line and the spec AC table remains linked from every Story AC.
2. Write the four files as UTF-8 without altering the intended Markdown. Use a temporary sibling/staging directory when available, then rename it to the final version directory; do not leave partially written content presented as a complete pack.
3. Read back every file from its final path, decode it as UTF-8, and compare it with the intended content. Confirm all four filenames exist, each file is non-empty, no `〈…〉` placeholders remain, the required template headings/IDs/status tokens are present, and:
   - every Story AC points to an existing spec AC;
   - every spec AC has a Story mapping or an explicitly reported coverage gap.
4. Report to the user the version, directory, and obtainable file paths or links. Include the byte size and SHA-256 of `spec.md` so the next stage can preview the exact attachment; other file hashes are optional.
5. If the location is inaccessible, a write fails, or read-back differs, report which files are missing or unverified, do not call the pack saved or complete, keep the complete copyable drafts in the reply, and remove only temporary files created during this attempt.

## Requirement revisions

When the user revises the requirements, create a new version directory and update all four files together. Update `spec.md` and `stories.md` mappings and carry forward stable IDs unless the changed scope requires a new one. Preserve every earlier version unchanged; never edit history in place. Re-run the read-back checks and report the new paths.

## Readiness and boundaries

- If the input is not ready, do not create a four-file pack or complete version directory. Return only the unready `idea-context.md` with its status and next-step recommendation.
- Drafting and saving do not call Jira, upload attachments, or invoke `$jira-idea-create` automatically. No timers, daemons, or background sync are used; only act on the current request.
