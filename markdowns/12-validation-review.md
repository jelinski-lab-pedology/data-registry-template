# Validation and review

Registry quality depends on both machine validation and human review.

Neither is sufficient alone.

## Machine validation

`python scripts/validate_registry.py` checks, and exits non-zero on any error:

### Structure

- UTF-8 without a byte-order mark, `\n` line endings, a header row;
- exact header order against the dictionary; no missing or extra columns;
- every row has as many fields as the header (an unquoted comma is caught here);
- no duplicated identifiers (`dataset_id`/`ds_iid` one-to-one, unique slugs, party and role IDs).

### Requiredness

- required fields populated;
- conditional fields required once the release reaches the column's `required_from_status`;
- null tokens legal for the column; pandas' default missing-value strings (`NA`, `NULL`, `None`…) rejected.

### Patterns and types

- UUIDs, IIDs, release slugs, ISO dates and SHA-256 strings against their patterns;
- integers and floats parse, and fall within their ranges.

### Controlled values

- enum values belong to the inline allowed list; multi-valued cells use unpadded pipes;
- vocabulary values exist in the referenced vocabulary (deprecated terms produce a warning);
- every vocabulary file follows the vocab schema: `concept_iid = {vocab_iid}--{code}`, unique codes,
  kebab-case codes in `vocab--*` files, `broader_id` / `replaced_by` resolving in the same file;
- dictionary tables and `vocab--registry-table-iid` correspond in both directions.

### Referential integrity

- party-role `ds_iid`, `release_slug` and `party_iid` exist, and the release belongs to the dataset;
- `release_slug` encodes its `ds_iid` and `ingest_date`; `release_id` embeds `ingest_date`;
- `upstream_release_ids` resolve (warning).

### File integrity

- `file_manifest_path` follows the convention and exists;
- the manifest's SHA-256 matches `manifest_sha256`, and its line count matches `file_count`;
- full verification of the raw files: `python scripts/manifest.py --ds-iid … --release-slug … --check`.

## Conditional role validation

The legal `role_code` depends on `role_schema`: `role_schema = credit` means the code must exist in
`vocab/vocab--credit-roles.csv`, and a `contribution_degree` must exist in
`vocab/vocab--credit-contribution-degree.csv`. The validator implements this, and rejects a
`contribution_degree` on any other schema.

## Human review

Human review must consider things a validator cannot reliably determine.

### Identity review

- Is this really a new dataset?
- Is the party already registered under another name?
- Does this release overlap but not descend from an earlier release?

### Provenance review

- Is the source organization correct?
- Is the citation faithful to the source?
- Did a collaborator provide files that originated elsewhere?

### Rights review

- Is the stated license actually attached to this dataset?
- Are there redistribution restrictions?
- Does an agency permission apply only to certain subsets?

### Contributor review

- Is the CRediT role supported by evidence?
- Is the role dataset-level or release-specific?
- Are field collectors and curators being made visible rather than erased?

### Scientific review

- Does the abstract accurately describe what is in the files?
- Are spatial and temporal coverage statements defensible?
- Is the processing summary technically accurate?

## Suggested review checklist

Before changing `release_status` to a completed/registered state:

- [ ] Dataset vs. release decision reviewed.
- [ ] Required IDs minted by the project script.
- [ ] Raw acquisition preserved unchanged.
- [ ] Manifest generated.
- [ ] Required package fields reviewed.
- [ ] Source citation/provenance reviewed.
- [ ] Rights reviewed.
- [ ] Parties deduplicated.
- [ ] Party roles supported by evidence.
- [ ] Controlled values validated.
- [ ] Paths are portable/project-relative.
- [ ] Uncertainties documented.
- [ ] Validator passes.
- [ ] Another person or a deliberate second-pass review has inspected the entry.

## Errors vs. warnings

Validators should distinguish:

### Errors

Conditions that violate the registry standard.

Examples:

- missing required ID;
- invalid controlled value;
- broken foreign key;
- malformed release slug;
- header inconsistent with dictionary.

### Warnings

Conditions that may be valid but deserve attention.

Examples:

- a release has no DOI;
- a rights field is `unk`;
- a party lacks ORCID;
- temporal coverage is absent because the dataset is timeless/reference-only;
- a release has no public landing page.

Do not turn every incomplete metadata field into an error; that encourages invented values.
