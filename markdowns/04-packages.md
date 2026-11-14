# Packages: datasets and releases

`registry--packages.csv` is the central dataset-level inventory.

## Row meaning

One row represents **one acquired release or snapshot of one dataset concept**.

This means that repeated releases of the same dataset produce repeated rows with the same:

- `dataset_id`;
- `ds_iid`;

but different:

- `release_id`;
- `release_slug`;
- release-specific dates, source details, processing notes, and integrity fields.

## Field reference

The table below is generated from `registry--dictionary.csv`. **Required from** names the
`release_status` at which a conditional column must be filled (see *Release status*).

{{< include _fields-packages.md >}}

## Dataset-level vs. release-level metadata

Some package fields describe the stable conceptual dataset; others may vary by release.

In practice, the packages table intentionally stores both in one release-grained table because a self-contained release row is easier to archive, export, validate, and interpret than a heavily normalized metadata database.

When a value is stable across releases, copy it consistently. When a later release changes scope, rights, source system, processing, or coverage, record the release-specific truth rather than forcing consistency.

## Creating a new dataset concept

Create a new `dataset_id` and `ds_iid` when the source represents a genuinely distinct conceptual dataset.

Do **not** create a new dataset merely because:

- you downloaded it again;
- a new annual release appeared;
- the file format changed;
- the source repository issued a new revision;
- additional files were added to a later snapshot.

Those situations generally indicate a new release of the existing dataset.

## Creating a new release

A new release is appropriate when the actual acquired content has changed or a new source snapshot must be distinguished from the prior one.

Examples:

- annual or periodic source updates;
- a collaborator sends a corrected delivery;
- the source repository republishes a new version;
- you intentionally preserve a later database export;
- the same named resource is acquired at a different time and differs in content.

## Provenance fields

`source_org`, `source_citation`, repository fields, URLs, and identifiers should reflect the source evidence.

Prefer:

1. a source-provided citation;
2. repository metadata;
3. accompanying documentation;
4. a curator-written provenance statement when no formal citation exists.

Do not make a citation look more formal than the evidence supports.

## Temporal coverage vs. acquisition time

Do not confuse:

- `coverage_start` / `coverage_end` — when the observations or represented phenomena occurred;
- `published_date` — when the source release was published;
- `ingest_date` — when this release entered the local workflow.

These dates can be very different.

## Geographic coverage

Use `geo_description` for a human-readable description.

The bounding fields are optional. They are most useful when a simple rectangular extent is meaningful and the coordinates can be supported by the source or a reproducible calculation.

Do not invent a bounding box from a vague place name merely to fill four fields.

## Rights

`license` records a formal license when one exists, as an SPDX identifier where one applies
(`CC-BY-4.0`, `OGL-Canada-2.0`).

`intellectual_rights` captures broader restrictions or conditions such as:

- redistribution limitations;
- attribution requirements;
- agreements with collaborators;
- source-agency conditions;
- uncertainty about rights.

The null states carry real meaning here: **blank** = rights not yet requested; **`unk`** = requested,
but the source cannot say. Both become errors once a release reaches `published`.

## Methods and processing

`methods_summary` describes how the source data were produced.

`processing_summary` describes what happened to the data before or during acquisition/ingest.

This distinction is useful because a dataset may have been collected with one method, exported through another system, cleaned by a source collaborator, and then locally extracted without altering the original release.

## Lineage

Use `upstream_release_ids` only for actual lineage relationships.

A prior release is not automatically an upstream ancestor. For example, two independent exports from the same external database may overlap without one being derived from the other.

Document ambiguous lineage in `notes`.

## Integrity fields

The four integrity fields are normally script-generated:

- `file_manifest_path`;
- `manifest_sha256`;
- `file_count`;
- `total_bytes`.

Do not hand-calculate them when the manifest script is available.

## Release status

`release_status` is controlled by `vocab/vocab--release-status.csv`. The stages run in order:

```text
registered → acquired → extracted → inventoried → triaged → annotated → mapped → harmonized → published
```

plus two states outside the sequence: `superseded` (kept for reproducibility, not re-curated) and
`on-hold` (paused; record the stage reached and the reason in `notes`).

**Stage gating.** Each conditional column may name, in the dictionary's `required_from_status`, the
stage from which a blank becomes an error. For example, the integrity fields are required from
`acquired`, `methods_summary` from `extracted`, coverage from `inventoried`, `content_domains` from
`triaged`, and `license` from `published`. A newly registered release is therefore not reported as
broken for lacking what it cannot have yet.

## Content domains

`content_domains` tags the **subject** of the data a release contains, including content the project
does not use yet, so deferred material can be found again. Rules:

- tag the subject, never the method or the file format (`soil-carbon`, not `laboratory`);
- tag the most specific terms that apply; tag a parent alone only when no child fits;
- overlapping tags are expected: the vocabulary exists for searching, not as a strict partition.

```text
soil-morphology|soil-measuredproperties|soil-carbon|soil-radiocarbon|permafrost-activelayer|vegetation
```

Searching for a parent term (`soil`) also finds releases tagged with its children.

## Notes are important

The `notes` field is not a dumping ground, but it is intentionally flexible.

Use it for information that would otherwise be lost, such as:

- partial supersession;
- scope caveats;
- promises of follow-on deliveries that never arrived;
- conflicting dates;
- naming mismatches between source systems;
- unresolved rights questions;
- known limitations that should be revisited during harmonization.
