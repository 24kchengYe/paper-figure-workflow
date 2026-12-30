"""Initialize an empty, portable field library without changing any user configuration."""
from __future__ import annotations

import argparse
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3

if __package__:
    from . import domain_catalog as domain
    from . import domain_update as update
    from . import figure_library as lib
else:
    import domain_catalog as domain
    import domain_update as update
    import figure_library as lib


def check_policy(path):
    rules = json.loads(lib.load(path))
    keys = ("excluded_roots", "blocked_sha256", "blocked_titles", "blocked_sources")
    if not isinstance(rules, dict) or not all(
            isinstance(rules.get(k), list) and all(isinstance(x, str) and x.strip() for x in rules[k])
            for k in keys):
        raise ValueError("Supply nonempty string values in each of the four policy arrays")
    if not all(Path(p).is_absolute() for p in rules["excluded_roots"]):
        raise ValueError("Use absolute paths for excluded_roots")
    if not all(re.fullmatch("[a-f0-9]{64}", sha) for sha in rules["blocked_sha256"]):
        raise ValueError("Use lowercase SHA-256 values")
    if not all(lib.normalized(t) == t for t in rules["blocked_titles"]):
        raise ValueError("Normalize blocked_titles before creating the library")


def exclusive(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)


def start(folder):
    path = folder.expanduser()
    if not path.is_absolute() or path.is_symlink():
        raise ValueError("Choose a new absolute local library directory")
    root = path.resolve()
    if root.exists() and (not root.is_dir() or any(p.name != "policy.json" for p in root.iterdir())):
        raise ValueError("Use an empty directory. Only an existing policy.json is permitted.")
    policy = root / "policy.json"
    if policy.is_symlink() or (policy.exists() and not policy.is_file()):
        raise ValueError("Expected a regular policy file")
    if policy.exists():
        check_policy(policy)
    resources = Path(__file__).resolve().parents[1] / "references"
    shell = (resources / "field-library.html").read_bytes()
    if b"runs/domain_v5/catalog.js" not in shell or not (resources / "library.html").is_file():
        raise ValueError("Missing bundled library templates")
    # Reserve this path before creating SQLite. A second initializer cannot win this race.
    index = root / domain.INDEX
    index.parent.mkdir(parents=True, exist_ok=False)
    lib.start(root)
    with closing(lib.connect(root)) as db:
        rules = lib.policy(root, db)
        catalog = lib.stamp(lib.catalog(root, db))
    summary = dict(snapshot="", policy=lib.stamp(rules), release=domain.VERSION, fields=[], merge={})
    data = dict(summary=summary, groups={}, defs={}, docs=[], pics=[], objects=[])
    update.recount(data, {})
    raw = update.encode(data)
    js = b"window.LIB=" + raw + b";\n"
    proof = dict(policy=summary["policy"], catalog=catalog, source=domain.INDEX.as_posix(),
                 index_sha256=lib.digest(raw), browser_sha256=lib.digest(js))
    exclusive(index, raw)
    exclusive(index.with_name("summary.json"), update.encode(summary))
    exclusive(index.with_name("catalog.js"), js)
    exclusive(root / domain.BINDING, update.encode(proof))
    exclusive(root / "library.html", shell)
    shared = {}
    lib.export(root, [], staged=shared)
    for name, content in shared.items():
        exclusive(root / name, content)
    # The old links follow the directly exported shared pages after each subsequent add.
    for alias, target in (("index.html", "approved-references.html"), ("assets.html", "approved-assets.html")):
        html = (f'<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0;url={target}">'
                f'<a href="{target}">Open shared library</a>')
        exclusive(root / alias, html.encode())
    release = domain.load(root, lib)
    return dict(root=str(root), html=str(root / "library.html"), local=release.status(),
                configuration_changed=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="Absolute path to an empty library directory")
    try:
        print(lib.encode(start(parser.parse_args().root)))
    except (OSError, TypeError, ValueError, KeyError, sqlite3.Error) as exc:
        parser.error(str(exc))
