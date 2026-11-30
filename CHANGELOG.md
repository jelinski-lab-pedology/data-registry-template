# Changelog

Versions of the Jelinski Lab data registry standard. Projects declare the version they implement in
`data-registry.toml` (`[registry] standard_version`).

## 0.3.0 (2026-11-29)

Partial dates are written in full with yyy-mm-dd required and if unknown then X. **Breaking:** a truncated date that 0.2.x accepted (`2012`, `1995-01`)
no longer validates.
- `coverage_start`, `coverage_end`, `published_date`: pattern
  `^\d{4}-(?:(?:0[1-9]|1[0-2])-(?:0[1-9]|[12]\d|3[01]|XX)|XX-XX)$`. An unknown month or day is `XX`
  (ISO 8601-2 / EDTF), never truncated and never `00`, so a date cut short by a faulty parse is detectable.
  Handbook ch. 9 *Partial dates*; README.
- Booleans are `0|1` (handbook ch. 7). Codes that read as nulls get another code (`NTR`, not `NA`).
- Edit registry CSVs with a CSV library, never with text substitution (handbook ch. 7, README).
- Handbook ch. 13 example names the current `standard_version`.

**Migrating from 0.2.x:** rewrite `YYYY` as `YYYY-XX-XX` and `YYYY-MM` as `YYYY-MM-XX` in the three columns,
then run `validate_registry.py`.

## 0.2.1 (2026-11-14)

Vocabularies can adopt UCUM units. Not breaking: every 0.2.0 vocabulary stays valid.
- `term_code` pattern also allows `%`, `[ ]`, `{ }` and `/` (UCUM `%`, `[degF]`, `cmol{c}.kg-1`).
- `concept_iid` code = `concept_code(term_code)`: lowercased, `%` → `pct`, brackets and braces
  removed, `_` and `/` → `-`. Identical to 0.2.0 for every code 0.2.0 allowed.
- `validate_registry.py` exports `concept_code()`. Handbook ch. 8 updated.

## 0.2.0 (2026-11-14)

Reconciled with the AKSDB working registry (14 registered releases), the first real use of the template.
**Breaking** for registries on 0.1.0: see `markdowns/MIGRATION-FROM-JLDR-AKSDB.md`.

### Registry and dictionary
- Dictionary: new column `required_from_status` (13 columns); `null_tokens` gets a pattern; the
  vocab-schema rows are merged in under `table_iid = vocab-schema`; descriptions extended with the
  rules learned in AKSDB (license blank vs `unk`, citations never constructed, manifest scope).
- Packages: stage gating on the conditional columns (integrity fields from `acquired`, methods from
  `extracted`, coverage from `inventoried`, content domains from `triaged`, rights from `published`);
  real regexes for UUIDv4/v7 and partial ISO dates.
- Parties: `role_default` removed.
- Party-roles redesigned: `role_assignment_id, ds_iid, release_slug, party_iid, role_schema,
  role_code, contribution_degree, role_order, role_basis, role_source, notes`; readable references
  kept by design (handbook ch. 6).

### Vocabularies
- File name prefix kept as an owner marker: `vocab--*` lab-standard, `<prefix>--vocab--*` project.
- `concept_iid` = `{vocab_iid}--{code}` with `vocab_iid` = file stem without prefix (fixes 0.1.0's
  `content-domain--`, `table-iid--`, `credit-role--` prefixes).
- `term_code`: kebab-case for lab and local vocabularies; canonical codes for adopted external standards.
- `release-status`: ordered sequence `registered, acquired, extracted, inventoried, triaged,
  annotated, mapped, harmonized, published` plus `superseded`, `on-hold` (0.1.0 had `inventoried`
  before `extracted` and lacked `annotated`, `mapped`, `on-hold`).
- `content-domains`: subject-based and two-level (`soil`, `permafrost`, `water`, `vegetation` and
  children); 0.1.0's `laboratory`, `geospatial`, `metadata`, `hydrology` removed.
- `registry-table-iid`: `vocab` → `vocab-schema`. `role-schema`: `credit` only.

### Scripts
- New `registry_paths.py`: root discovery via `data-registry.toml`, configurable `[layout]`, and a
  TOML fallback parser for Python < 3.11.
- `manifest.py`: project-relative `file_manifest_path`, `--check`, `--json`, conventional paths.
- `mint_ids.py`: duplicate checks against the registry, revision in UUIDv7 `rand_a`, `party` and
  `uuid4` commands (`dataset` kept as an alias of `concept`).
- `validate_registry.py`: full rewrite (dialect, row width, stage gating, null tokens, pandas NA,
  enums, patterns, ranges, vocabularies, references, manifests, project dictionaries); importable.
- New `build_field_tables.py`: handbook field tables generated from the dictionary.

### Configuration and docs
- `data-registry.toml`: `[project] curator`, `[registry] standard/standard_version` and optional
  project dictionary keys, `[layout]` replaces `[paths]`.
- Handbook updated throughout; chapter 16 is now release notes; README shortened to an entry point.

## 0.1.0 (2026-09-14)

First template: five registry artifacts, common vocabulary schema, CRediT vocabularies, handbook.
