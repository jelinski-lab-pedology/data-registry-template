# Scripts and automation

The registry standard is intentionally usable without a database server. Small command-line tools provide repeatable operations around CSV files and filesystem releases.

## Core generic tools

All core tools are standard-library Python 3.8+, find the project root through `registry_paths.py`,
and read the directory layout from `data-registry.toml`.

### `registry_paths.py`

Root discovery, layout, and project-relative POSIX paths. Every other script imports it.
`python scripts/registry_paths.py` prints the resolved layout as a self-check.

### `mint_ids.py`

Mints dataset, release, party and role-assignment identifiers, and refuses duplicates already in the
registry:

```bash
python scripts/mint_ids.py concept kenai-wetlands                 # alias: dataset
python scripts/mint_ids.py release kenai-wetlands <dataset-id> --ingest 2026-09-15 --rev 1
python scripts/mint_ids.py party jane-smith
python scripts/mint_ids.py uuid4                                  # e.g. role_assignment_id
```

IDs should be minted by the tool rather than typed manually.

### `manifest.py`

Hashes a frozen raw release into a deterministic SHA-256 manifest, prints the four integrity fields
with a **project-relative** `file_manifest_path`, and verifies a release later:

```bash
python scripts/manifest.py --ds-iid kenai-wetlands --release-slug kenai-wetlands--ing20260915--r001
python scripts/manifest.py --ds-iid kenai-wetlands --release-slug kenai-wetlands--ing20260915--r001 --check
```

### `validate_registry.py`

Validates the registry, the dictionaries and every vocabulary (see *Validation and review*). Exit
code 0 = clean, 1 = errors, 2 = could not run. Run it before every commit.

A project validator can build on it:

```python
from validate_registry import Report, run, check_rows
rep = Report(); ctx = run(project_root(), rep)   # registry layer
# ... project-specific checks using ctx["project_spec"], ctx["vocabs"], ctx["packages"] ...
```

### `build_field_tables.py`

Regenerates the handbook's field-reference tables from the dictionary. Run it before rendering.

## Optional/source-specific tools

The AKSDB work produced several useful utilities that should be treated as optional tooling rather than mandatory parts of the registry standard.

### `inventory.py`

Profiles fields in extracted CSVs and creates a machine-generated field inventory with type inference and quality flags.

Useful when a project must harmonize large heterogeneous tabular deliveries.

### `extract_mdb.py`

Reproducibly extracts Microsoft Access `.mdb`/`.accdb` deliveries with `mdbtools`, capturing source tables and schema.

Useful only for projects that receive Access databases.

### `extract_props.py`

Recovers Access field descriptions, properties, and query definitions that are not exposed by basic table export.

### `convert_map.py`

Converts legacy wide mapping workbooks into a normalized long-format mapping table.

## Core vs. optional philosophy

The lab standard should avoid requiring every project to inherit the full complexity of the most complicated project.

A good boundary is:

```text
core:
    identity
    packages
    parties
    roles
    vocabularies
    manifests
    validation

optional:
    field inventories
    database extraction
    source-schema capture
    harmonization maps
    scientific schema validation
```

## Running scripts from anywhere

`registry_paths.py` locates the project root by walking up to `data-registry.toml`, so every tool runs
from any directory inside a project. Registry paths are always written relative to the project root.

## Reproducibility

If a manual transformation is repeated more than once, strongly consider turning it into a script.

Examples:

- extracting tables;
- renaming columns;
- fixing encodings;
- creating manifests;
- generating inventories;
- validating vocabularies;
- compiling reports.

The objective is not to automate every judgment. It is to automate repeatable operations so human attention can focus on judgment.
