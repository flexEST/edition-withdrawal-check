# Edition Withdrawal Check

Before closing a digital publication withdrawal, check whether the edition is still represented in release catalogs, mirrors, search exports, downloadable assets, or cached manifests. One PDF can be gone while an EPUB for another locale is still registered. Conversely, a cover image referenced by both a withdrawn edition and a live edition is not automatically safe to delete.

This offline Python command reads a snapshot and prints a deterministic JSON audit. It does not contact a service, delete anything, or guess which variant of a reused URL is being served.

## Try it

Python 3.9+, no packages needed:

```sh
python3 audit.py examples/review.json
python3 -m unittest -v
```

The sample exits 1: an old French EPUB is still live, a cached alias and cover need ownership review, and the search scan was partial. Output is intended for release review or a CI gate.

## Input format

See the sample for a complete input. The top-level fields are:

| Field | Meaning |
| --- | --- |
| `withdraw` | IDs of individual editions to withdraw. List each locale or format edition explicitly when it has its own ID. |
| `editions` | All known editions relevant to those properties, including retained editions. Each has an `id`, an `aliases` array and an `assets` array of derivative identifiers. |
| `required_surfaces` | Named surfaces you expect the snapshot collector to examine. |
| `coverage` | One record per scanned surface: `surface` and `status` of `complete`, `partial`, or `failed`. Missing surface records are flagged. |
| `references` | Snapshot observations: `surface`, unique location `ref` within that surface, `kind` of `edition`, `alias`, or `asset`, exact `value`, and `state` of `live` or `inactive`. |

Use the publisher's stable IDs. Matching is exact and case-sensitive, so normalize page aliases consistently when exporting. Do not mark a surface complete solely because it returned no rows. Inactive references, such as an internal archive record, are ignored; model still-downloadable copies as live. Represent alias observations as edition references instead when the observed destination edition is known and matters independently; both observations can be provided using distinct location IDs.

## Results and exit codes

* **0**: no findings in a snapshot that marks all required surfaces complete.
* **1**: live withdrawn reference, unknown live identifier, shared asset, reused alias, or missing/incomplete coverage. Shared asset and alias findings name both withdrawn and retained editions; they mean review the mapping, not delete in bulk.
* **2**: unreadable or malformed input.

A clear result is not proof of deletion from the internet. The check trusts the completeness/status of supplied exports and cannot see unlisted locations, stale browser caches, or downloaded copies. Limit the input to relevant surfaces and related editions so downstream readers can act on unknown references. The report contains identifiers from the input, so keep private snapshots and reports out of public CI logs.

MIT license.
