# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Checks, compares and publishes the catalog. Uses only Python's standard library, so the job that
holds the signing key runs no code from anywhere else.

    catalog.py check [--published catalog-v1.json]     every rule an entry must meet
    catalog.py matrix [--published catalog-v1.json]    the changed applications, as a test matrix
    catalog.py own-list <apps.json> [--for-every-ppm]  the entries as a user's own list
    catalog.py build <catalog.json> [--published ...]  the text to sign
    catalog.py envelope <catalog.json> <signature> <catalog-v1.json>  the file ppm downloads

`--published` names the file of the latest release. Without it everything counts as new.
"""

import argparse
import json
import re
import sys
import time
from pathlib import Path
from typing import Any

type Entry = dict[str, Any]
type Entries = dict[str, Entry]

APPS = Path(__file__).resolve().parent.parent / "apps"
FORMAT = 1
APP_ID = re.compile(r"[a-z0-9][a-z0-9._-]*")
# ppm finds an installed application by these two. One that changed them would vanish from every
# folder that has it.
FIXED_FIELDS = ("target_dir", "executable")
RUNNERS = {"x64": "windows-latest", "arm64": "windows-11-arm"}


def read_entries() -> Entries:
    return {path.stem: json.loads(path.read_text(encoding="utf-8")) for path in sorted(APPS.glob("*.json"))}


def read_published(path: Path | None) -> dict[str, Any]:
    if path is None:
        return {"published": 0, "apps": {}}
    return json.loads(json.loads(path.read_text(encoding="utf-8"))["catalog"])


def is_runtime(entry: Entry) -> bool:
    """Whether it is there for other applications to use, not to be opened. ppm finds one by its folder."""
    return "executable" not in entry


def problems(entries: Entries, published: Entries) -> list[str]:
    found: list[str] = []
    folders: dict[str, str] = {}
    for app_id, entry in entries.items():
        if not APP_ID.fullmatch(app_id):
            found.append(f"{app_id}: a file name may use only a-z, 0-9, '.', '_' and '-'")
        found += [
            f"{app_id}: depends on '{dependency}', which has no file"
            for dependency in entry.get("dependencies") or []
            if dependency not in entries
        ]
        folder = str(entry.get("target_dir", "")).lower()
        if folder in folders:
            found.append(f"{app_id}: uses the same target_dir as {folders[folder]}")
        folders[folder] = app_id
        found += [
            f"{app_id}: {name} may not change from '{published[app_id].get(name)}' to '{entry.get(name)}', "
            "because ppm would no longer find it where it is installed"
            for name in FIXED_FIELDS
            if app_id in published
            and entry.get(name) != published[app_id].get(name)
            and not (name == "executable" and is_runtime(entry))
        ]
    return found


def matrix(entries: Entries, published: Entries) -> dict[str, list[dict[str, str]]]:
    """Every application to run, on each architecture it supports: the changed ones, and those that
    need a changed one."""
    changed = {app_id for app_id, entry in entries.items() if entry != published.get(app_id)}
    return {
        "include": [
            {"app": app_id, "arch": arch, "runner": RUNNERS[arch]}
            for app_id, entry in entries.items()
            if not is_runtime(entry) and changed & {app_id, *(entry.get("dependencies") or [])}
            for arch in entry.get("supported_arch") or RUNNERS
        ]
    }


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def main() -> int:
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("check", "matrix", "build"):
        command = commands.add_parser(name)
        command.add_argument("--published", type=Path)
        if name == "build":
            command.add_argument("out", type=Path)
    own_list = commands.add_parser("own-list")
    own_list.add_argument("out", type=Path)
    own_list.add_argument("--for-every-ppm", action="store_true")
    envelope = commands.add_parser("envelope")
    for name in ("catalog", "signature", "out"):
        envelope.add_argument(name, type=Path)
    arguments = parser.parse_args()

    entries = read_entries()
    match arguments.command:
        case "check":
            found = problems(entries, read_published(arguments.published)["apps"])
            print("\n".join(found) or f"{len(entries)} entries are fine", file=sys.stdout)
            return 1 if found else 0
        case "matrix":
            print(json.dumps(matrix(entries, read_published(arguments.published)["apps"])))
        case "own-list":
            chosen = {
                app_id: entry
                for app_id, entry in entries.items()
                if not (arguments.for_every_ppm and "requires_ppm" in entry)
            }
            write(arguments.out, json.dumps({"apps": chosen}, indent=2, ensure_ascii=False) + "\n")
        case "build":
            published = read_published(arguments.published)
            if published["apps"] == entries:
                print("unchanged")
                return 0
            # ppm refuses a catalog older than the one it has, so the time must move forward.
            now = max(int(time.time()), published["published"] + 1)
            catalog = {"format": FORMAT, "published": now, "apps": entries}
            write(arguments.out, json.dumps(catalog, separators=(",", ":"), ensure_ascii=False))
            print(now)
        case "envelope":
            signed = {
                "catalog": arguments.catalog.read_bytes().decode(),
                "signature": arguments.signature.read_bytes().decode(),
            }
            write(arguments.out, json.dumps(signed, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
