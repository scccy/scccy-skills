# Spec attachments for an Idea

Apply these rules when an Idea batch includes a spec: a new Idea plus spec, reuse of an existing Idea, spec-only supplement, or a later revision. Attach only the complete `spec.md`. Never attach `idea-context.md`, `idea.md`, `stories.md`, `README.md`, or any whole workspace directory. Do not require or add a spec for Idea Context-only registration. Tasks-for-an-existing-Story mode does not touch the Idea or its attachments.

## Exact file, version, and fingerprint

- Prefer the exact saved `04-spec/vNNN/spec.md` file from the Idea workspace. For an older draft that contains the spec only as Markdown body, encode that exact spec text as UTF-8 `spec.md` bytes without rewriting it. If the spec body is mixed with the Idea body, show exactly which text is the spec.
- Carry the spec revision as the attachment version (for example `v001`). If an older draft has no version, assign and display one (initial `v001`, or the next version for a revision). Record the workspace and upstream version in the publish batch.
- Compute the size in bytes and SHA-256 over the exact upload bytes. Do not hash a summarized or reflowed version.
- Use `spec.md` as the initial filename unless the project already has a convention. For new content that is a revision, use a distinguishable versioned filename such as `spec-v002.md` while keeping earlier attachments. Never overwrite or delete an old attachment.

## One exact preview

Include the attachment in the same preview as the Idea/Story batch. Save the preview to `05-publish/bNNN/jira-write-preview.md` in the workspace and update `README.md`. Show:

- target Idea (draft ID for a new Idea, or the verified existing Idea key);
- version, filename, size in bytes, and SHA-256;
- action: add (`新增`) or reuse (`复用`);
- full reviewable `spec.md` text, or an exact file path/link the user can actually open. If the file is not accessible to the user, include the full text.

Upload only after explicit human approval of that exact preview. An already-given approval of this exact unchanged batch is sufficient; do not ask again. If the spec content, version, filename, size, hash, target, action, upstream version, or another part of the batch changes, write a new `bNNN` preview and get approval before uploading. Never reuse an approval after its upstream spec or Story version changed materially.

An attachment-only supplement or revision for an existing Idea is a valid batch: it does not create another Idea and does not change the Idea Description or relationships. Keep the existing Idea record intact.

## Pre-upload checks and deduplication

1. Verify the approved version, target, filename, size, and SHA-256 against the exact bytes to upload. For a new Idea, create or reuse the approved Idea first and use its verified key as the target; if Idea creation fails, do not upload an orphan attachment.
2. List the target Idea's existing attachments using the user's authorized Jira access. Download or read the actual attachment content needed to compare SHA-256 values. Do not deduplicate by filename or size alone.
3. If any existing attachment has identical SHA-256 content, mark the action `复用` and record its attachment ID and filename; do not upload a duplicate.
4. If different content exists, add the new version as a new attached file, keeping all old attachments and their history. If the target Idea, approved bytes, or an existing attachment state changed since preview, stop and refresh the preview in a new `bNNN` instead of uploading.
5. If required attachment read/download permission is missing, stop before writing and report the missing permission; do not claim an upload can be verified.

## Upload and read-back

Upload only the exact approved `spec.md` bytes to the verified target. A temporary/staged upload response, an upload API success without visibility, or a matching filename is not success.

After upload, read back from Jira:

- the target Idea key and link;
- the attachment ID and filename on that Idea;
- the downloaded attachment content, and its SHA-256 compared with the approved bytes.

Record the result in `05-publish/bNNN/jira-write-result.md` and update `README.md` (known keys, draft-to-ticket mapping, batch result, actual submission scope). Mark the attachment verified only when the target Idea, attachment ID, filename, and downloaded SHA-256 all match. If the attachment is not yet visible or still staged, report `UNVERIFIED` rather than retrying blindly; read back before any later action.

## Failure, recovery, and status

Before any retry, read back the target Idea and attachments and compare actual content hashes. Avoid duplicate uploads and never delete old attachments. If recovery changes the batch, write a new preview and obtain approval.

- `NOT_WRITTEN`: authorization, target, or connector checks failed before any approved write; nothing was created or uploaded. Name the missing permission or connector.
- `PARTIAL`: some approved items landed (for example the Idea was created or reused or another item succeeded), but the attachment or another approved item failed or remains unverified; list what is verified and what is missing.
- `UNVERIFIED`: an upload returned success or timed out, or was staged/not visible, or the downloaded content's SHA-256 does not match the approved bytes, so success cannot be confirmed. Report the observed attachment ID/filename if known and what was checked; do not claim success.
- `VERIFIED`: all approved writes and the attachment read-back passed, including the downloaded SHA-256 match.

For permission failure, stop before writing if possible. For a timeout or ambiguous upload, read back first: if the exact content exists, reuse/verify it instead of uploading again; if it does not appear, leave it `UNVERIFIED` and report. For a hash mismatch, keep the existing attachment(s), report the mismatch, and require an updated preview before any replacement upload. Do not use timers, daemons, or background sync; do all checks within the current turn.