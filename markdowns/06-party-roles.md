# Party roles and contributor attribution

`registry--party-roles.csv` records the relationship between a party and a dataset or release.

## Fundamental row rule

> **One row = one party × one dataset/release scope × one role assertion.**

Do not store several roles in a pipe-delimited `role_code` cell.

If one contributor performed three CRediT roles, create three rows.

This makes role assertions independently searchable, attributable, reviewable, and citable.

## Field reference

{{< include _fields-party-roles.md >}}

## Dataset-level and release-level contributions

`ds_iid` is always required.

`release_slug` is optional:

- blank `release_slug` means the role applies to the dataset as a whole, across its releases;
- a populated `release_slug` means the role applies to that release only, and it must be a release of `ds_iid`.

This avoids a separate `role_scope` field while preserving an important distinction.

## Why readable identifiers rather than opaque IDs?

Party roles reference `ds_iid`, `release_slug` and `party_iid`, not `dataset_id`, `release_id` and
`party_id`. This was weighed deliberately:

- **For opaque IDs:** a readable identifier could change (a misspelt `ds_iid` corrected before
  publication), silently breaking references.
- **For readable identifiers (chosen):** registry CSVs are edited and reviewed by people, and a row
  reading `njelinski, credit, data-curation` can be checked at a glance; a row of three UUIDs cannot.
  Readable identifiers are immutable once published, renames before publication are rare and
  logged, and `validate_registry.py` reports every reference that does not resolve.

The opaque IDs remain the stable identities: they live in their own tables and never change.

## Role schemas

`role_schema` identifies the controlled role system being used.

Examples may include:

- `credit` (the only schema in v0.2.0);
- `datacite` and `eml` (possible later additions);
- a deliberately defined local role schema.

The legal `role_schema` values live in `vocab/vocab--role-schema.csv`.

`role_code` must then be validated against the vocabulary associated with that schema.

This is a **conditional vocabulary relationship**.

For example:

```text
role_schema = credit
role_code   = data-curation
```

means that `data-curation` must exist in `vocab/vocab--credit-roles.csv`.

## CRediT integration

CRediT is the Contributor Role Taxonomy standardized as ANSI/NISO Z39.104-2022. It defines 14 contributor roles and allows a contributor to hold multiple roles. When multiple contributors share a role, an optional degree of contribution may be specified as `lead`, `equal`, or `supporting`.

The registry should include:

```text
vocab/vocab--credit-roles.csv
vocab/vocab--credit-contribution-degree.csv
```

The canonical CRediT role vocabulary contains:

- Conceptualization
- Data curation
- Formal analysis
- Funding acquisition
- Investigation
- Methodology
- Project administration
- Resources
- Software
- Supervision
- Validation
- Visualization
- Writing – original draft
- Writing – review & editing

For external standards, preserve canonical preferred labels and definitions in the vocabulary while using a local machine-readable `term_code`.

Canonical references:

- <https://credit.niso.org/>
- <https://credit.niso.org/contributor-roles-defined/>
- <https://credit.niso.org/contributor-roles/>

## Contribution degree

For CRediT, `contribution_degree` may be:

```text
lead
equal
supporting
```

The field is optional. It should not be populated for a role schema that does not support the concept unless the local standard explicitly defines how to interpret it.

## Role evidence

A structured contributor system is much stronger if the evidence for each assertion is visible:

- `role_basis` — how the role is known: `documented` (stated in a source document), `inferred`
  (curator judgment from indirect evidence), or `confirmed` (confirmed by the party);
- `role_source` — the evidence itself: a citation, document title or project-relative path.
  Required when `role_basis = documented`.

## Example

A contributor who led field collection and equally contributed to methodology receives two rows:

```text
role_assignment_id,ds_iid,release_slug,party_iid,role_schema,role_code,contribution_degree,role_order,role_basis,role_source,notes
<uuid-1>,kenai-peat-depths,,jsmith,credit,investigation,lead,,documented,"Smith et al. 2024, Methods",
<uuid-2>,kenai-peat-depths,,jsmith,credit,methodology,equal,,documented,"Smith et al. 2024, Author contributions",
```

## Validation

`validate_registry.py` checks that:

- `ds_iid`, `release_slug` and `party_iid` resolve, and a `release_slug` belongs to its `ds_iid`;
- `role_code` exists in the vocabulary for its `role_schema` (`credit` → `vocab--credit-roles`);
- `contribution_degree` is used only with `role_schema = credit`;
- `role_source` is present when `role_basis = documented`;
- `role_assignment_id` is unique.

CRediT is the only role schema in v0.2.0. DataCite and EML may be added in a later version; each new
schema needs its own vocabulary and an entry in the validator's schema-to-vocabulary map.
