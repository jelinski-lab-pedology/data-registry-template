# Vocabularies

Every vocabulary CSV follows the 16-column schema in `registry/registry--vocab-schema.csv`, defined in
`registry/registry--dictionary.csv` under `table_iid = vocab-schema`:

concept_iid, term_code, pref_label, alt_labels, definition, broader_id, status, created, modified,
scope_note, related_ids, exact_match_ids, close_match_ids, replaced_by, source, note

## Rules

- **Filename = owner.** `vocab--{name}.csv` is lab-standard and identical in every project.
  `{prefix}--vocab--{name}.csv` is owned by one project (`prefix` from `data-registry.toml`).
- **`concept_iid` = `{vocab_iid}--{code}`**, all lowercase, where `vocab_iid` is the filename stem
  without its owner prefix and `code` is the `term_code` lowercased
  (`vocab--credit-roles.csv`, `data-curation` → `credit-roles--data-curation`).
- **`term_code`** is unique within the file: lowercase kebab-case for lab and local vocabularies;
  vocabularies adopting an external standard keep its canonical codes (NRCS `COS`, von Post `H1`).
- `definition`, `source`, `created` and `modified` are always filled. External standards keep their
  canonical labels and definitions and cite their canonical source.
- Never delete a used term: set `status = deprecated` and name `replaced_by`.
- Multi-valued metadata fields use an unpadded pipe (`a|b|c`).

`python scripts/validate_registry.py` checks all of these.

## Lab-standard vocabularies (v0.2.0)

| File | Governs |
|---|---|
| `vocab--registry-table-iid.csv` | `dictionary.table_iid` |
| `vocab--release-status.csv` | `packages.release_status`, `dictionary.required_from_status` (row order = stage order) |
| `vocab--content-domains.csv` | `packages.content_domains` (two-level, subject-based) |
| `vocab--role-schema.csv` | `party-roles.role_schema` |
| `vocab--credit-roles.csv` | `party-roles.role_code` |
| `vocab--credit-contribution-degree.csv` | `party-roles.contribution_degree` |
