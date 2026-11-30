# Release notes and remaining work

This chapter records where the template stands. The machine-readable history is `CHANGELOG.md` at
the repository root; version tags mark each released state (`v0.1.0`, `v0.2.0`).

## v0.3.0 (2026-11-29)

Partial dates in full with `XX` (`2009-XX-XX`), from AKSDB decision D86; booleans `0|1`; codes that read as
nulls; edit CSVs with a CSV library. Breaking for registries holding truncated dates: see `CHANGELOG.md`.

## v0.2.1 (2026-11-14)

UCUM units can be a vocabulary: the `term_code` pattern allows `%`, brackets, braces and `/`, and
`concept_iid` codes are derived by `concept_code()` (`%` → `pct`, `[degF]` → `degf`). See ch. 8.

## v0.2.0 (2026-11-14)

v0.2.0 reconciles the September 2026 template with the working registry of the Alaska Soil Data Bank
(AKSDB), the first project to register real datasets with it (14 releases, one carried through annotation), and adopts AKSDB's tested scripts as
the template's core tools. The v0.1.0 readiness checklist is resolved as follows.

| v0.1.0 open item | Resolution in v0.2.0 |
|---|---|
| Merge the vocab-schema rows into the dictionary; `table_iid` `vocab` → `vocab-schema` | Done; `vocab--registry-table-iid` lists `vocab-schema` |
| Normalize `null_values` → `null_tokens` | Done; `null_tokens` now has a pattern (`none` or pipe-delimited `blank`/`nap`/`unk`) |
| Rename `ds_id_uuidv4`, `release_id_uuidv7`, `party_uuidv4`, `party_slug`, `eml_packageId` | Done: `dataset_id`, `release_id`, `party_id`, `party_iid`, `eml_package_id` |
| Remove `role_default` from parties | Done |
| Party-role redesign | Done, with readable references (`ds_iid`, `release_slug`, `party_iid`) rather than opaque IDs; rationale in ch. 6 |
| Decide on `role-basis` | Inline enum `documented\|inferred\|confirmed`; `role_source` required when documented |
| CRediT vocabularies and conditional validation | Done; CRediT is the only role schema in v0.2.0 |
| Remove `vocab--` filename prefixes? | **Kept, as an owner prefix**: `vocab--*` lab-standard, `<prefix>--vocab--*` project-owned |
| Remove numbered-directory assumptions from scripts | Done differently: the layout is configuration (`data-registry.toml [layout]`), so any tree works |
| Manifest paths project-relative; manifest verification | Done (`manifest.py --check`) |
| Validate all vocab files against the vocab schema | Done |
| Compare documentation field tables against the dictionary | Done permanently: the tables are generated (`build_field_tables.py`) |

New in v0.2.0 beyond the checklist:

- `required_from_status`, a 13th dictionary column, makes stage-gated requirements machine-readable;
- an ordered release-status sequence: `registered → acquired → extracted → inventoried → triaged →
  annotated → mapped → harmonized → published`, plus `superseded` and `on-hold`;
- subject-based, two-level content domains (`soil`, `permafrost`, `water`, `vegetation` and their
  children), replacing the v0.1.0 mix of subject, method and format terms;
- the `term_code` rule: kebab-case for lab and local vocabularies, canonical codes for adopted
  external standards; `concept_iid` is always `{vocab_iid}--{code}`;
- optional project dictionaries, configured in `data-registry.toml`;
- `mint_ids.py` refuses duplicates and orders same-day releases by revision;
- `validate_registry.py` adds stage gating, row-width, pandas-NA, release-ID timestamp, manifest
  hash/count and vocabulary-schema checks, and can be imported by project validators.

## Remaining before v1.0

- [ ] Register at least one dataset end to end **from this template** by someone other than its author,
      using only the handbook (the "ready for lab use" test below).
- [ ] Decide whether DataCite and EML role schemas are needed; if so, add their vocabularies.
- [ ] Decide the policy for how null, censored and below-detection values appear in harmonized
      *product* data (a project concern, but one every soil project meets).
- [ ] Re-render the PDF edition of the handbook (the HTML edition is current).
- [ ] Link the glossary repository from the handbook once it is published.

## Definition of "ready for lab use"

The template is ready for broader lab adoption when:

1. the five registry artifacts exist with final headers; ✅
2. the dictionary defines every one of those headers; ✅
3. all core vocabularies conform to `registry--vocab-schema.csv`; ✅
4. CRediT roles are wired into party-role validation; ✅
5. the generic validator passes on a clean template; ✅
6. at least one real dataset has been registered end to end; ✅ (AKSDB: 14 releases registered, mtj-permafrost-database r002 carried through annotation)
7. another lab member can complete a registration using the documentation without relying on
   undocumented oral instructions. ☐
