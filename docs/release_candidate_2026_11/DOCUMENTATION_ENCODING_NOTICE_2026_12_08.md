# Documentation Encoding Notice ? 8 December 2026

## Purpose
This notice records the encoding limitation found during the release-closure review. It does not replace historical project documentation or reconstruct text whose original characters are unavailable.

## Current authoritative status reference
Use `ENCODING_SAFE_CURRENT_SUMMARY_2026_12_08.md` for the current, UTF-8-verified closure summary and its explicit scientific and coverage limitations. That file is the bounded current-status reference; it is not a replacement for the historical roadmap or execution SOP.

## Affected historical documents
The following files contain legacy text corruption and must be treated as historical context, not as authoritative current execution instructions, until repaired from a verified original source:

- `README.md`
- `docs/release_candidate_2026_11/PROJECT_ROADMAP.md`
- `docs/release_candidate_2026_11/REPRODUCIBILITY.md`

A repository-history scan found no clean copy of these exact paths in available refs or dangling Git commits. Earlier backup copies of roadmap and SOP are readable UTF-8 but are historical planning documents and cannot safely replace the current release-candidate versions.

## Handling rules
1. Do not bulk-replace question marks, mojibake sequences, or Unicode punctuation by guesswork.
2. Do not restore historical planning backups over current release-candidate documents.
3. Preserve existing local edits and backups until an original source is verified.
4. Reconstruct affected passages only from independently verified source material, with a review trail.
5. Keep the release status `PARTIALLY_COMPLETE` until the scientific and documentation gates are actually resolved.

## Scope
This notice records a documentation-integrity limitation only. It makes no scientific correction, changes no production data, and does not claim the project is fully released.
