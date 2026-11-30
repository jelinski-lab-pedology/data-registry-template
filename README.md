# Jelinski Pedology Group Data Registry

A shared, machine-readable registry standard for documenting datasets used across Jelinski Pedology Group research projects. **Version 0.2.1** (see [CHANGELOG.md](CHANGELOG.md)).

The registry makes dataset identity, provenance, releases, rights, integrity, controlled terms and contributor roles explicit **before** source data are harmonized, analyzed or transformed. The system of record is a set of version-controlled CSV files, controlled vocabularies and standard-library Python tools. The handbook (`markdowns/`, rendered to `docs/`) explains it in full.

> **Core principle:** register the dataset you actually received, preserve its raw bytes, document where it came from and what it contains, record who contributed and how, and keep uncertainty visible rather than filling gaps with guesses.

## What is in this repository

```text
data-registry.toml     project marker and configuration (layout, prefix, standard version)
registry/              the five registry files (below)
vocab/                 lab-standard controlled vocabularies, vocab--*.csv
scripts/               registry_paths, mint_ids, manifest, validate_registry, build_field_tables
data/                  data/<ds_iid>/<release_slug>/{raw,extracted,reference}/  (empty in the template)
markdowns/  docs/      handbook source (Quarto) and rendered book
CHANGELOG.md           what changed between versions
```

The shared lab data-management glossary is maintained in a **separate repository**.

## The five registry files

| File | One row is |
|---|---|
| `registry--packages.csv` | one acquired release of one dataset concept |
| `registry--parties.csv` | one person or organization |
| `registry--party-roles.csv` | one role assertion: party × dataset or release × role |
| `registry--dictionary.csv` | one column of a registry file, including the dictionary itself |
| `registry--vocab-schema.csv` | header only: the structure every vocabulary file follows |

Every column of every registry file is defined in `registry--dictionary.csv`. The handbook's field tables are generated from it.

## Start a project from the template

1. Copy `data-registry.toml`, `registry/`, `vocab/` and `scripts/` into the new project.
2. In `data-registry.toml`, set `[project] name` and `prefix`. Change `[layout]` only if the project uses a different directory tree.
3. Leave the copied dictionary, `vocab--*.csv` files and scripts **unmodified**. Project-specific vocabularies are `<prefix>--vocab--*.csv`; project artifacts go in an optional project dictionary (handbook ch. 3 and 7).
4. Run `python scripts/validate_registry.py`. It should report 0 errors.

## Register a dataset

```bash
python scripts/mint_ids.py concept my-dataset                                   # new dataset only
python scripts/mint_ids.py release my-dataset <dataset_id> --ingest 2026-09-15 --rev 1
# put the delivery, unchanged, in data/my-dataset/my-dataset--ing20260915--r001/raw/
python scripts/manifest.py --ds-iid my-dataset --release-slug my-dataset--ing20260915--r001
# paste the four integrity fields into a new packages row; add parties and roles
python scripts/validate_registry.py
```

The full workflow, the review checklists and the LLM-assisted first-pass prompts are in handbook chapters 10–12 and 15.

## Conventions in one screen

- **Identifiers:** `*_id` = opaque UUID (`dataset_id`, `party_id`, `role_assignment_id` v4; `release_id` v7). `*_iid` = readable, lowercase kebab-case, immutable once published. `release_slug` = `{ds_iid}--ing{YYYYMMDD}--r{NNN}`.
- **Nulls:** blank = not yet determined · `nap` = not applicable · `unk` = investigated, undeterminable. Never `NA`, `N/A`, `NULL`, `None` or `-9999`.
- **CSV:** UTF-8 without BOM, `\n` line endings, one header row; multi-valued cells use unpadded pipes: `soil-carbon|vegetation`. Edit with a CSV library, never with text substitution: a comma in an unquoted field silently splits it.
- **Booleans:** `0|1` (`1` = yes); blank = not recorded.
- **Dates:** inside files ISO `YYYY-MM-DD`, always in full; an unknown month or day is `XX` (`2009-07-XX`, `2009-XX-XX`), never truncated (`2009`) or `00`; in file and directory names `YYYYMMDD`.
- **Paths:** relative to the project root, POSIX separators.
- **Vocabularies:** 16-column schema; `concept_iid` = `{vocab_iid}--{code}`; kebab-case codes for lab and local vocabularies, canonical codes kept for adopted external standards.
- **Stage gating:** a conditional column becomes required once a release reaches the `release_status` named in the dictionary's `required_from_status`.

## Render the handbook

```bash
python scripts/build_field_tables.py     # regenerate field tables from the dictionary
cd markdowns && quarto render --to html  # writes ../docs/
```

## Governance and versions

Adding a dataset row is routine registry work. Changing a standardized column, identifier convention, vocabulary structure or relationship model is a **standard change**: make it in this repository, update the dictionary, vocabularies, scripts, handbook and `CHANGELOG.md` together, and tag a version. Projects declare the version they implement in `data-registry.toml` (`[registry] standard_version`). Until v1.0, treat changes as design changes that may require migration.

The registry is useful only if another researcher can later determine what data entered the project, which exact release was used, where it came from, what rights applied, what was done to it, who contributed, what the controlled terms mean, what remains uncertain, and whether today's files are the ones originally registered. The objective is a **reviewable, traceable, reproducible record that improves over time**.
