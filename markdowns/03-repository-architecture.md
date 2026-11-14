# Repository architecture

## Recommended project tree

The template's default tree uses descriptive directories without numeric prefixes:

```text
project/
├── README.md
├── data-registry.toml            # project marker and configuration (required)
├── registry/
│   ├── registry--packages.csv
│   ├── registry--parties.csv
│   ├── registry--party-roles.csv
│   ├── registry--dictionary.csv
│   └── registry--vocab-schema.csv
├── vocab/
│   ├── vocab--registry-table-iid.csv
│   ├── vocab--content-domains.csv
│   ├── vocab--release-status.csv
│   ├── vocab--role-schema.csv
│   ├── vocab--credit-roles.csv
│   ├── vocab--credit-contribution-degree.csv
│   └── <prefix>--vocab--*.csv    # project-owned vocabularies, if any
├── data/
│   └── <ds_iid>/
│       └── <release_slug>/
│           ├── raw/
│           ├── extracted/
│           ├── reference/
│           └── <release_slug>.sha256
├── scripts/
│   ├── registry_paths.py
│   ├── mint_ids.py
│   ├── manifest.py
│   ├── validate_registry.py
│   └── build_field_tables.py
├── markdowns/                    # handbook source (Quarto)
└── docs/                         # rendered handbook
```

The lab glossary lives in a **separate repository** and is not part of this project tree.

## Configuring the layout

`data-registry.toml` is both the project marker and its configuration. Scripts find the project
root by walking up from the working directory until they find this file, so they run from anywhere
inside a project.

The `[layout]` table names the directories. A project may use its own tree, and the same scripts
still work. AKSDB, for example, keeps numbered directories:

```toml
[layout]
registry = "03-registry"
vocab = "05-vocab"
data = "data"
scripts = "_scripts"
```

Directory *contents* and file names are the standard; directory names are configuration.

## `registry/`

The `registry/` directory contains the standardized tables that define and populate the project registry.

A useful rule is:

> Every standardized CSV in `registry/` must be defined by `registry--dictionary.csv`.

The five canonical registry artifacts are:

### `registry--packages.csv`

Dataset- and release-level descriptive metadata, provenance, coverage, rights, processing, integrity, and status.

### `registry--parties.csv`

Stable identities for people and organizations referenced by the registry.

### `registry--party-roles.csv`

Relationships between parties and datasets/releases. One row should represent one role assertion.

### `registry--dictionary.csv`

Field-level specification for all standardized registry tables, including itself and the vocabulary schema.

### `registry--vocab-schema.csv`

An intentionally empty, header-only CSV that physically represents the common schema all vocabulary files must follow.

It is not a vocabulary. It is a standardized registry artifact whose columns are defined in the dictionary.

## `vocab/`

The `vocab/` directory contains controlled value sets used by registry fields.

Every file in it must conform to the header in `registry--vocab-schema.csv`.

**The filename prefix says who owns the vocabulary:**

- `vocab--{name}.csv` — lab-standard vocabularies, kept byte-identical to the template in every project;
- `{prefix}--vocab--{name}.csv` — vocabularies a project owns, where `prefix` is `[project] prefix`
  in `data-registry.toml` (e.g. `aksdb--vocab--texture.csv`).

The lab-standard vocabularies in v0.2.0 are `vocab--registry-table-iid`, `vocab--content-domains`,
`vocab--release-status`, `vocab--role-schema`, `vocab--credit-roles` and
`vocab--credit-contribution-degree`.

## `data/`

The `data/` directory contains acquired releases and derived material.

```text
data/<ds_iid>/<release_slug>/
```

creates a direct mapping between registry identities and filesystem locations.

A release directory may contain:

- `raw/` — unchanged acquired files;
- `extracted/` — machine-generated exports from source containers or databases;
- `reference/` — documentation supplied with the release or curated reference material;
- curation tables or inventories;
- a manifest beside the directories it describes.

Projects may add additional derived directories, but raw acquisitions should remain immutable.

## `scripts/`

Core scripts implement repeatable registry operations. They are standard-library Python and
projects copy them unmodified, so a project can state exactly which template version it runs:

- `registry_paths.py` — root discovery, layout, and project-relative paths;
- `mint_ids.py` — mint dataset, release, party and role-assignment identifiers, refusing duplicates;
- `manifest.py` — create and verify SHA-256 manifests;
- `validate_registry.py` — validate the registry, its dictionaries and every vocabulary;
- `build_field_tables.py` — regenerate the handbook's field tables from the dictionary.

Source-specific tooling (database extraction, field inventories, harmonization) belongs in project
repositories. A project validator can import `validate_registry.run()` and add its own checks.

## `markdowns/` and `docs/`

`markdowns/` holds the Quarto source of this handbook; `docs/` holds the rendered book.

The documentation explains the standard, but does not replace the machine-readable registry. Field
tables in the handbook are generated from the dictionary, never typed by hand.

## Project dictionaries

A project may define its own artifacts (a scientific schema, curation files) with a **project
dictionary**: a second file using exactly the same columns as `registry--dictionary.csv`, named in
`data-registry.toml`:

```toml
[registry]
project_dictionary = "aksdb--dictionary.csv"
project_table_vocab = "aksdb--vocab--artifact-types"
```

`validate_registry.py` checks the project dictionary's structure; the project's own validator checks
the files it describes. A project dictionary may not redefine the lab registry tables.

## Separate glossary repository

The shared lab glossary is maintained independently because it has a different lifecycle from project registries.

Projects can link to the glossary repository in documentation without copying all glossary content into each registry. This avoids divergent definitions and allows terms to evolve through one shared Git history.

## Dependency model

The architecture can be summarized as:

```text
registry--dictionary.csv
        │
        ├── defines registry--packages.csv
        ├── defines registry--parties.csv
        ├── defines registry--party-roles.csv
        ├── defines itself
        └── defines registry--vocab-schema.csv
                              │
                              └── constrains every CSV in vocab/

<prefix>--dictionary.csv (optional, same columns)
        └── defines a project's own artifacts
```

Project-specific scientific data structures sit outside this core and can build on it without changing the shared registry standard.
