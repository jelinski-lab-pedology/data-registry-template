# The registry dictionary

`registry--dictionary.csv` is the normative field-level specification for the standardized registry.

It answers:

- What columns exist?
- In what order?
- Are they required?
- What physical type is expected?
- How are values constrained?
- Which vocabulary governs a controlled field?
- What does the field mean?

## The dictionary should define everything in `registry/`

The intended standard has dictionary sections for:

```text
packages
parties
party-roles
dictionary
vocab-schema
```

The value of `table_iid` is governed by:

```text
vocab/vocab--registry-table-iid.csv
```

This creates a direct one-to-one mapping between standardized registry artifacts and dictionary table identifiers.

## Dictionary field reference

{{< include _fields-dictionary.md >}}

## Self-description

The dictionary is self-describing.

Rows where:

```text
table_iid = dictionary
```

define the columns of `registry--dictionary.csv` itself.

This is intentionally recursive: the same mechanism used to define `packages` also defines the dictionary.

## `value_domain_type`

The value-domain type tells validators and curators how to interpret constraints.

### `free_text`

Human-readable prose is permitted.

Use this only when a field genuinely needs unconstrained text.

### `enum`

A small finite list is stored directly in `allowed_values`.

Example:

```text
person|organization
```

### `vocab`

The legal values come from a maintained vocabulary file referenced in `vocab_ref`.

Example:

```text
vocab_ref = vocab--release-status
```

`vocab_ref` is the vocabulary's filename **stem**, or `registry--packages` / `registry--parties`
for a reference to a registry record (a `ds_iid`, `release_slug` or `party_iid`).

### `pattern`

The value must match a defined syntax, usually represented as a regular expression or documented pattern.

Useful for:

- UUID formatting;
- dates;
- IIDs;
- SHA-256 strings;
- release slugs.

### `range`

The value must fall within a numeric range, written `lo..hi`; either bound may be omitted (`0..`).

## Stage gating: `required_from_status`

A `conditional` column may name a `release_status` in `required_from_status`. From that stage on, a
blank value is an error; before it, blank is a legitimate work-in-progress state. Conditions that are
not about stage ("required when `type = person`") are described in `notes` and checked by the
validator's table-specific rules.

## Inline lists

When multiple allowed values are encoded in one dictionary cell, use an **unpadded pipe**:

```text
yes|no|conditional
```

not:

```text
yes | no | conditional
```

This convention is also used for intentionally multivalued registry cells where the schema allows them.

## Null semantics

The registry distinguishes several states.

### blank

Not yet assessed, not yet entered, or temporarily unresolved during drafting.

Blank should generally disappear from fields that are required before registration is complete.

### `nap`

Not applicable.

Example: a DOI field for a locally created dataset that has never had a DOI.

### `unk`

Applicable, but unknown after review.

Example: publication date known to exist but not recoverable from available documentation.

### `none`

Used in the dictionary's `null_tokens` column to mean that a field is not permitted to be null.
Otherwise `null_tokens` lists the legal states, pipe-delimited: `blank`, `nap`, `unk`.

Do not use ad hoc null strings such as:

```text
NA
N/A
NULL
None
-9999
```

A **code** that a reader would take for a null gets another code: natron is `NTR`, not `NA`, because
pandas and R read `NA` as missing.

## Booleans

A `boolean` column holds `1` (yes) or `0` (no); blank means not recorded. Never `true|false`, `Y|N` or `T|F`.

## Changing the dictionary

Changing the dictionary changes the registry standard. Edit its CSV, and every registry CSV, with a CSV
library (Python `csv`, R `readr`), never with text substitution: a comma in an unquoted field silently
splits it.

Therefore:

1. propose the change;
2. explain why it is needed;
3. update the dictionary;
4. update the physical CSV header/template;
5. update relevant vocabularies;
6. update validation;
7. migrate existing rows if necessary;
8. document the schema change;
9. review before merge.

A dictionary change should never be treated as a casual spreadsheet edit.

## `registry--vocab-schema.csv`

The vocabulary schema is a standardized registry artifact, so its 16 column definitions are rows of
the main dictionary under `table_iid = vocab-schema`.

## Project dictionaries

A project may add a second dictionary for its own artifacts, with exactly the same columns. Its
`table_iid` values come from the project's table vocabulary, not `vocab--registry-table-iid`, and it
may not redefine the registry tables. See *Repository architecture* for the configuration.
