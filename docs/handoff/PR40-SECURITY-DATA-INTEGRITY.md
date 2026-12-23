# PR handoff: security and data-integrity fixes

## Goal
Resolve concrete, still-unresolved review findings on already merged PRs #36 and #39. Treat this as a correctness/security hotfix, not a refactor.

## Required fixes

### 1. XAI CLI must never overwrite its source raster
File: `src/aurora_xai/cli.py`
- Before any output write, resolve and compare input/output paths.
- Reject identical paths and filesystem aliases where practical (resolved path, symlink, hard-link/inode checks on supported platforms).
- Fail with a clear non-zero CLI error and leave the input bytes unchanged.
- Add regression tests for identical path, symlink alias and hard-link alias where supported.

### 2. Make `--resolution` truthful
File: `src/aurora_xai/cli.py`
- Current review finding: the value is recorded in report configuration but analysis remains at native raster resolution.
- Either implement documented, geospatially correct resampling and test it, OR remove/rename the option so the report cannot claim a resolution that was not applied.
- Do not silently change the native-resolution default.
- Record source resolution and effective analysis resolution separately when applicable.

### 3. Restrict untrusted pilot intake to actual GeoTIFF
File: `scripts/prepare_mg_pilot.py`
- Open inputs with an explicit GTiff driver allow-list, not unconstrained driver discovery.
- Reject VRT and other formats even if the filename ends in `.tif`.
- Add tests using a VRT descriptor renamed to .tif and a valid GTiff control.

### 4. Bind metadata and hash to the same stable input
File: `scripts/prepare_mg_pilot.py`
- Address the time-of-check/time-of-use issue: metadata must not describe one file while SHA-256 describes a replacement.
- Use a stable snapshot/open-file strategy or verify file identity/size/mtime before and after hashing and abort if changed.
- Document exactly what bytes the digest covers.

## Acceptance criteria
- [ ] Regression tests cover all four findings.
- [ ] Source raster remains byte-for-byte unchanged on rejected output collisions.
- [ ] Reports distinguish source resolution from effective processing resolution.
- [ ] VRT/indirect-source input is rejected.
- [ ] Input mutation during intake fails safely; manifest is never emitted with mismatched metadata/hash.
- [ ] Ruff, full pytest suite, CLI smoke tests and security/dependency checks pass.
- [ ] No new heavy dependency, GPU requirement, paid service or network requirement is introduced.
- [ ] Update the evidence register and changelog with the actual tested commit.

## Constraints
Keep CPU-first and preserve existing public CLI behavior unless a documented correction is necessary. Do not claim the findings are resolved until the new tests pass. Do not merge this PR before review and CI pass.
