# Migrating a registry to v0.2.0

Registries built on earlier AKSDB/JLDR prototypes, or on template v0.1.0, migrate as follows.

| Earlier name or form | v0.2.0 | Rationale |
|---|---|---|
| `ds_id_uuidv4` | `dataset_id` | Type belongs in the dictionary, not the column name. |
| `release_id_uuidv7` | `release_id` | Same principle. |
| `party_uuidv4` | `party_id` | Consistent opaque-ID convention. |
| `party_slug`, or `party_id` holding a slug | `party_iid` | `_iid` always means a readable immutable identifier. |
| `eml_packageId` | `eml_package_id` | All registry headers use snake_case. |
| `artifact_type` (dictionary) | `table_iid` | One name for the table identifier. |
| "Required once release_status reaches 'X'" in `notes` | `required_from_status = X` | Machine-readable stage gating. |
| `parties.role_default` | removed | Roles belong in party-roles. |
| party-roles `role`, `role_degree` | `role_code`, `contribution_degree`; plus `role_assignment_id`, `role_basis`, `role_source` | One row = one evidenced role assertion. |
| spaced pipes `yes \| no`, `a \| b` | `yes\|no`, `a\|b` | Pipe lists have no padding. |
| `aksdb:{vocab}/{code}` concept IDs | `{vocab_iid}--{code}` | One derivable form. |
| snake_case local term codes (`on_hold`, `soil_lab`) | kebab-case (`on-hold`) | Lab and local vocabularies use kebab-case. |
| `project.toml`, `aksdb-project.toml` | `data-registry.toml` | One marker file name lab-wide. |
| dates like `29DEC2019`, `7/5/06` | `2019-12-29`, `2006-07-05` | ISO 8601 inside files; record how ambiguous dates were read. |

Do not silently rewrite an established project registry. Treat migration as a versioned change:
update the dictionary, records, scripts and validation together, and log every changed value.
AKSDB's migration (`aksdb_v2-1/_migration/`) is a worked example: a one-time build script plus a CSV
log of every value it changed.
