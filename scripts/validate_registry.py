#!/usr/bin/env python3
"""
validate_registry.py - check a lab data registry against its dictionary.

Scope: the registry files (registry--packages/parties/party-roles/
vocab-schema), the registry dictionary itself, every controlled vocabulary
in the vocab directory, and - when data-registry.toml names one - a project
dictionary (structure only; a project's own validator checks the files that
dictionary describes, and can import run() from here).

Checks
------
  CSV dialect   UTF-8, no BOM, \\n line endings, header present
  dictionaries  contiguous ordinals, domains carry allowed_values / vocab_ref,
                regexes compile, enums unpadded, vocab_refs resolve, table ids
                match the table vocabulary (both directions)
  every cell    required / null tokens / pandas NA tokens / enum / pattern /
                range / numeric / vocabulary membership / registry references,
                and stage gating (dictionary column required_from_status)
  packages      ds_iid <-> dataset_id one-to-one; unique slugs and ids; slug
                encodes ds_iid and ingest_date; release_id timestamp matches
                ingest_date; manifest path convention, existence, SHA-256 and
                file count; upstream_release_ids resolve
  parties       unique ids; person / organization name rules
  party-roles   unique ids; references resolve; release belongs to dataset;
                role_code in the role_schema vocabulary; role_source present
                when role_basis = documented
  vocabularies  header = vocab schema; concept_iid = {vocab_iid}--{concept_code(code)};
                unique ids and codes; broader_id / replaced_by resolve; lab
                vocabularies (vocab--*) use lowercase kebab-case codes

Pure standard library. Python 3.8+.

Usage
-----
  python scripts/validate_registry.py              # everything in scope
  python scripts/validate_registry.py --quiet      # errors only
  python scripts/validate_registry.py --strict     # warnings fail too

Exit codes: 0 clean, 1 errors found, 2 could not run.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import re
import sys
import uuid
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from registry_paths import (  # noqa: E402
    LAB_VOCAB_PREFIX, RegistryPathError, dictionary_path, load_config, manifest_path,
    parse_release_slug, project_dictionary_path, project_root, project_vocab_prefix,
    registry_dir, rel, vocab_dir, vocab_iid,
)

NULL_TOKENS = {"nap", "unk"}
# pandas.read_csv default na_values (case-sensitive), minus the empty string
PANDAS_NA = {"#N/A", "#N/A N/A", "#NA", "-1.#IND", "-1.#QNAN", "-NaN", "-nan", "1.#IND",
             "1.#QNAN", "<NA>", "N/A", "NA", "NULL", "NaN", "None", "n/a", "nan", "null"}
KEBAB = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


def concept_code(term_code):
    """The code part of a concept_iid: term_code lowercased, % -> pct, brackets and
    braces removed, _ and / -> -  (texture COS -> cos; UCUM [degF] -> degf, % -> pct)."""
    s = term_code.lower().replace("%", "pct")
    s = re.sub(r"[\[\]{}()]", "", s)
    return re.sub(r"[_/]", "-", s)
REGISTRY_TABLES = ("packages", "parties", "party-roles")
ROLE_VOCAB = {"credit": "vocab--credit-roles"}          # role_schema -> vocabulary
OUT_OF_SEQUENCE = {"superseded", "on-hold"}             # release states outside the stage order
REGISTRY_REFS = ("registry--packages", "registry--parties")


class Report:
    def __init__(self):
        self.items = []

    def error(self, where, msg, key=None):
        self.items.append(("ERROR", where, msg, key))

    def warn(self, where, msg, key=None):
        self.items.append(("WARN", where, msg, key))

    def counts(self):
        return (sum(1 for i in self.items if i[0] == "ERROR"),
                sum(1 for i in self.items if i[0] == "WARN"))

    def lines(self):
        """Collapse repeated per-row findings (same key) into one line."""
        groups, out = defaultdict(list), []
        for sev, where, msg, key in self.items:
            if key is None:
                out.append((sev, where, msg))
            else:
                groups[(sev, where, key)].append(msg)
        for (sev, where, key), msgs in groups.items():
            if len(msgs) == 1:
                out.append((sev, where, msgs[0]))
            else:
                ex = "; ".join(m.split(":", 1)[0] for m in msgs[:3])
                out.append((sev, where, f"{key} - {len(msgs)} rows (e.g. {ex})"))
        order = {"ERROR": 0, "WARN": 1}
        return sorted(out, key=lambda x: (order[x[0]], x[1]))


def read_csv_strict(path: Path, rep: Report):
    where = path.name
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        rep.error(where, "file begins with a byte-order mark; CSVs are UTF-8 without BOM")
        raw = raw[3:]
    if b"\r\n" in raw:
        rep.error(where, "CRLF line endings; CSVs use \\n")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        rep.error(where, f"not valid UTF-8: {e}")
        text = raw.decode("utf-8", errors="replace")
    raw_rows = list(csv.reader(text.splitlines(True)))
    header = raw_rows[0] if raw_rows else []
    if not header:
        rep.error(where, "no header row")
    for i, r in enumerate(raw_rows[1:], 2):
        if r and len(r) != len(header):
            rep.error(where, f"row {i}: {len(r)} fields but the header has {len(header)} "
                             f"(an unquoted comma or a stray delimiter)", key="row width != header width")
    rows = [dict(zip(header, r + [""] * (len(header) - len(r)))) for r in raw_rows[1:] if r]
    return header, rows


def parse_range(spec):
    lo, _, hi = spec.partition("..")
    return (float(lo) if lo.strip() else None), (float(hi) if hi.strip() else None)


def stage_index(stages, status):
    return stages.index(status) if status in stages else None


# ---------------------------------------------------------------------------
# dictionaries
# ---------------------------------------------------------------------------
def load_dictionary(path, rep):
    header, rows = read_csv_strict(path, rep)
    spec = defaultdict(list)
    for r in rows:
        spec[r.get("table_iid", "")].append(r)
    for t in spec:
        spec[t].sort(key=lambda r: int(r["ordinal"]) if r.get("ordinal", "").isdigit() else 0)
    return header, rows, dict(spec)


def check_dictionary_self(path, header, spec, lab_spec, vocabs, table_vocab, rep, project_refs=()):
    """Structural checks for a dictionary file. lab_spec supplies the
    'dictionary' table definition (a project dictionary reuses the lab's).
    project_refs: vocab_ref names a project resolves itself (e.g. its schema
    fields), declared in data-registry.toml [registry] project_refs."""
    where = path.name
    declared = [r["column_iid"] for r in lab_spec.get("dictionary", [])]
    if header != declared:
        rep.error(where, f"header does not match the lab dictionary's 'dictionary' rows {declared}")
    for t, cols in spec.items():
        ords = [c.get("ordinal", "") for c in cols]
        if ords != [str(i) for i in range(1, len(cols) + 1)]:
            rep.error(where, f"table {t!r}: ordinals are not contiguous from 1 ({', '.join(ords)})")
        for n, k in Counter(c["column_iid"] for c in cols).items():
            if k > 1:
                rep.error(where, f"table {t!r}: column {n!r} defined {k} times")
        for c in cols:
            tag = f"{t}.{c['column_iid']}"
            dom, allowed, vref = c["value_domain_type"], c["allowed_values"], c["vocab_ref"]
            if dom in ("enum", "range", "pattern") and not allowed:
                rep.error(where, f"{tag}: value_domain_type={dom} but no allowed_values")
            if dom == "enum" and (" |" in allowed or "| " in allowed):
                rep.error(where, f"{tag}: enum members must be pipe-delimited without spaces")
            if dom == "pattern" and allowed:
                if not allowed.startswith("^"):
                    rep.error(where, f"{tag}: pattern must be a regular expression beginning with ^")
                else:
                    try:
                        re.compile(allowed)
                    except re.error as e:
                        rep.error(where, f"{tag}: pattern does not compile: {e}")
            if dom == "range" and allowed:
                try:
                    parse_range(allowed)
                except ValueError:
                    rep.error(where, f"{tag}: range {allowed!r} is not lo..hi")
            if dom == "vocab":
                if not vref:
                    rep.error(where, f"{tag}: value_domain_type=vocab but no vocab_ref")
                elif vref not in vocabs and vref not in REGISTRY_REFS and vref not in project_refs:
                    rep.error(where, f"{tag}: vocab_ref {vref!r} does not resolve to a vocabulary file, "
                                     f"a registry table, or a [registry] project_refs entry")
            if c.get("required") == "conditional" and not (c.get("required_from_status") or c.get("notes")):
                rep.warn(where, f"{tag}: required=conditional with neither required_from_status nor "
                                f"notes stating the condition")
    tables = set(spec)
    tvocab = vocabs.get(table_vocab, {}).get("terms", set())
    if not tvocab:
        rep.error(where, f"table vocabulary {table_vocab!r} not found or empty")
        return
    if tables - tvocab:
        rep.error(where, f"tables not in {table_vocab}: {sorted(tables - tvocab)}")
    if tvocab - tables:
        rep.error(where, f"{table_vocab} terms with no dictionary rows: {sorted(tvocab - tables)}")


# ---------------------------------------------------------------------------
# vocabularies
# ---------------------------------------------------------------------------
def load_vocabs(root, rep, vspec):
    """Read and check every vocabulary file. Returns {stem: info}."""
    out = {}
    vd = vocab_dir(root)
    if not vd.is_dir():
        rep.error(rel(vd, root), "vocabulary directory not found")
        return out
    pprefix = project_vocab_prefix(root)
    declared = [c["column_iid"] for c in vspec]
    for p in sorted(vd.glob("*.csv")):
        stem = p.stem
        lab = stem.startswith(LAB_VOCAB_PREFIX)
        if not (lab or (pprefix and stem.startswith(pprefix))):
            allowed = f"{LAB_VOCAB_PREFIX!r}" + (f" or {pprefix!r}" if pprefix else "")
            rep.error(p.name, f"vocabulary filename must start with {allowed}")
            continue
        header, rows = read_csv_strict(p, rep)
        vid = vocab_iid(p, root)
        out[stem] = info = dict(path=p, rows=rows, header=header, terms=set(), deprecated=set(),
                                broader={}, vid=vid, lab=lab)
        if header != declared:
            rep.error(p.name, "header does not match registry--vocab-schema")
        concepts = Counter(r.get("concept_iid", "") for r in rows)
        for c, n in concepts.items():
            if n > 1:
                rep.error(p.name, f"concept_iid {c!r} appears {n} times")
        for c, n in Counter(r.get("term_code", "") for r in rows).items():
            if n > 1:
                rep.error(p.name, f"term_code {c!r} appears {n} times; a stored value would be ambiguous")
        cset = set(concepts)
        for i, r in enumerate(rows, 2):
            code, cid = r.get("term_code", ""), r.get("concept_iid", "")
            info["terms"].add(code)
            if r.get("status") == "deprecated":
                info["deprecated"].add(code)
                if not r.get("replaced_by"):
                    rep.warn(p.name, f"row {i}: {code!r} is deprecated with no replaced_by",
                             key="deprecated term with no replaced_by")
            if lab and code and not KEBAB.match(code):
                rep.error(p.name, f"row {i}: lab vocabulary term_code {code!r} is not lowercase kebab-case")
            expect = f"{vid}--{concept_code(code)}"
            if code and cid != expect:
                rep.error(p.name, f"row {i}: concept_iid {cid!r} should be {expect!r}",
                          key="concept_iid not {vocab_iid}--{code}")
            for col in ("broader_id", "replaced_by"):
                v = (r.get(col) or "").strip()
                if v and v not in NULL_TOKENS and v not in cset:
                    rep.error(p.name, f"row {i}: {col} {v!r} does not resolve within this vocabulary")
            if r.get("broader_id"):
                info["broader"][code] = r["broader_id"]
    return out


# ---------------------------------------------------------------------------
# generic cell checks
# ---------------------------------------------------------------------------
def check_rows(path, table, header, rows, spec, vocabs, refs, stages, rep, status_of=None):
    """Check every cell of `rows` against spec[table]. status_of(row) returns
    the release_status that governs stage-gated columns for that row."""
    where = path.name
    cols = spec.get(table, [])
    declared = [c["column_iid"] for c in cols]
    if header != declared:
        missing = [c for c in declared if c not in header]
        extra = [c for c in header if c not in declared]
        if missing:
            rep.error(where, f"missing columns: {', '.join(missing)}")
        if extra:
            rep.error(where, f"undeclared columns: {', '.join(extra)}")
        if not missing and not extra:
            rep.error(where, "column order differs from the dictionary")
    for i, r in enumerate(rows, 2):
        status = status_of(r) if status_of else ""
        for c in cols:
            col = c["column_iid"]
            if col not in r:
                continue
            v = (r[col] or "").strip()
            if (r[col] or "") != v:
                rep.warn(where, f"row {i}: '{col}' has leading/trailing whitespace",
                         key=f"'{col}' leading/trailing whitespace")
            legal = {t.strip() for t in (c["null_tokens"] or "").split("|") if t.strip()}
            if v == "":
                gate = c.get("required_from_status", "")
                if c["required"] == "yes":
                    rep.error(where, f"row {i}: required column '{col}' is empty",
                              key=f"required '{col}' empty")
                elif gate and status and status not in OUT_OF_SEQUENCE:
                    si, gi = stage_index(stages, status), stage_index(stages, gate)
                    if si is not None and gi is not None and si >= gi:
                        rep.error(where, f"row {i}: '{col}' is required once release_status reaches "
                                         f"'{gate}' (row is '{status}')",
                                  key=f"'{col}' required from '{gate}'")
                elif "blank" not in legal and c["required"] != "conditional":
                    rep.error(where, f"row {i}: '{col}' may not be blank (null_tokens: {c['null_tokens']})",
                              key=f"'{col}' may not be blank")
                continue
            dom, allowed, st = c["value_domain_type"], c["allowed_values"], c["storage_type"]
            # a column whose own domain lists the token as a value (e.g. a dictionary's
            # null_tokens column holding "unk") is reading data, not a null
            literal = (dom == "enum" and v in allowed.split("|")) or \
                      (dom == "pattern" and allowed.startswith("^") and re.match(allowed, v) is not None)
            if v in NULL_TOKENS and not literal:
                if v not in legal:
                    rep.error(where, f"row {i}: null token '{v}' is not legal in '{col}'",
                              key=f"'{v}' not legal in '{col}'")
                continue
            if v in PANDAS_NA:
                rep.error(where, f"row {i}: '{col}' = {v!r}, which pandas reads as missing; use nap or unk",
                          key=f"'{col}' holds a pandas NA token")
                continue
            if dom == "enum":
                if v not in allowed.split("|"):
                    rep.error(where, f"row {i}: '{col}' = {v!r} not in {allowed}",
                              key=f"'{col}' outside enum")
            elif dom == "pattern" and allowed.startswith("^"):
                if not re.match(allowed, v):
                    rep.error(where, f"row {i}: '{col}' = {v[:60]!r} fails pattern {allowed}",
                              key=f"'{col}' fails pattern")
            elif dom == "range":
                try:
                    x = float(v)
                    if st == "integer" and not re.fullmatch(r"[+-]?\d+", v):
                        raise ValueError
                    lo, hi = parse_range(allowed)
                    if (lo is not None and x < lo) or (hi is not None and x > hi):
                        rep.error(where, f"row {i}: '{col}' = {v} outside {allowed}",
                                  key=f"'{col}' out of range")
                except ValueError:
                    rep.error(where, f"row {i}: '{col}' = {v[:40]!r} is not {st}",
                              key=f"'{col}' not {st}")
            elif dom == "vocab":
                vref = c["vocab_ref"]
                if " |" in v or "| " in v:
                    rep.error(where, f"row {i}: '{col}' uses padded pipes; write a|b",
                              key=f"'{col}' padded pipes")
                if vref in refs:
                    legalset = refs[vref](col)
                elif vref in vocabs:
                    legalset = vocabs[vref]["terms"]
                else:
                    continue
                for part in [x.strip() for x in v.split("|")]:
                    if part not in legalset:
                        rep.error(where, f"row {i}: '{col}' = {part!r} not in {vref}",
                                  key=f"'{col}' value not in {vref}")
                    elif vref in vocabs and part in vocabs[vref]["deprecated"]:
                        rep.warn(where, f"row {i}: '{col}' = {part!r} is deprecated")


# ---------------------------------------------------------------------------
# registry cross checks
# ---------------------------------------------------------------------------
def check_packages(root, p, rows, rep):
    where = p.name
    ds_to_id, id_to_ds = defaultdict(set), defaultdict(set)
    for r in rows:
        ds_to_id[r["ds_iid"]].add(r["dataset_id"])
        id_to_ds[r["dataset_id"]].add(r["ds_iid"])
    for ds, ids in ds_to_id.items():
        if len(ids) > 1:
            rep.error(where, f"ds_iid {ds!r} has {len(ids)} different dataset_ids")
    for did, dss in id_to_ds.items():
        if len(dss) > 1:
            rep.error(where, f"dataset_id {did} is shared by ds_iids {sorted(dss)}")
    for col in ("release_slug", "release_id"):
        for v, n in Counter(r[col] for r in rows if r[col]).items():
            if n > 1:
                rep.error(where, f"{col} {v} appears {n} times")
    rids = {r["release_id"] for r in rows if r["release_id"]}
    for i, r in enumerate(rows, 2):
        slug, ds, rid = r["release_slug"], r["ds_iid"], r["release_id"]
        if bool(slug) != bool(rid):
            rep.error(where, f"row {i}: release_slug and release_id must both be present or both blank")
        if slug:
            try:
                sds, sdate, _rev = parse_release_slug(slug)
                if sds != ds:
                    rep.error(where, f"row {i}: release_slug encodes ds_iid {sds!r}, row says {ds!r}")
                if r["ingest_date"] and sdate != r["ingest_date"]:
                    rep.error(where, f"row {i}: release_slug date {sdate} != ingest_date {r['ingest_date']}")
            except RegistryPathError as e:
                rep.error(where, f"row {i}: {e}")
        if rid and r["ingest_date"]:
            try:
                ts = datetime.fromtimestamp((uuid.UUID(rid).int >> 80) / 1000,
                                            tz=timezone.utc).date().isoformat()
                if ts != r["ingest_date"]:
                    rep.warn(where, f"row {i}: release_id embeds {ts}, ingest_date is {r['ingest_date']}",
                             key="release_id timestamp != ingest_date")
            except ValueError:
                pass
        for up in [x.strip() for x in r["upstream_release_ids"].split("|") if x.strip()]:
            if up not in NULL_TOKENS and up not in rids:
                rep.warn(where, f"row {i}: upstream_release_ids entry {up[:50]!r} is not a release_id "
                                f"in this registry", key="upstream_release_ids entry does not resolve")
        mp = r["file_manifest_path"]
        if mp and mp not in NULL_TOKENS and slug:
            expected = rel(manifest_path(ds, slug, root), root)
            if mp != expected:
                rep.error(where, f"row {i}: file_manifest_path {mp!r} should be {expected!r}")
            f = root / mp
            if not f.is_file():
                rep.error(where, f"row {i}: manifest not found at {mp}")
            else:
                body = f.read_bytes()
                if r["manifest_sha256"] and hashlib.sha256(body).hexdigest() != r["manifest_sha256"]:
                    rep.error(where, f"row {i}: manifest_sha256 does not match {mp}")
                n = sum(1 for line in body.decode("utf-8").splitlines() if line.strip())
                if r["file_count"].isdigit() and int(r["file_count"]) != n:
                    rep.error(where, f"row {i}: file_count {r['file_count']} but the manifest lists {n} files")
        if r["release_status"] in OUT_OF_SEQUENCE:
            rep.warn(where, f"row {i}: release_status {r['release_status']!r} is outside the stage "
                            f"sequence, so stage-gated columns are not checked",
                     key="release outside the stage sequence")


def check_parties(p, rows, rep):
    where = p.name
    for col in ("party_id", "party_iid"):
        for v, n in Counter(r[col] for r in rows).items():
            if n > 1:
                rep.error(where, f"{col} {v} appears {n} times")
    for i, r in enumerate(rows, 2):
        if r["type"] == "person":
            for c in ("given_name", "surname"):
                if r[c] in ("", "nap"):
                    rep.error(where, f"row {i}: person party needs {c}")
            if r["org_name"] not in ("", "nap"):
                rep.warn(where, f"row {i}: org_name should be nap for a person; use organization "
                                f"for the affiliation")
        elif r["type"] == "organization":
            if r["org_name"] in ("", "nap"):
                rep.error(where, f"row {i}: organization party needs org_name")


def check_party_roles(p, rows, pkg_rows, vocabs, spec, rep):
    where = p.name
    code_vref = next((c["vocab_ref"] for c in spec.get("party-roles", [])
                      if c["column_iid"] == "role_code"), "")
    for v, n in Counter(r["role_assignment_id"] for r in rows).items():
        if n > 1:
            rep.error(where, f"role_assignment_id {v} appears {n} times")
    slug_ds = {r["release_slug"]: r["ds_iid"] for r in pkg_rows if r["release_slug"]}
    for i, r in enumerate(rows, 2):
        s = r["release_slug"]
        if s and s in slug_ds and slug_ds[s] != r["ds_iid"]:
            rep.error(where, f"row {i}: release {s} belongs to {slug_ds[s]!r}, not {r['ds_iid']!r}")
        vname = ROLE_VOCAB.get(r["role_schema"])
        # role_code's dictionary vocab_ref already covers the credit vocabulary;
        # this check matters once a second role_schema is in use.
        if vname and vname != code_vref and vname in vocabs and r["role_code"] not in vocabs[vname]["terms"]:
            rep.error(where, f"row {i}: role_code {r['role_code']!r} not in {vname}")
        if r["role_schema"] != "credit" and r["contribution_degree"] not in ("", "nap"):
            rep.error(where, f"row {i}: contribution_degree applies only when role_schema = credit")
        if r["role_basis"] == "documented" and r["role_source"] in ("", "nap", "unk"):
            rep.error(where, f"row {i}: role_basis = documented requires role_source")


# ---------------------------------------------------------------------------
def run(root, rep):
    """Validate the registry layer. Returns a context dict that a project's
    own validator can build on (spec, project spec, vocabs, stages, rows)."""
    lab_path = dictionary_path(root)
    if not lab_path.is_file():
        raise RegistryPathError(f"dictionary not found at {rel(lab_path, root)}")
    dheader, drows, spec = load_dictionary(lab_path, rep)
    vocabs = load_vocabs(root, rep, spec.get("vocab-schema", []))
    for info in vocabs.values():
        check_rows(info["path"], "vocab-schema", info["header"], info["rows"], spec, vocabs, {}, [], rep)
    check_dictionary_self(lab_path, dheader, spec, spec, vocabs, "vocab--registry-table-iid", rep)
    check_rows(lab_path, "dictionary", dheader, drows, spec, vocabs, {}, [], rep)

    pspec, prows, ppath = {}, [], project_dictionary_path(root)
    if ppath is not None:
        regcfg = load_config(str(root)).get("registry", {})
        tvocab = regcfg.get("project_table_vocab", "")
        prefs = tuple(regcfg.get("project_refs", []))
        if not ppath.is_file():
            rep.error(rel(registry_dir(root), root), f"project dictionary {ppath.name} named in "
                                                      f"data-registry.toml not found")
        elif not tvocab:
            rep.error("data-registry.toml", "[registry] project_dictionary is set but "
                                            "project_table_vocab is not")
        else:
            ph, prows, pspec = load_dictionary(ppath, rep)
            overlap = set(pspec) & set(spec)
            if overlap:
                rep.error(ppath.name, f"redefines lab registry tables {sorted(overlap)}")
            check_dictionary_self(ppath, ph, pspec, spec, vocabs, tvocab, rep, prefs)
            # a project dictionary's table_iid is governed by the project's table vocabulary
            dspec = {"dictionary": [dict(c, vocab_ref=tvocab) if c["column_iid"] == "table_iid" else c
                                    for c in spec["dictionary"]]}
            check_rows(ppath, "dictionary", ph, prows, dspec, vocabs, {}, [], rep)

    rs = vocabs.get("vocab--release-status", {}).get("rows", [])
    stages = [r["term_code"] for r in rs if r["term_code"] not in OUT_OF_SEQUENCE]

    vs = registry_dir(root) / "registry--vocab-schema.csv"
    if vs.is_file():
        h, extra = read_csv_strict(vs, rep)
        if h != [c["column_iid"] for c in spec.get("vocab-schema", [])]:
            rep.error(vs.name, "header does not match the dictionary's vocab-schema rows")
        if extra:
            rep.error(vs.name, "is a header-only schema file but has data rows")
    else:
        rep.error(rel(registry_dir(root), root), "missing registry--vocab-schema.csv")

    loaded = {}
    for t in REGISTRY_TABLES:
        p = registry_dir(root) / f"registry--{t}.csv"
        if not p.is_file():
            rep.error(rel(registry_dir(root), root), f"missing {p.name}")
            loaded[t] = (p, [], [])
            continue
        h, rows = read_csv_strict(p, rep)
        loaded[t] = (p, h, rows)
    pkg_rows, party_rows = loaded["packages"][2], loaded["parties"][2]
    refs = {
        "registry--packages": lambda col: ({r["release_slug"] for r in pkg_rows if r["release_slug"]}
                                           if "release" in col
                                           else {r["ds_iid"] for r in pkg_rows}),
        "registry--parties": lambda col: {r["party_iid"] for r in party_rows},
    }
    for t in REGISTRY_TABLES:
        p, h, rows = loaded[t]
        if h:
            check_rows(p, t, h, rows, spec, vocabs, refs, stages, rep,
                       status_of=(lambda r: (r.get("release_status") or "").strip()) if t == "packages" else None)
    if loaded["packages"][1]:
        check_packages(root, loaded["packages"][0], pkg_rows, rep)
    if loaded["parties"][1]:
        check_parties(loaded["parties"][0], party_rows, rep)
    if loaded["party-roles"][1]:
        check_party_roles(loaded["party-roles"][0], loaded["party-roles"][2], pkg_rows, vocabs, spec, rep)
    return dict(spec=spec, dictionary_rows=drows, project_spec=pspec, project_rows=prows,
                vocabs=vocabs, stages=stages, refs=refs, packages=pkg_rows, parties=party_rows,
                party_roles=loaded["party-roles"][2])


def print_report(root, ctx, rep, quiet=False):
    print(f"# project      : {root}")
    print(f"# dictionary   : {len(ctx['dictionary_rows'])} rows, {len(ctx['spec'])} tables"
          + (f" · project dictionary {len(ctx['project_rows'])} rows, {len(ctx['project_spec'])} tables"
             if ctx["project_rows"] else ""))
    print(f"# vocabularies : {len(ctx['vocabs'])}")
    print(f"# packages     : {len(ctx['packages'])} rows · parties {len(ctx['parties'])} · "
          f"party-roles {len(ctx['party_roles'])}")
    print()
    for sev, where, msg in rep.lines():
        if quiet and sev != "ERROR":
            continue
        print(f"{sev:5s} {where}: {msg}")
    e, w = rep.counts()
    print(f"\n# {e} error(s), {w} warning(s)")
    return e, w


def main():
    ap = argparse.ArgumentParser(description="Validate a lab data registry.")
    ap.add_argument("--strict", action="store_true", help="warnings fail too")
    ap.add_argument("--quiet", action="store_true", help="print errors only")
    a = ap.parse_args()
    try:
        root = project_root()
        rep = Report()
        ctx = run(root, rep)
    except RegistryPathError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(2)
    e, w = print_report(root, ctx, rep, a.quiet)
    sys.exit(1 if (e or (a.strict and w)) else 0)


if __name__ == "__main__":
    main()
