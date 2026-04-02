# EndNote Library Rescue Notebook for Researchers Working with AI

## Purpose

This notebook explains how a non-AI researcher can collaborate effectively with an AI to rescue a damaged or messy EndNote library.

The goal is not to teach SQLite internals. The goal is to help you set up the task so the AI can repair the library safely and fast.

## What You Should Provide Up Front

Give the AI these facts immediately:

- the exact path of the `.enl` file
- whether EndNote is currently open
- whether the original library must remain untouched
- whether the paired `.Data` folder matters for this task
- whether Word is relevant or should be ignored
- what you want fixed first:
  - DOI-backed metadata
  - malformed fields
  - non-DOI rescue
  - formatting edge cases

Good example:

```text
The library is at /path/to/My EndNote Library.enl.
Please copy only the database into the current workspace and leave the original unchanged.
EndNote is closed.
Focus on the EndNote library, not the Word file.
```

## How to Help AI Work Safely

### 1. Require repair on a copy

Always say:

- do not modify the original first
- work on a copied `.enl`

This gives you rollback safety.

### 2. Close EndNote before database work

If EndNote is open:

- the file may be locked
- audits may be inconsistent
- repairs may fail

### 3. Approve network lookups when metadata repair needs them

If the AI needs Crossref or OpenAlex:

- approve those runs
- expect repair to proceed in batches if the network is flaky

### 4. Ask for audit files, not only status messages

Useful outputs to request:

- missing-field CSV
- malformed-field CSV
- applied-change log
- unresolved-record list

This lets you inspect the repair rather than trusting a vague summary.

### 5. If EndNote still looks wrong, ask the AI to verify the cache layer

EndNote desktop may still show stale values even after the main `.enl` has been repaired.

Ask the AI to compare:

- the repaired `.enl`
- `My Library.Data/sdb/sdb.eni`

If they differ, the AI should refresh the cache while EndNote is closed.

## What the AI Can Usually Repair Well

### DOI-backed records

These are the easiest and safest to repair.

AI can often fill or correct:

- author list
- year
- article title
- journal title
- DOI URL
- volume
- issue
- pages

### Obvious formatting junk

Examples:

- `Year` stored as `2024-03-15`
- `Issue` polluted with `Volume 46, 2017`
- pages stored as `NA-NA`

### Searchable non-DOI leftovers

If title and author are present, AI can often recover metadata by exact-title lookup.

## What the AI Cannot Safely Guess

These should usually be skipped unless you manually confirm:

- blank records with no title and no author
- vague title fragments
- records in Chinese or specialized sources without stable identifiers, unless a good exact source is found
- “similar” title matches that are not exact

## Suggested Collaboration Sequence

### Stage 1. Stabilize

Tell the AI:

- make a working copy
- inspect the library itself
- ignore Word unless needed

### Stage 2. Audit

Ask for:

- summary counts
- missing fields
- malformed fields
- DOI-backed recoverable records
- non-DOI difficult records

### Stage 3. Repair DOI-backed records first

This gives the highest return with the lowest risk.

### Stage 4. Handle non-DOI records second

Ask the AI to:

- recover only exact title matches
- log unresolved cases instead of guessing

### Stage 5. Review residual risk

Ask for:

- final summary
- unresolved list
- explicit note of what still needs manual checking

## Prompts That Help

Good prompts:

- “Leave the original untouched and work on a copied `.enl`.”
- “Focus on the EndNote library, not Word.”
- “Use DOI metadata as authoritative.”
- “Only rescue non-DOI records when the title match is exact.”
- “Give me CSV logs of what changed and what remains unresolved.”

Bad prompts:

- “Fix everything automatically.”
- “Just make it correct somehow.”
- “Use any close match.”

Those increase the chance of wrong overwrites.

## Troubleshooting Guide for Researchers

### EndNote freezes constantly

Possible cause:

- internal helper index damage, not just too many records

What to ask AI:

- inspect structural health of the copied `.enl`
- check whether helper tables like sort caches are damaged

### EndNote still shows old values after a successful repair

Possible cause:

- EndNote is reading stale sidecar data from `My Library.Data/sdb/sdb.eni`

What to ask AI:

- compare the same record in `.enl` and `sdb.eni`
- refresh `sdb.eni` from the repaired `.enl`

### AI says the database is locked

Meaning:

- EndNote is still open

What to do:

- close EndNote
- rerun on the copy

### AI says it can read but not safely write with plain SQLite

Meaning:

- EndNote uses custom internals that standard SQLite tools do not fully support

What to do:

- let the AI use a custom repair script instead of direct `sqlite3` updates

### Network lookups are very slow

Meaning:

- metadata sources are timing out or rate-limiting

What to do:

- allow batch processing
- accept retry and random sleep behavior
- prioritize high-value records first

### Many missing `Issue` or `Pages` remain after repair

Meaning:

- some items legitimately have no issue number
- some modern papers use article numbers instead of page ranges
- some preprints are not journal articles

Do not assume every blank is wrong.

## Secret Sauce for Researchers

### Secret Sauce 1. Ask AI to preserve evidence

The repair is much more trustworthy when the AI leaves:

- a repaired copy
- a pre-fix backup
- applied change logs
- unresolved lists

### Secret Sauce 2. DOI-first wins

If time is limited, spend it on DOI-backed records first. That fixes the majority of citation damage with much less risk.

### Secret Sauce 3. Exact-title rescue only

For non-DOI records, exact-title rescue is the difference between disciplined recovery and library corruption.

### Secret Sauce 4. “Bad GUI” may mean “bad internal index”

If EndNote feels absurdly slow for a moderate library, the hidden problem may be structural, not user error.

### Secret Sauce 5. “Wrong GUI” may mean “stale sidecar cache”

If EndNote shows old journal or page values even after a confirmed repair, the GUI may be reading a stale `sdb.eni` copy.

## Final Checklist Before Replacing Your Working Library

1. Confirm the repaired copy opens.
2. Confirm the repaired copy is structurally clean.
3. Review unresolved records.
4. Spot-check several repaired citations you care about most.
5. Only then consider promoting the repaired copy into normal use.

## Files Worth Keeping Beside the Repaired Copy

- the pre-fix `.enl` backup
- final audit summary
- non-DOI unresolved list
- applied DOI rescue logs
