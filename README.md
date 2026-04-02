# EndnoteTweak

EndnoteTweak is a practical toolkit for rescuing damaged or low-quality EndNote libraries on macOS by working on a copied `.enl` file instead of forcing repairs through the EndNote GUI.

This repository was built from a real repair session involving:

- broken and incomplete metadata imported from browser capture workflows
- unstable EndNote desktop behavior
- repeated write failures tied to internal EndNote helper indexes
- stale EndNote UI cache data that continued to display old values after the main library had already been repaired

The repository preserves the reusable parts of that work:

- operator notes
- a Codex skill
- ordered repair scripts
- a full end-to-end repair guideline

It intentionally excludes:

- EndNote library copies
- `.Data` attachments
- audit artifacts
- experiment outputs
- temporary caches

## What This Repo Contains

### Notes

Primary operational guide:

- [notes/endnote_end_to_end_repair_guide.md](./notes/endnote_end_to_end_repair_guide.md)

Supporting notebooks documenting the workflow and lessons:

- [notes/endnote_library_rescue_for_ai.md](./notes/endnote_library_rescue_for_ai.md)
- [notes/endnote_library_rescue_for_researchers.md](./notes/endnote_library_rescue_for_researchers.md)
- [notes/endnote_rescue_troubleshooting.md](./notes/endnote_rescue_troubleshooting.md)
- [notes/endnote_rescue_secret_sauce.md](./notes/endnote_rescue_secret_sauce.md)

### Codex Skill

A reusable Codex skill that encodes the full repair workflow:

- [skills/endnote-library-rescue/SKILL.md](./skills/endnote-library-rescue/SKILL.md)

### Scripts

Ordered entrypoints for the repair flow:

- [scripts/01_audit_endnote.sh](./scripts/01_audit_endnote.sh)
- [scripts/02_sync_endnote_doi.py](./scripts/02_sync_endnote_doi.py)
- [scripts/03_rescue_non_doi_by_title.py](./scripts/03_rescue_non_doi_by_title.py)
- [scripts/04_refresh_endnote_ui_cache.sh](./scripts/04_refresh_endnote_ui_cache.sh)

Shared helpers:

- [scripts/endnote_rescue/common.py](./scripts/endnote_rescue/common.py)

## Primary Guide

If you only read one document, read:

- [notes/endnote_end_to_end_repair_guide.md](./notes/endnote_end_to_end_repair_guide.md)

It covers:

- triage
- audit
- DOI-backed repair
- non-DOI rescue
- helper-index recovery
- stale `sdb.eni` diagnosis
- safe production replacement with attachment preservation

## Key Lessons

### 1. EndNote `.enl` files are SQLite, but not plain SQLite

Writes are not safely handled by stock `sqlite3` alone because EndNote relies on:

- custom collations
- custom functions
- trigger-maintained helper tables

### 2. GUI pain can come from internal helper index damage

The largest hidden issue in this case was not only bad metadata. A helper sort index in `refs_ord` drifted into an unhealthy state and contributed to poor desktop behavior.

### 3. DOI-first repair gives the highest return

The best automation sequence is:

1. audit
2. DOI-backed metadata sync
3. non-DOI title rescue
4. cache refresh if the UI still looks stale

### 4. EndNote UI may not reflect the repaired `.enl`

The desktop app can continue reading stale sidecar metadata from:

- `My Library.Data/sdb/sdb.eni`

That means a repaired `.enl` can be correct while the EndNote GUI still looks wrong. In this repo, `scripts/04_refresh_endnote_ui_cache.sh` exists specifically for that case.

## Intended Workflow

### Step 1. Work on a copy

Never start on the original library. Copy the `.enl` first.

### Step 2. Audit

```bash
zsh scripts/01_audit_endnote.sh "My EndNote Library copy.enl" audit_run
```

### Step 3. Repair DOI-backed records

```bash
ENDNOTE_FIX_MODE=full_doi \
ENDNOTE_FIX_MIN_ID=1 \
ENDNOTE_FIX_LIMIT=150 \
ENDNOTE_FIX_FETCH_WORKERS=4 \
ENDNOTE_FIX_JITTER_MIN=0.3 \
ENDNOTE_FIX_JITTER_MAX=1.1 \
ENDNOTE_REBUILD_REFS_ORD_INDEX=1 \
python3 scripts/02_sync_endnote_doi.py "My EndNote Library copy.enl" audit_batch
```

### Step 4. Rescue non-DOI records by exact title match

```bash
python3 scripts/03_rescue_non_doi_by_title.py \
  "My EndNote Library copy.enl" \
  "audit_final_fullsync/fix_harder_without_doi.csv" \
  audit_non_doi_rescue
```

### Step 5. Refresh the UI cache if EndNote still shows old values

EndNote must be closed first.

```bash
zsh scripts/04_refresh_endnote_ui_cache.sh \
  "My EndNote Library copy.enl" \
  "My EndNote Library copy.Data"
```

### Step 6. Replace the original safely when ready

Do not replace the production library until the repaired copy has been audited, spot-checked, and, if needed, cache-refreshed.

If the repaired copy only contains the fixed `.enl`, pair it with the original `.Data/` folder so attachments are preserved.

The detailed replacement guidance is in:

- [notes/endnote_end_to_end_repair_guide.md](./notes/endnote_end_to_end_repair_guide.md)

## Troubleshooting Summary

### `database is locked`

EndNote is still open.

### `no such collation sequence` or `no such function`

The write client is missing EndNote-specific SQLite behavior.

### `database disk image is malformed` during updates

Check `refs_ord` integrity and rebuild the helper index.

### EndNote still shows stale journal or page values

Compare:

- the repaired `.enl`
- `My Library.Data/sdb/sdb.eni`

If they disagree, refresh the sidecar cache.

## Design Principles Used Here

- keep the original library untouched
- make all high-confidence fixes on a copy
- parallelize metadata fetches, not database writes
- accept only exact title matches for non-DOI rescue
- leave logs and audit artifacts outside version control

## Living Test

This repository also contains a minimal reproducible fixture and a living repair test:

- [tests/README.md](./tests/README.md)
- [scripts/05_make_test_fixture.py](./scripts/05_make_test_fixture.py)

## Why This Repo Exists

This is not a general citation manager project. It is a distilled recovery method for a specific but common failure pattern:

- EndNote library metadata becomes degraded over time
- GUI-based repair is too painful
- direct database repair is risky without EndNote-specific safeguards

This repository captures a workflow that was tested on a real damaged library and reduced both structural instability and metadata corruption substantially.
