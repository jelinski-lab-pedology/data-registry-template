# Controlled vocabularies

Controlled vocabularies make legal values explicit and reusable.

## Vocabulary architecture

Every vocabulary CSV in `vocab/` — lab-standard `vocab--*.csv` and project-owned `<prefix>--vocab--*.csv` alike — conforms to:

```text
registry/registry--vocab-schema.csv
```

That file contains a header only and no term rows.

Its fields are defined in:

```text
registry/registry--dictionary.csv
```

under:

```text
table_iid = vocab-schema
```

This creates one standardized vocabulary structure for the entire registry.

## Vocabulary field reference

{{< include _fields-vocab-schema.md >}}

## Why a common schema?

A vocabulary is more than a list of strings.

The common structure allows the registry to represent:

- stable concept identity;
- machine codes;
- human labels;
- synonyms;
- definitions;
- hierarchy;
- lifecycle state;
- external mappings;
- provenance.

That becomes especially valuable for large scientific classifications and externally maintained standards.

## `concept_iid` vs. `term_code`

These two fields serve different purposes.

### `term_code`

The machine-readable value stored in a governed field, e.g. `data-curation`. Codes are unique within
a vocabulary file.

- **Lab-standard and locally defined vocabularies** use lowercase kebab-case (`soil-carbon`,
  `on-hold`). The validator enforces this for every `vocab--*.csv` file.
- **A vocabulary that adopts an external standard keeps that standard's canonical codes**, case and
  all, because source data store exactly those codes: NRCS texture `S`, `COS`, `LVFS`; von Post `H1`.
  Re-coding them would make every source value need a translation. The same holds for UCUM units
  (`%`, `uS.cm-1`, `[degF]`, `cmol{c}.kg-1`), which are case-sensitive: `uS` is microsiemens, `us`
  microseconds. The dictionary's `term_code` pattern, `^[A-Za-z0-9%\[\]{}]+([._/-][A-Za-z0-9%\[\]{}]+)*$`,
  allows both.

### `concept_iid`

A stable identifier for the concept itself, always lowercase:

```text
{vocab_iid}--{code}
```

where `vocab_iid` is the filename stem without its owner prefix, and `code` is the `term_code`
lowercased, with `%` written `pct`, brackets and braces removed, and `_` or `/` written `-`:

```text
vocab--credit-roles.csv           data-curation  →  credit-roles--data-curation
aksdb--vocab--texture.csv         COS            →  texture--cos
aksdb--vocab--units.csv           [degF]         →  units--degf
aksdb--vocab--units.csv           %              →  units--pct
```

Because the code is lowercased, two term codes that differ only in case (UCUM `uS` and `us`) cannot
share a vocabulary file; the validator reports the duplicate `concept_iid`.

The validator checks that every `concept_iid` follows this rule, so it can be derived rather than
invented. `broader_id`, `related_ids` and `replaced_by` hold `concept_iid` values.

## Preferred and alternate labels

`pref_label` is the canonical display label.

`alt_labels` can contain synonyms, abbreviations, older labels, or source-specific variants.

Multiple alternative labels use an unpadded pipe:

```text
data management|research data curation
```

Alternative labels do not become additional legal term codes unless the vocabulary explicitly creates them as distinct concepts.

## Definitions and sources

For an externally maintained standard such as CRediT:

- preserve the canonical preferred label;
- preserve or accurately reproduce the canonical definition;
- cite the canonical source in `source`;
- keep local implementation details in `scope_note` or `note`.

Do not silently rewrite an external standard merely to fit local terminology.

## Hierarchy

`broader_id` allows a vocabulary to represent parent-child relationships.

This is useful for hierarchical concepts such as:

- soil taxonomy;
- geomorphic classifications;
- organizational hierarchies;
- method families.

A flat vocabulary simply leaves `broader_id` empty/not applicable.

## Lifecycle

Terms can evolve.

Use `status` to distinguish:

```text
proposed
active
deprecated
```

When a deprecated term has a direct successor, populate `replaced_by`.

Do not delete a published vocabulary term merely because it is no longer preferred; historical data may still contain its code.

## Mapping to external vocabularies

`exact_match_ids` and `close_match_ids` allow local concepts to be linked to external identifiers.

Use exact matches conservatively. "Looks similar" is not the same as semantic equivalence.

## Current core vocabularies

The lab-standard vocabularies in v0.2.0:

| File | Governs |
|---|---|
| `vocab--registry-table-iid.csv` | `dictionary.table_iid` |
| `vocab--release-status.csv` | `packages.release_status`, `dictionary.required_from_status` |
| `vocab--content-domains.csv` | `packages.content_domains` |
| `vocab--role-schema.csv` | `party-roles.role_schema` |
| `vocab--credit-roles.csv` | `party-roles.role_code` |
| `vocab--credit-contribution-degree.csv` | `party-roles.contribution_degree` |

**Release status** is an ordered stage sequence (see *Packages*); its row order in the file is the
order the validator uses.

**Content domains** are two-level and describe the *subject* of the data, never how it was produced:

```text
soil        → soil-morphology, soil-measuredproperties, soil-carbon, soil-radiocarbon
permafrost  → permafrost-icecontent, permafrost-iceisotopes, permafrost-temperature, permafrost-activelayer
water       → water-measuredproperties, water-isotopes
vegetation
```

The purpose is searchability, so overlapping tags are expected. New child terms are added when a
search would benefit from them.

Additional vocabularies should be created only when a controlled field actually requires them.

## `vocab--registry-table-iid.csv`

This vocabulary defines the standardized registry table identifiers:

```text
packages
parties
party-roles
dictionary
vocab-schema
```

These correspond to the five canonical CSV artifacts in `registry/`, and the validator checks the
correspondence in both directions.

## Creating a new vocabulary

1. Copy the header from `registry--vocab-schema.csv`.
2. Name it `vocab--{name}.csv` (lab-standard) or `{prefix}--vocab--{name}.csv` (project-owned), `{name}` in kebab-case.
3. Define the legal `term_code` values.
4. Derive each `concept_iid` as `{vocab_iid}--{code}`.
5. Add preferred labels and definitions.
6. Record the source.
7. Add hierarchy/mappings only when supported.
8. Reference the vocabulary from the relevant dictionary row using `vocab_ref`.
9. Update validation if special conditional rules are required.
10. Review the vocabulary before it becomes authoritative.
