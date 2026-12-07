# Capture Evidence Check

An independent, offline portfolio prototype inspired by [Context.dev's web-data tools](https://www.context.dev/data). Context.dev offers tools for collecting structured information from pages; this prototype covers a separate question after collection: **does a downstream packet's citation point to an exact quote in the local capture it claims to use?** It does not integrate with Context.dev or make claims about what the product lacks.

## Run

Python 3.9+, standard library only. No credentials, services, or real data.

```sh
python3 check.py demo.json
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v test_check
```

The fictional museum fixture reports **2 matched, 1 stale, 1 missing, 1 mismatch** and exits **1** (`REVIEW`). The same quote found in a different section does not count. An intentionally unsupported claim that the workshop is free still has a `matched` quote about its time and location: **quotation integrity is not evidence that the claim is true or supported.** An all-matched report exits 0, and invalid input exits 2 without a partial report.

## Input and categories

- `captures` maps a synthetic source ID to a `snapshot_id` and a section-ID-to-exact-text map. Snapshot IDs hash the section map as compact, key-sorted UTF‑8 JSON prefixed with `sha256:`. The CLI recomputes this digest; a capture with text altered under the same ID is rejected.
- `packets` is a list with unique `id`, nonblank `claim`, and nullable `citation`. A citation contains `source`, `snapshot_id`, `section`, and `quote`. IDs use lowercase ASCII letters, digits and hyphens, starting with a letter.
- `stale`: a supplied source has a different current snapshot ID. `missing`: no citation, unknown source, or absent section. `mismatch`: the snapshot and section exist but the exact quote does not appear there. `matched`: exact case-sensitive substring found in that section. No normalization, provenance authentication, entailment, or truth checking.
