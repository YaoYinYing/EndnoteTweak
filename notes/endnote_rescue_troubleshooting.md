# EndNote Rescue Troubleshooting

## Structural Errors

### `database is locked`

Cause:

- EndNote is open on the library

Fix:

- close EndNote
- work on a copied `.enl`

### `no such collation sequence: ENCIN_Base`

Cause:

- using plain SQLite write path without EndNote custom collations

Fix:

- register EndNote collations in the repair client

### `no such function: EN_MAKE_SORT_KEY`

Cause:

- EndNote update triggers require the custom function

Fix:

- register `EN_MAKE_SORT_KEY`

### `database disk image is malformed` during update

In this recovery, the usual cause was:

- broken `refs_ord_keys_index`

Fix:

1. verify `pragma quick_check`
2. verify `pragma integrity_check(refs_ord)`
3. drop and recreate `refs_ord_keys_index`

### GUI shows old values even though the `.enl` is fixed

Cause:

- stale UI/cache sidecar at `My Library.Data/sdb/sdb.eni`

Fix:

1. close EndNote
2. compare the same record ids in `.enl` and `sdb.eni`
3. back up `sdb.eni`
4. replace `sdb.eni` with the repaired `.enl`
5. reopen EndNote and verify

## Network Errors

### HTTP/2 framing error

Fix:

- force `curl --http1.1`

### SSL connection timeout

Fix:

- retries
- smaller batches
- random jitter

### DNS resolve timeout

Fix:

- retries
- smaller batches
- rerun later if upstream network is unstable

## Metadata Problems

### Many DOI-backed records still missing `Issue`

Possible reasons:

- source has no issue
- article is a preprint
- article uses article number instead of classic pagination

### Many `Pages` blanks remain

Possible reasons:

- article number publication model
- preprint source
- sparse Crossref/OpenAlex metadata

### Non-DOI record not repaired

Possible reasons:

- no exact title match
- title too generic
- record is blank stub
- language/source not well indexed online

## Decision Rules

- parallelize fetches, not writes
- exact title match for non-DOI rescue only
- rebuild `refs_ord_keys_index` around large update passes
- refresh `sdb.eni` when GUI and `.enl` disagree
- skip doubtful matches
