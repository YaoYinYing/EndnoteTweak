# EndNote Rescue Secret Sauce

## 1. The library was not only “messy”; it was internally unstable

The key hidden discovery was that the EndNote helper sort index `refs_ord_keys_index` could be damaged even while `quick_check` on the library still looked clean.

That explains why EndNote desktop could feel far worse than the library size suggested.

## 2. The right architecture is hybrid

- copy the `.enl`
- audit locally
- fetch metadata remotely
- write locally in one thread

This is the right balance between speed and safety.

## 3. Drop/rebuild the sort index during bulk repairs

This was the most important operational trick.

Without it:

- large repair passes intermittently failed

With it:

- the copied library stayed writable and structurally valid

## 4. DOI-first is the highest-yield recovery strategy

DOI-backed records offer the best combination of:

- high confidence
- high automation rate
- low manual review burden

## 5. For non-DOI records, exact-title discipline matters more than ambition

Aggressive fuzzy matching would have produced wrong records.

Exact-title acceptance plus unresolved logging gave a better final library.

## 6. Parallel fetch works; parallel write does not

Parallel metadata requests improved throughput.

But the `.enl` database itself should still be updated serially.

## 7. EndNote rescue should always leave evidence

The repair is much more trustworthy when it leaves:

- backup copies
- audit CSVs
- applied change logs
- unresolved lists

## 8. The GUI may not be showing the repaired `.enl`

One of the most important practical discoveries was that EndNote desktop can continue showing stale metadata from:

- `My Library.Data/sdb/sdb.eni`

So a repair is not fully verified until:

- the main `.enl` is checked
- the sidecar `sdb.eni` is checked
- the two agree on the same record ids
