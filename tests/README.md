# Test Fixture and Living Repair Test

This directory contains a minimal reproducible EndNote repair fixture derived from sampled DOI-backed records from the original library.

The purpose of this fixture is to verify that the documented repair workflow still works on a small, intentionally corrupted `.enl` without requiring the full original library.

## Files Included

- [fixture_case/Fixture EndNote Library.enl](./fixture_case/Fixture%20EndNote%20Library.enl)
- [fixture_case/Fixture EndNote Library.Data/sdb/sdb.eni](./fixture_case/Fixture%20EndNote%20Library.Data/sdb/sdb.eni)
- [../scripts/05_make_test_fixture.py](../scripts/05_make_test_fixture.py)

The committed fixture is the broken starting state for the test.

It deliberately contains DOI-backed records with fields such as:

- abbreviated or polluted journal names
- blank pages
- blank volume/issue
- malformed `Year`
- non-DOI URLs instead of DOI URLs

## What the Fixture Represents

The fixture currently samples these record ids from the source library:

- `9`
- `11`
- `15`
- `18`
- `23`
- `27`
- `57`
- `1701`

The generator prunes the copied library down to only those references and then corrupts selected fields to create a repeatable repair target.

## Living Repair Test

Run the test in this order.

### 1. Rebuild the fixture from source data

```bash
python3 scripts/05_make_test_fixture.py
```

This resets the fixture to the broken starting state.

### 2. Audit the broken fixture

```bash
zsh scripts/01_audit_endnote.sh \
  "tests/fixture_case/Fixture EndNote Library.enl" \
  "tests/fixture_case/audit_before"
```

Expected pre-repair summary from this case:

- `total_refs=8`
- `volume_missing=3`
- `issue_missing=3`
- `pages_missing=7`

### 3. Repair DOI-backed fields

```bash
ENDNOTE_FIX_MODE=full_doi \
ENDNOTE_FIX_MIN_ID=1 \
ENDNOTE_FIX_LIMIT=20 \
ENDNOTE_FIX_FETCH_WORKERS=4 \
ENDNOTE_FIX_JITTER_MIN=0.1 \
ENDNOTE_FIX_JITTER_MAX=0.3 \
ENDNOTE_REBUILD_REFS_ORD_INDEX=1 \
python3 scripts/02_sync_endnote_doi.py \
  "tests/fixture_case/Fixture EndNote Library.enl" \
  "tests/fixture_case/audit_after_doi"
```

Observed successful result in this repository:

- `Applied 8 updates`

Expected post-repair summary from this case:

- `volume_missing=0`
- `pages_missing=0`
- `issue_missing=1`

The remaining missing issue is acceptable because that source record does not expose an issue number in the fetched metadata.

### 4. Refresh the EndNote UI cache copy

```bash
zsh scripts/04_refresh_endnote_ui_cache.sh \
  "tests/fixture_case/Fixture EndNote Library.enl" \
  "tests/fixture_case/Fixture EndNote Library.Data"
```

This makes the fixture sidecar cache match the repaired `.enl`.

### 5. Verify exact records

The most useful records to inspect are:

- `57`
- `1701`

Expected repaired values:

- record `57`
  - journal `Journal of Texture Studies`
  - volume `52`
  - issue `1`
  - pages `71-80`
- record `1701`
  - journal `Nature Catalysis`
  - volume `1`
  - issue `11`
  - pages `878-888`

## What Is Excluded

The repository intentionally does not keep:

- generated audit outputs under the fixture
- cache refresh backup files such as `sdb.eni.before_refresh`

Those are regenerated during testing and should remain disposable.

## Why This Test Matters

This is not a unit test in the conventional software sense. It is a living integration test for the rescue workflow.

It verifies all of the important behavior together:

- `.enl` audit
- DOI-based repair
- EndNote-specific index handling
- cache-side refresh for UI consistency

