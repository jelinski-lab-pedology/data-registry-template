# Identifiers, releases, paths, and manifests

This chapter describes the identity and integrity conventions that make the registry reproducible.

## Two kinds of identifiers

### Opaque IDs

Opaque `*_id` fields are primarily for machine relationships.

The target conventions are:

```text
dataset_id        UUIDv4
party_id          UUIDv4
role_assignment_id UUIDv4
release_id        UUIDv7
```

UUID versions are implementation choices documented by the standard; the UUID type does not belong in the column name.

### Human-readable IIDs

Human-readable immutable identifiers use the `_iid` suffix.

Examples:

```text
ds_iid     = blm-aim
party_iid  = njelinski
```

IIDs use lowercase kebab-case and are immutable once published. Before publication a rename is possible if it is recorded and every reference updated; after publication, deprecate and mint a new identifier.

## Why both?

Opaque IDs are robust relationship keys.

Readable IIDs are easier for humans to navigate, type, search, and recognize.

The registry intentionally uses both rather than forcing one identifier to do both jobs.

## Release slugs

A release slug combines:

- dataset IID;
- ingest date;
- release sequence.

Pattern:

```text
{ds_iid}--ing{YYYYMMDD}--r{NNN}
```

Example:

```text
blm-aim--ing20260914--r003
```

The double dash separates semantic components. Internal word separators use a single hyphen.

## Release sequence

`r001`, `r002`, etc. are local release counters.

They are not intended to reproduce a source repository's version numbering. Source versions belong in the relevant repository/version fields.

## UUIDv7 release IDs

UUIDv7 provides a time-sortable identifier. `mint_ids.py` embeds the **ingest date** at 00:00 UTC in
the 48-bit timestamp, and puts the release revision in the 12-bit `rand_a` field (RFC 9562 §6.2
permits a counter there). Release IDs therefore sort by ingest date and, within one day, by revision.

`validate_registry.py` warns when a `release_id`'s embedded date differs from `ingest_date`.

## Dates in file and directory names

Dates in names use the compact form `YYYYMMDD`, as release slugs already do (`--ing20260914--`), so
names sort chronologically. Never `14SEP2026` or `2026-09-14` in a name. Dates **inside** files use
ISO 8601 `YYYY-MM-DD`.

## Partial dates

A date is always written in full. A month or day that is not known is `XX`, the ISO 8601-2 (EDTF) mark
for an unspecified digit: `2009-07-XX` (day unknown), `2009-XX-XX` (only the year is known). A known day
under an unknown month (`2009-XX-15`) is not allowed.

- **Never truncate** (`2009`, `2009-07`). A truncated date cannot be told apart from one cut short by a
  faulty parse; with the full form, any date that is not 10 characters long is an error.
- **Never `00`** (`2009-00-00`). It is not a date, and some software silently rolls it back
  (spreadsheets and JavaScript read it as 2008-11-30). `XX` fails loudly instead.
- The dictionary pattern is `^\d{4}-(?:(?:0[1-9]|1[0-2])-(?:0[1-9]|[12]\d|3[01]|XX)|XX-XX)$`.
  Coverage years are dates like any other: a dataset covering 1951 to 2025 is `1951-XX-XX` to `2025-XX-XX`.

## Project-relative paths

Paths recorded in registry metadata should be:

- relative to the project root;
- POSIX-style with `/`;
- independent of a particular user's workstation.

Good:

```text
data/blm-aim/blm-aim--ing20260914--r003/blm-aim--ing20260914--r003.sha256
```

Bad:

```text
/Users/nic/Desktop/project/data/...
C:\Users\someone\project\data\...
```

Absolute local paths make a registry non-portable.

## Raw release layout

Recommended layout:

```text
data/
└── blm-aim/
    └── blm-aim--ing20260914--r003/
        ├── raw/
        ├── extracted/
        ├── reference/
        └── blm-aim--ing20260914--r003.sha256
```

## SHA-256 manifest

The manifest contains one deterministic line per included file:

```text
<sha256>  <relative/path/inside/raw>
```

The entries are sorted by path.

A cryptographic hash changes when file content changes, making the manifest a strong way to detect whether a supposedly identical release has been altered.

## What the integrity fields mean

### `file_manifest_path`

Where the manifest is located, relative to the project root.

### `manifest_sha256`

SHA-256 digest of the manifest itself.

If two parties have the same manifest digest, the manifest contents are byte-for-byte identical.

### `file_count`

Number of files represented.

### `total_bytes`

Combined byte size of the represented files.

## What a manifest does not prove

A manifest proves byte identity, not scientific correctness.

It does not establish that:

- the source was authoritative;
- the files are complete;
- the observations are accurate;
- the license is correct;
- the extraction was scientifically appropriate.

Those questions require provenance and review.

## Verify before transforming

When possible:

1. acquire the release;
2. freeze it under `raw/`;
3. create the manifest;
4. register integrity metadata;
5. only then begin extraction or transformation.

This sequence preserves a defensible baseline.
