#!/usr/bin/env python3
"""
registry_paths.py - project-root discovery and path resolution for the
Jelinski Lab data registry.

Every registry script imports this instead of solving paths on its own.
Pure standard library. Python 3.8+.

How it finds things
-------------------
The project root is the nearest directory, walking up from the working
directory, that contains ``data-registry.toml`` (the way git finds .git), so
scripts run from anywhere inside a project.

Directory names come from the ``[layout]`` table of that file, so a project
may use its own tree (e.g. AKSDB's numbered ``03-registry/``) and the same
scripts still work. Anything not set falls back to the template defaults:

    [layout]                      default
    registry   = "registry"
    vocab      = "vocab"
    data       = "data"
    scripts    = "scripts"
    docs       = "docs"
    [layout.release]
    raw        = "raw"
    extracted  = "extracted"
    reference  = "reference"

Recording paths
---------------
Paths written into a registry are relative to the project root with POSIX
separators (``rel()``); paths inside a manifest body are relative to the
hashed directory.

Self-check:
    python scripts/registry_paths.py
    python scripts/registry_paths.py --ds-iid my-dataset --release-slug my-dataset--ing20250101--r001
"""
from __future__ import annotations

import argparse
import re
import sys
from functools import lru_cache
from pathlib import Path

MARKER = "data-registry.toml"
MANIFEST_SUFFIX = ".sha256"
LAB_VOCAB_PREFIX = "vocab--"

DEFAULT_LAYOUT = {
    "registry": "registry", "vocab": "vocab", "data": "data",
    "scripts": "scripts", "docs": "docs",
}
DEFAULT_RELEASE = {"raw": "raw", "extracted": "extracted", "reference": "reference"}


class RegistryPathError(RuntimeError):
    """Raised when a path cannot be resolved within the project."""


# ---------------------------------------------------------------------------
# configuration
# ---------------------------------------------------------------------------
def _parse_toml_subset(text):
    """Minimal TOML reader for Python < 3.11 without tomli: [tables],
    [dotted.tables], key = "string" | number | true/false | [list of strings].
    Enough for data-registry.toml; not a general TOML parser."""
    out, cur = {}, None
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip() if '"' not in raw else raw.strip()
        if not line or line.startswith("#"):
            continue
        m = re.fullmatch(r"\[([A-Za-z0-9_.-]+)\]", line)
        if m:
            cur = out
            for part in m.group(1).split("."):
                cur = cur.setdefault(part, {})
            continue
        m = re.fullmatch(r'([A-Za-z0-9_-]+)\s*=\s*(.+?)\s*(#.*)?', line)
        if not m or cur is None:
            continue
        k, v = m.group(1), m.group(2).strip()
        if v.startswith('"'):
            v = v[1:v.index('"', 1)]
            for esc, ch in (("\\n", "\n"), ("\\t", "\t"), ('\\"', '"'), ("\\\\", "\\")):
                v = v.replace(esc, ch)
        elif v.startswith("'"):
            v = v[1:v.index("'", 1)]
        elif v.startswith("["):
            v = re.findall(r'"([^"]*)"', v)
        elif v in ("true", "false"):
            v = v == "true"
        else:
            try:
                v = int(v)
            except ValueError:
                pass
        cur[k] = v
    return out


@lru_cache(maxsize=None)
def load_config(root=None):
    """Return the parsed data-registry.toml as a dict ({} if absent)."""
    root = Path(root) if root is not None else project_root()
    p = root / MARKER
    if not p.is_file():
        return {}
    text = p.read_text(encoding="utf-8")
    try:
        import tomllib  # Python 3.11+
        return tomllib.loads(text)
    except ModuleNotFoundError:
        try:
            import tomli as tomllib  # optional backport
            return tomllib.loads(text)
        except ModuleNotFoundError:
            return _parse_toml_subset(text)


def _layout(root, key):
    lay = load_config(str(root)).get("layout", {})
    return lay.get(key, DEFAULT_LAYOUT.get(key, key))


def _release_sub(root, key):
    rel_ = load_config(str(root)).get("layout", {}).get("release", {})
    return rel_.get(key, DEFAULT_RELEASE[key])


def project_prefix(root=None):
    """The project's scope prefix (data-registry.toml [project] prefix)."""
    root = Path(root) if root is not None else project_root()
    return load_config(str(root)).get("project", {}).get("prefix", "")


def project_vocab_prefix(root=None):
    """Filename prefix of project-owned vocabularies: '{prefix}--vocab--'."""
    p = project_prefix(root)
    return f"{p}--vocab--" if p else ""


# ---------------------------------------------------------------------------
# root discovery and path recording
# ---------------------------------------------------------------------------
def project_root(start=None) -> Path:
    p = Path(start or Path.cwd()).resolve()
    for cand in (p, *p.parents):
        if (cand / MARKER).is_file():
            return cand
    raise RegistryPathError(
        f"No {MARKER} found in {p} or any parent directory. Run from inside a "
        f"registry project, or create {MARKER} at the project root.")


def rel(path, root=None) -> str:
    """Record-ready path: relative to the project root, POSIX separators."""
    root = Path(root) if root is not None else project_root()
    resolved = Path(path).resolve()
    try:
        return resolved.relative_to(Path(root).resolve()).as_posix()
    except ValueError:
        raise RegistryPathError(f"Path is outside the project root and cannot be recorded:\n"
                                f"  path: {resolved}\n  root: {root}") from None


def rel_to(path, base) -> str:
    resolved, base = Path(path).resolve(), Path(base).resolve()
    try:
        return resolved.relative_to(base).as_posix()
    except ValueError:
        raise RegistryPathError(f"{resolved} is not inside {base}") from None


def absolute(recorded_path, root=None) -> Path:
    root = Path(root) if root is not None else project_root()
    return (Path(root) / recorded_path).resolve()


# ---------------------------------------------------------------------------
# conventional locations
# ---------------------------------------------------------------------------
def _root(root):
    return Path(root) if root is not None else project_root()


def layout_dir(name, root=None) -> Path:
    """Any [layout] directory by key, e.g. layout_dir('schema')."""
    r = _root(root)
    return r / _layout(r, name)


def registry_dir(root=None) -> Path:
    return layout_dir("registry", root)


def vocab_dir(root=None) -> Path:
    return layout_dir("vocab", root)


def data_dir(root=None) -> Path:
    return layout_dir("data", root)


def registry_path(name, root=None) -> Path:
    """registry_path('packages') -> <registry>/registry--packages.csv"""
    return registry_dir(root) / f"registry--{name}.csv"


def dictionary_path(root=None) -> Path:
    """The lab registry dictionary."""
    return registry_path("dictionary", root)


def project_dictionary_path(root=None):
    """The project dictionary named in [registry] project_dictionary, or None."""
    r = _root(root)
    name = load_config(str(r)).get("registry", {}).get("project_dictionary", "")
    return (registry_dir(r) / name) if name else None


def vocab_path(name, root=None, owner="lab") -> Path:
    """vocab_path('release-status') -> <vocab>/vocab--release-status.csv;
    owner='project' uses the project prefix."""
    prefix = LAB_VOCAB_PREFIX if owner == "lab" else project_vocab_prefix(root)
    return vocab_dir(root) / f"{prefix}{name}.csv"


def vocab_iid(path, root=None) -> str:
    """Filename stem without its owner prefix: vocab--content-domains.csv ->
    'content-domains'. This is the {vocab_iid} part of every concept_iid."""
    stem = Path(path).stem
    for prefix in sorted(filter(None, (project_vocab_prefix(root), LAB_VOCAB_PREFIX)), key=len, reverse=True):
        if stem.startswith(prefix):
            return stem[len(prefix):]
    return stem


def dataset_dir(ds_iid, root=None) -> Path:
    return data_dir(root) / ds_iid


def release_dir(ds_iid, release_slug, root=None) -> Path:
    return dataset_dir(ds_iid, root) / release_slug


def raw_dir(ds_iid, release_slug, root=None) -> Path:
    r = _root(root)
    return release_dir(ds_iid, release_slug, r) / _release_sub(r, "raw")


def extracted_dir(ds_iid, release_slug, root=None) -> Path:
    r = _root(root)
    return release_dir(ds_iid, release_slug, r) / _release_sub(r, "extracted")


def reference_dir(ds_iid, release_slug, root=None) -> Path:
    r = _root(root)
    return release_dir(ds_iid, release_slug, r) / _release_sub(r, "reference")


def manifest_path(ds_iid, release_slug, root=None) -> Path:
    """Derivable from ds_iid + release_slug, so a recorded file_manifest_path
    can be validated against it rather than trusted."""
    return release_dir(ds_iid, release_slug, root) / f"{release_slug}{MANIFEST_SUFFIX}"


def curation_path(ds_iid, release_slug, artifact, root=None) -> Path:
    """curation_path(ds, slug, 'annotations') -> data/<ds>/<slug>/<ds>--annotations.csv"""
    return release_dir(ds_iid, release_slug, root) / f"{ds_iid}--{artifact}.csv"


# ---------------------------------------------------------------------------
def parse_release_slug(release_slug):
    """Split '<ds_iid>--ing<YYYYMMDD>--r<NNN>' -> (ds_iid, 'YYYY-MM-DD', rev)."""
    parts = release_slug.split("--")
    if len(parts) < 3:
        raise RegistryPathError(f"Malformed release_slug: {release_slug!r}")
    rev_part, ing_part, ds_iid = parts[-1], parts[-2], "--".join(parts[:-2])
    if not re.fullmatch(r"ing\d{8}", ing_part):
        raise RegistryPathError(f"Malformed ingest segment in {release_slug!r}")
    if not re.fullmatch(r"r\d{3}", rev_part):
        raise RegistryPathError(f"Malformed revision segment in {release_slug!r}")
    d = ing_part[3:]
    return ds_iid, f"{d[0:4]}-{d[4:6]}-{d[6:8]}", int(rev_part[1:])


def main():
    ap = argparse.ArgumentParser(description="Resolve and print registry project paths.")
    ap.add_argument("--ds-iid")
    ap.add_argument("--release-slug")
    a = ap.parse_args()
    try:
        root = project_root()
    except RegistryPathError as e:
        sys.exit(f"ERROR: {e}")
    cfg = load_config(str(root))
    reg = cfg.get("registry", {})
    print(f"project root     : {root}")
    print(f"project          : {cfg.get('project', {}).get('name', '(unset)')} "
          f"(prefix {project_prefix(root) or '(unset)'})")
    print(f"registry standard: {reg.get('standard', '(unset)')} {reg.get('standard_version', '')}")
    print(f"registry         : {rel(registry_dir(root), root)}")
    print(f"vocab            : {rel(vocab_dir(root), root)}")
    print(f"data             : {rel(data_dir(root), root)}")
    pd = project_dictionary_path(root)
    print(f"project dict.    : {rel(pd, root) if pd else '(none)'}")
    if a.ds_iid and a.release_slug:
        ds, ing, rev = parse_release_slug(a.release_slug)
        if ds != a.ds_iid:
            print(f"# warning: slug encodes ds_iid {ds!r}, not {a.ds_iid!r}", file=sys.stderr)
        print(f"\nrelease          : {a.release_slug}  (ingest {ing}, r{rev:03d})")
        print(f"  raw            : {rel(raw_dir(a.ds_iid, a.release_slug, root), root)}")
        print(f"  extracted      : {rel(extracted_dir(a.ds_iid, a.release_slug, root), root)}")
        print(f"  manifest       : {rel(manifest_path(a.ds_iid, a.release_slug, root), root)}")


if __name__ == "__main__":
    main()
