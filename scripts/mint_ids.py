#!/usr/bin/env python3
"""
mint_ids.py - identifier minting for the lab data registry.

Pure standard library. Python 3.8+.

Identity model (see registry/registry--dictionary.csv):
  dataset_id    UUIDv4  opaque concept ID; minted ONCE per dataset, copied onto
                        every release row of that dataset.
  ds_iid        slug    immutable, globally unique, never reused.
  release_id    UUIDv7  one per acquired release. The 48-bit timestamp is the
                        INGEST DATE at 00:00 UTC, and the 12-bit rand_a field
                        carries the revision number (RFC 9562 sec. 6.2 permits a
                        counter there), so release_ids sort by ingest date and,
                        within one day, by revision.
  release_slug          {ds_iid}--ing{YYYYMMDD}--r{NNN}
  party_id      UUIDv4  one per person or organization, lab-wide.
  party_iid     slug    immutable, used in every reference to the party.

Every command that mints a registry identity checks the registry first and
refuses to mint a duplicate.

Usage
-----
  python scripts/mint_ids.py concept my-dataset          # alias: dataset
  python scripts/mint_ids.py release my-dataset <dataset_id> --ingest 2025-01-01 --rev 1
  python scripts/mint_ids.py party jdoe
  python scripts/mint_ids.py uuid4                 # e.g. a role_assignment_id
  python scripts/mint_ids.py uuid7 --at 2025-12-31
  python scripts/mint_ids.py validate-iid my-dataset
"""
from __future__ import annotations

import argparse
import csv
import os
import re
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from registry_paths import RegistryPathError, project_root, registry_path  # noqa: E402

IID_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


def _midnight_utc_ms(date_str: str) -> int:
    d = datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    return int(d.timestamp() * 1000)


def uuid7(unix_ms: int | None = None, counter: int | None = None) -> uuid.UUID:
    """RFC 9562 UUIDv7. `counter` (0..4095), if given, fills rand_a so that
    UUIDs sharing a timestamp sort by it."""
    if unix_ms is None:
        unix_ms = int(time.time() * 1000)
    unix_ms &= (1 << 48) - 1
    rand = int.from_bytes(os.urandom(10), "big")
    rand_a = (counter & 0x0FFF) if counter is not None else (rand >> 64) & 0x0FFF
    rand_b = rand & ((1 << 62) - 1)
    return uuid.UUID(int=(unix_ms << 80) | (0x7 << 76) | (rand_a << 64) | (0b10 << 62) | rand_b)


def v7_timestamp(u: uuid.UUID) -> datetime:
    return datetime.fromtimestamp((u.int >> 80) / 1000, tz=timezone.utc)


def _registry(name):
    try:
        p = registry_path(name, project_root())
    except RegistryPathError:
        return []
    if not p.is_file():
        return []
    with open(p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _check_iid(kind, iid):
    if not IID_RE.match(iid):
        sys.exit(f"ERROR: {kind} {iid!r} must be lowercase kebab-case: ^[a-z0-9]+(-[a-z0-9]+)*$")


def cmd_concept(a):
    _check_iid("ds_iid", a.ds_iid)
    hits = [r for r in _registry("packages") if r.get("ds_iid") == a.ds_iid]
    if hits:
        sys.exit(f"ERROR: ds_iid {a.ds_iid!r} already exists in registry--packages.csv "
                 f"with dataset_id {hits[0].get('dataset_id')}. Mint a release instead.")
    print("# New dataset concept: record once, then copy onto every release row")
    print(f"dataset_id   : {uuid.uuid4()}")
    print(f"ds_iid       : {a.ds_iid}")


def cmd_release(a):
    _check_iid("ds_iid", a.ds_iid)
    try:
        ds = uuid.UUID(a.dataset_id)
    except ValueError:
        sys.exit(f"ERROR: dataset_id {a.dataset_id!r} is not a valid UUID")
    if ds.version != 4:
        print(f"# warning: dataset_id is UUIDv{ds.version}, expected v4", file=sys.stderr)
    if not 1 <= a.rev <= 999:
        sys.exit("ERROR: --rev must be 1..999")
    rows = _registry("packages")
    known = {r.get("dataset_id", "").lower() for r in rows if r.get("ds_iid") == a.ds_iid}
    if known and str(ds) not in known:
        sys.exit(f"ERROR: registry--packages.csv records ds_iid {a.ds_iid!r} with dataset_id "
                 f"{', '.join(sorted(known))}, not {ds}")
    ingest = a.ingest or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    slug = f"{a.ds_iid}--ing{ingest.replace('-', '')}--r{a.rev:03d}"
    if any(r.get("release_slug") == slug for r in rows):
        sys.exit(f"ERROR: release_slug {slug} already exists in registry--packages.csv")
    rid = uuid7(_midnight_utc_ms(ingest), counter=a.rev)
    print("# New release row: dataset_id and ds_iid are COPIED from the concept")
    print(f"dataset_id   : {ds}")
    print(f"ds_iid       : {a.ds_iid}")
    print(f"release_id   : {rid}")
    print(f"release_slug : {slug}")
    print(f"ingest_date  : {ingest}")
    print(f"# embedded: {v7_timestamp(rid).date()} 00:00 UTC, revision {a.rev}")


def cmd_party(a):
    _check_iid("party_iid", a.party_iid)
    if any(r.get("party_iid") == a.party_iid for r in _registry("parties")):
        sys.exit(f"ERROR: party_iid {a.party_iid!r} already exists in registry--parties.csv")
    print(f"party_id     : {uuid.uuid4()}")
    print(f"party_iid    : {a.party_iid}")


def main():
    p = argparse.ArgumentParser(description="Registry identifier minter")
    sub = p.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("concept", aliases=["dataset"], help="new dataset concept: dataset_id (v4) + ds_iid")
    c.add_argument("ds_iid")
    c.set_defaults(func=cmd_concept)

    r = sub.add_parser("release", help="new release: release_id (v7) + release_slug")
    r.add_argument("ds_iid")
    r.add_argument("dataset_id", help="the concept's existing UUIDv4 dataset_id")
    r.add_argument("--ingest", help="date the lab received the release, YYYY-MM-DD (default: today)")
    r.add_argument("--rev", type=int, default=1, help="release counter, e.g. 3 -> r003")
    r.set_defaults(func=cmd_release)

    q = sub.add_parser("party", help="new party: party_id (v4) + party_iid")
    q.add_argument("party_iid")
    q.set_defaults(func=cmd_party)

    u4 = sub.add_parser("uuid4", help="a bare UUIDv4 (e.g. role_assignment_id)")
    u4.set_defaults(func=lambda _a: print(uuid.uuid4()))

    u7 = sub.add_parser("uuid7", help="a bare UUIDv7, optionally for a date")
    u7.add_argument("--at", help="embed this date at 00:00 UTC (YYYY-MM-DD)")
    u7.set_defaults(func=lambda a: print(uuid7(_midnight_utc_ms(a.at) if a.at else None)))

    v = sub.add_parser("validate-iid", help="check a slug against the iid pattern")
    v.add_argument("iid")
    v.set_defaults(func=lambda a: (print("VALID" if IID_RE.match(a.iid) else "INVALID"),
                                   sys.exit(0 if IID_RE.match(a.iid) else 1)))

    a = p.parse_args()
    a.func(a)


if __name__ == "__main__":
    main()
