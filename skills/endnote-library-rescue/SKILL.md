---
name: endnote-library-rescue
description: Repair messy or unstable EndNote `.enl` libraries by auditing missing and malformed fields, syncing DOI-backed records from Crossref/OpenAlex, rescuing non-DOI records by exact title match, rebuilding fragile EndNote sort indexes when bulk writes cause failures, and refreshing stale `sdb.eni` UI caches when EndNote still shows old values. Use when working on a copied EndNote library file on macOS and the goal is safe metadata repair without touching the original first.
---

# EndNote Library Rescue

Use this skill when the task is to repair an EndNote library copy at the `.enl` level rather than fixing citations manually in the EndNote GUI.

## Workflow

1. Work on a copied `.enl`, not the original.
2. Close EndNote before database work.
3. Run the audit first:
   - [`scripts/01_audit_endnote.sh`](../../scripts/01_audit_endnote.sh)
4. Repair DOI-backed records in batches:
   - [`scripts/02_sync_endnote_doi.py`](../../scripts/02_sync_endnote_doi.py)
5. Rescue non-DOI leftovers only by exact title match:
   - [`scripts/03_rescue_non_doi_by_title.py`](../../scripts/03_rescue_non_doi_by_title.py)
6. If EndNote UI still shows old values, refresh the sidecar cache:
   - [`scripts/04_refresh_endnote_ui_cache.sh`](../../scripts/04_refresh_endnote_ui_cache.sh)
7. Re-run the audit after each major pass.

## Safety Rules

- Never start on the original `.enl`.
- Keep single-threaded SQLite writes.
- Parallelize metadata fetches only.
- If bulk writes fail with apparent corruption, inspect `refs_ord` integrity and rebuild `refs_ord_keys_index`.
- If EndNote still displays stale metadata after `.enl` repair, refresh `My Library.Data/sdb/sdb.eni` from the repaired `.enl` while EndNote is closed.
- Skip uncertain title matches instead of guessing.

## Operational Notes

- EndNote `.enl` files are SQLite, but writes require EndNote-specific collations and functions.
- The main hidden instability may be the helper sort index, not the core `refs` table.
- EndNote UI may read stale data from `My Library.Data/sdb/sdb.eni`; repairing the `.enl` alone may not update what the GUI displays.
- Modern records may legitimately lack classic issue or page data; do not assume every blank field is wrong.

## Batch Commands

Audit:

```bash
zsh scripts/01_audit_endnote.sh "My EndNote Library copy.enl" audit_run
```

DOI sync:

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

Non-DOI rescue:

```bash
python3 scripts/03_rescue_non_doi_by_title.py \
  "My EndNote Library copy.enl" \
  "audit_final_fullsync/fix_harder_without_doi.csv" \
  audit_non_doi_rescue
```

Refresh UI cache after repair:

```bash
zsh scripts/04_refresh_endnote_ui_cache.sh \
  "My EndNote Library copy.enl" \
  "My EndNote Library copy.Data"
```

## Read When Needed

- AI-oriented method notebook:
  - [`notes/endnote_library_rescue_for_ai.md`](../../notes/endnote_library_rescue_for_ai.md)
- Researcher collaboration notebook:
  - [`notes/endnote_library_rescue_for_researchers.md`](../../notes/endnote_library_rescue_for_researchers.md)
- Troubleshooting:
  - [`notes/endnote_rescue_troubleshooting.md`](../../notes/endnote_rescue_troubleshooting.md)
- Key heuristics:
  - [`notes/endnote_rescue_secret_sauce.md`](../../notes/endnote_rescue_secret_sauce.md)
