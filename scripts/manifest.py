#!/usr/bin/env python3
"""
manifest.py - generate the integrity fields for a registry release.

Point it at a release and it produces, for the `packages` table:
  - file_manifest_path : path to the manifest, RELATIVE TO THE PROJECT ROOT
  - manifest_sha256    : SHA-256 of that manifest file
  - file_count         : number of files included
  - total_bytes        : sum of included file sizes

No third-party dependencies; pure standard library. Python 3.8+.

The manifest is written in the standard `sha256sum` checkfile format
("<hex>  <relative/posix/path>", sorted by path), so it is:
  - deterministic    -- identical data -> identical manifest -> identical hash
  - verifiable later -- with --check, or with sha256sum / shasum -c

Paths resolve through registry_paths.py, so the script runs from any working
directory inside the project, and file_manifest_path is emitted RELATIVE to
the project root (absolute paths break the moment a project is moved or
cloned). --check verifies a frozen release against its manifest without
depending on which coreutils are installed.

Usage
-----
  # conventional: paths derived from the registry identifiers
  python scripts/manifest.py --ds-iid my-dataset \
      --release-slug my-dataset--ing20250101--r001

  # explicit directory (still records a project-relative manifest path)
  python scripts/manifest.py path/to/release/raw --slug my-dataset--ing20250101--r001

  # verify a frozen release later
  python scripts/manifest.py --ds-iid my-dataset \
      --release-slug my-dataset--ing20250101--r001 --check

  # JSON output, ready to paste or pipe
  python scripts/manifest.py --ds-iid ... --release-slug ... --json
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from registry_paths import (  # noqa: E402
    RegistryPathError,
    project_root,
    rel,
    raw_dir,
    release_dir,
    manifest_path as conventional_manifest_path,
    parse_release_slug,
)

DEFAULT_EXCLUDES = [".DS_Store", "Thumbs.db", "desktop.ini", "*.tmp"]
EXCLUDE_DIR_NAMES = {"__MACOSX"}
CHUNK = 1 << 20  # 1 MiB streaming reads, so large rasters/gdb files are fine


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(CHUNK), b""):
            h.update(block)
    return h.hexdigest()


def is_excluded(name: str, patterns) -> bool:
    return any(fnmatch.fnmatch(name, pat) for pat in patterns)


def iter_files(root: Path, patterns, skip_path):
    """Yield (abs_path, posix_relative_path) for each regular file to include.

    Skips excluded names, excluded directory trees, symlinks, and the manifest
    itself if it happens to sit inside the hashed tree.
    """
    skipped_symlinks = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = [
            d for d in dirnames
            if d not in EXCLUDE_DIR_NAMES and not is_excluded(d, patterns)
        ]
        for fname in filenames:
            if is_excluded(fname, patterns):
                continue
            abs_path = Path(dirpath) / fname
            if abs_path.is_symlink():
                skipped_symlinks.append(abs_path)
                continue
            if skip_path is not None and abs_path.resolve() == skip_path:
                continue
            yield abs_path, abs_path.relative_to(root).as_posix()
    for s in skipped_symlinks:
        print(f"# warning: skipped symlink {s}", file=sys.stderr)


def build_manifest(root: Path, patterns, skip_path):
    entries = []
    total_bytes = 0
    for abs_path, relpath in iter_files(root, patterns, skip_path):
        size = abs_path.stat().st_size
        entries.append((relpath, size, sha256_file(abs_path)))
        total_bytes += size
    entries.sort(key=lambda e: e[0])  # deterministic ordering -> stable hash
    return entries, len(entries), total_bytes


def manifest_body(entries) -> bytes:
    """sha256sum checkfile format. Binary + '\\n' for cross-OS determinism."""
    return "".join(f"{d}  {r}\n" for r, _s, d in entries).encode("utf-8")


def do_check(package_root: Path, mpath: Path, patterns) -> int:
    """Verify the package against an existing manifest. Returns an exit code."""
    if not mpath.is_file():
        print(f"ERROR: no manifest at {mpath}", file=sys.stderr)
        return 2

    recorded = {}
    with open(mpath, "r", encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if not line:
                continue
            digest, _, relpath = line.partition("  ")
            recorded[relpath] = digest

    entries, _count, _bytes = build_manifest(package_root, patterns, mpath.resolve())
    current = {r: d for r, _s, d in entries}

    missing = sorted(set(recorded) - set(current))
    added = sorted(set(current) - set(recorded))
    changed = sorted(r for r in set(recorded) & set(current)
                     if recorded[r] != current[r])

    for r in missing:
        print(f"MISSING  {r}")
    for r in added:
        print(f"ADDED    {r}")
    for r in changed:
        print(f"CHANGED  {r}")

    ok = not (missing or added or changed)
    print(f"\n{len(recorded)} files in manifest, "
          f"{len(missing)} missing, {len(added)} added, {len(changed)} changed")
    print("OK: package matches its manifest." if ok
          else "FAILED: package does not match its manifest.")
    return 0 if ok else 1


def main():
    p = argparse.ArgumentParser(
        description="Generate or verify registry release integrity fields.")

    p.add_argument("package_dir", nargs="?",
                   help="directory to hash. Omit when using --ds-iid/--release-slug, "
                        "which derives it as data/<ds_iid>/<slug>/raw.")
    p.add_argument("--ds-iid", help="dataset handle from registry--packages.csv")
    p.add_argument("--release-slug", help="release slug from registry--packages.csv")
    p.add_argument("--slug", help="manifest filename stem when not using "
                                  "--release-slug (default: package dir name)")
    p.add_argument("--out-dir",
                   help="where to write the manifest. Default: the release "
                        "directory when identifiers are given, else the parent "
                        "of the hashed directory. Must sit outside the hashed tree.")
    p.add_argument("--scope", choices=["raw", "release"], default="raw",
                   help="with --ds-iid/--release-slug: hash raw/ only (default) "
                        "or the whole release directory.")
    p.add_argument("--exclude", action="append", default=[],
                   help=f"extra glob to skip (repeatable). Added to {DEFAULT_EXCLUDES}")
    p.add_argument("--include-all", action="store_true",
                   help="disable the default OS-cruft excludes")
    p.add_argument("--check", action="store_true",
                   help="verify the package against its existing manifest and exit")
    p.add_argument("--json", action="store_true", help="emit the four fields as JSON")
    p.add_argument("--no-write", action="store_true",
                   help="compute the same fingerprint without writing a manifest")
    args = p.parse_args()

    try:
        root = project_root()
    except RegistryPathError as e:
        sys.exit(f"ERROR: {e}")

    # ---- resolve what we are hashing and where the manifest goes ----
    if args.ds_iid and args.release_slug:
        try:
            slug_ds, _ing, _rev = parse_release_slug(args.release_slug)
        except RegistryPathError as e:
            sys.exit(f"ERROR: {e}")
        if slug_ds != args.ds_iid:
            print(f"# warning: --release-slug encodes ds_iid {slug_ds!r}, "
                  f"but --ds-iid is {args.ds_iid!r}", file=sys.stderr)

        package_root = (raw_dir(args.ds_iid, args.release_slug, root)
                        if args.scope == "raw"
                        else release_dir(args.ds_iid, args.release_slug, root))
        default_manifest = conventional_manifest_path(
            args.ds_iid, args.release_slug, root)
        slug = args.slug or args.release_slug
    elif args.package_dir:
        package_root = Path(args.package_dir).expanduser().resolve()
        # data/<ds>/<slug>/raw -> the manifest is named for the release, beside raw/
        slug = args.slug or (package_root.parent.name if package_root.name == "raw" else package_root.name)
        default_manifest = package_root.parent / f"{slug}.sha256"
    else:
        sys.exit("ERROR: give either a package_dir, or --ds-iid with --release-slug.")

    if not package_root.is_dir():
        sys.exit(f"ERROR: {package_root} is not a directory")

    if args.out_dir:
        mpath = (Path(args.out_dir).expanduser().resolve() / f"{slug}.sha256")
    else:
        mpath = default_manifest.resolve()

    if args.no_write:
        mpath_effective = None
    else:
        mpath.parent.mkdir(parents=True, exist_ok=True)
        mpath_effective = mpath
        try:
            mpath.resolve().relative_to(package_root)
            print(f"# warning: manifest sits inside the hashed tree and will be "
                  f"excluded from its own hash: {mpath}", file=sys.stderr)
        except ValueError:
            pass  # normal: manifest is outside the hashed directory

    patterns = list(args.exclude) + ([] if args.include_all else DEFAULT_EXCLUDES)

    # ---- verify mode ----
    if args.check:
        sys.exit(do_check(package_root, mpath, patterns))

    # ---- build ----
    entries, file_count, total_bytes = build_manifest(
        package_root, patterns, mpath.resolve() if mpath_effective else None)

    if file_count == 0:
        print(f"# warning: no files found under {package_root}", file=sys.stderr)

    body = manifest_body(entries)
    digest = hashlib.sha256(body).hexdigest()

    if mpath_effective is not None:
        with open(mpath_effective, "wb") as f:
            f.write(body)

    fields = {
        "file_manifest_path": "" if mpath_effective is None else rel(mpath_effective, root),
        "manifest_sha256": digest,
        "file_count": file_count,
        "total_bytes": total_bytes,
    }

    if args.json:
        print(json.dumps(fields, indent=2))
        return

    print(f"# project root : {root}")
    print(f"# hashed       : {rel(package_root, root)}")
    print(f"# scope        : {args.scope if (args.ds_iid and args.release_slug) else 'explicit dir'}")
    print()
    print("# paste these into the registry--packages.csv row")
    print(f"file_manifest_path : {fields['file_manifest_path']}"
          + ("   # (not written; --no-write)" if mpath_effective is None else ""))
    print(f"manifest_sha256    : {fields['manifest_sha256']}")
    print(f"file_count         : {fields['file_count']}")
    print(f"total_bytes        : {fields['total_bytes']}")

    if mpath_effective is not None and args.ds_iid and args.release_slug:
        print()
        print("# verify later with:")
        print(f"#   python {rel(Path(__file__), root)} --ds-iid {args.ds_iid} "
              f"--release-slug {args.release_slug} --check")


if __name__ == "__main__":
    main()
