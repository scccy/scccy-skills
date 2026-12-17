# Context attachments for an Idea

Apply these rules when an Idea batch includes a spec: a new Idea with spec, reuse/update of an existing Idea, a supplement or revision, or a later context update. A spec-containing Idea publish must attach exactly the three complete local root files `clear.md`, `align.md`, and `spec.md` to the same target Idea, and verify each one. Never attach only `spec.md`, never substitute the Idea Description or a summary for a file, and never downgrade or bypass this requirement. Never attach `stories.md`, `tasks/`, `jira/`, `README.md`, raw source material, or the whole workspace directory.

For an early Idea that has no spec yet (for example Idea-only registration or Idea plus Stories before a spec exists), attach only the context of completed stages: `clear.md` once intake/clear context is saved, plus `align.md` only when alignment is completed and explicitly confirmed. Never fabricate `spec.md`, upload a placeholder, or describe the spec as complete. Once a spec exists, the full three-file rule applies to every new, updated, supplemented, or revised publish of that Idea.

Every attached file must stand alone for a Jira reader. `clear.md` summarizes the initial intake, the relevant content of each source, and all clarification rounds; `align.md` states the current confirmed target and its provenance; `spec.md` contains the complete requirements derived from the confirmed `align.md`. Key context must not be available only through a local path or a private link. Fully merge any legacy intake, upstream document, or old context file needed for understanding into the corresponding fixed file; do not attach raw private source material or entire conversations.

If any of the three files is missing, stale, inconsistent with the others, based on an outdated upstream revision, or built on unconfirmed alignment, stop. Complete or reconcile the files in place first, update `README.md`, append a new preview section, and obtain new approval before uploading. Tasks-for-an-existing-Story mode does not touch the Idea or its attachments.

## Exact files, revisions, and fingerprints

- Prefer the exact saved root `clear.md`, `align.md`, and `spec.md` files from the Idea workspace (they are the single fixed files; there are no `vNNN` stage directories or `idea.md` copies). For an older draft whose spec exists only as Markdown body, encode that exact spec text as UTF-8 `spec.md` bytes without rewriting it; if the spec body is mixed with the Idea body, show exactly which text is the spec. A missing context file must first be created from confirmed sources in the workspace; never fabricate one during upload.
- Carry each file's document revision (`R1`, `R2`, ...) as its attachment version; do not create a new local file for a revision. If an older draft has no revision, assign and display one (initial `R1`, or the next revision for a change). Record the workspace, upstream revisions, and fingerprints in the preview batch. Updating a local file in place does not modify or delete an existing Jira attachment; Jira attachments are separate published copies.
- Compute byte size and SHA-256 over the exact upload bytes of each file. Do not hash a summarized or reflowed version.
- Use the logical filenames `clear.md`, `align.md`, and `spec.md` unless the project already has a convention. For changed content in a revision, use a distinguishable versioned actual filename such as `spec-r2.md`, `clear-r2.md`, or `align-r2.md`, keep the logical filename mapping in the preview/result, and keep every earlier attachment. Never overwrite or delete an old attachment.

## One exact preview

Include all approved context attachments in the same preview as the Idea/Story batch. Append the preview as a `## 批次 bNNN` section in the workspace `jira/preview.md` and update `README.md`. Show, for each file:

- target Idea (draft ID for a new Idea, or the verified existing Idea key);
- logical filename (`clear.md`, `align.md`, or `spec.md`) and actual upload filename;
- document revision/fingerprint, byte size, and SHA-256;
- action: add (`新增`) or reuse (`复用`);
- full reviewable text, or an exact file path/link the user can actually open. If the file is not accessible to the user, include the full text.

For a spec-containing publish, the preview must list all three files and state that all three are required and verified as a set. List the completed-stage set for an early Idea and state that no spec exists yet. Upload only after explicit human approval of that exact preview. An already-given approval of this exact unchanged batch is sufficient; do not ask again. If any required file's content, revision/fingerprint, logical or actual filename, size, hash, target, action, upstream revision, or another part of the batch changes, append a new `bNNN` preview section and get approval before uploading. Never reuse an approval after its upstream file or Story revision changed materially, and never replay an old batch approval for a new batch.

An attachment-only supplement or revision for an existing Idea is a valid batch: it does not create another Idea and does not change the Idea Description or relationships. When a spec exists, reuse matching approved existing attachments and add or replace only the changed/missing files as one batch; all three files must be present and verified after the batch. Keep the existing Idea record intact.

## Pre-upload checks and deduplication

1. Verify every approved file's revision, target, logical and actual filename, byte size, and SHA-256 against the exact bytes to upload. For a spec-containing batch, confirm all three files are current and mutually consistent; for an early Idea, confirm only completed stages are claimed. For a new Idea, create or reuse the approved Idea first and use its verified key as the target; if Idea creation fails, do not upload orphan attachments.
2. List the target Idea's existing attachments using the user's authorized Jira access. Download or read the actual attachment content needed to compare SHA-256 values. Do not deduplicate by filename or size alone.
3. Deduplicate by target Idea + logical filename + content SHA-256. If an existing attachment matches all three, mark the action `复用` and record its attachment ID and filename; do not upload a duplicate.
4. If content differs or an existing attachment is missing, add the new version as a new attached file while keeping all old attachments and their history. If the target Idea, approved bytes, or an existing attachment state changed since preview, stop and append a new `bNNN` preview instead of uploading.
5. If required attachment read/download permission is missing, stop before writing and report the missing permission; do not claim an upload can be verified.

## Upload and read-back

Upload only the exact approved bytes of each approved file to the verified target Idea. A temporary/staged upload response, an upload API success without visibility, or a matching filename alone is not success. Upload and verify every required context file; a spec-containing batch is not complete when only `spec.md` has landed.

After upload, read back from Jira for each file:

- the target Idea key and link (must be the same target for all three files);
- the attachment ID and actual filename on that Idea;
- the attachment size in bytes;
- the downloaded attachment content, and its SHA-256 compared with the approved bytes.

Append the result as the matching `## 批次 bNNN` section in `jira/result.md` and update `README.md` (known keys, draft-to-ticket mapping, batch result, actual submission scope). Mark each attachment verified only when the target Idea, attachment ID, filename, size, and downloaded SHA-256 all match. Record per-file and whole-batch results separately. Mark the batch `VERIFIED` only when every required context file and every other approved write is verified. If any file is not yet visible, still staged, timed out, or mismatched, report `PARTIAL` or `UNVERIFIED` rather than retrying blindly, and do not continue with dependent Story or relationship writes until all required context attachments are verified.

## Failure, recovery, and status

Before any retry, read back the target Idea and attachments and compare actual content hashes and metadata. Retry only missing files, avoid duplicate uploads, and never delete old attachments. If recovery changes the batch, append a new preview section and obtain approval.

- `NOT_WRITTEN`: authorization, target, connector, self-contained context, or required-file checks failed before any approved write; nothing was created or uploaded. Name the missing permission, connector, or file.
- `PARTIAL`: some approved items landed (for example the Idea was created or reused, or one or two context files uploaded and verified), but another approved file or item failed or remains unverified; list what is verified and what is missing. Do not report full success or continue dependent Story/relationship writes.
- `UNVERIFIED`: an upload returned success or timed out, or was staged/not visible, or the downloaded content's SHA-256, target, filename, or size does not match the approved bytes, so success cannot be confirmed. Report the observed attachment ID/filename if known and what was checked; do not claim success.
- `VERIFIED`: every approved write and every required context file's read-back passed, including the target Idea, attachment ID, filename, size, and downloaded SHA-256 match.

For permission failure, stop before writing if possible. For a timeout or ambiguous upload, read back first: if the exact approved content already exists on the target Idea, reuse/verify it instead of uploading again; if it does not appear, leave it `UNVERIFIED` and report. For a hash or metadata mismatch, keep the existing attachment(s), report the mismatch, and require an updated preview before any replacement upload. Do not use timers, daemons, or background sync; do all checks within the current turn.
