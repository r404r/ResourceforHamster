#!/usr/bin/env python3
"""Assemble all existing skins before color-gloss on main and this tree; compare every byte."""

import argparse
import io
import json
import subprocess
import sys
import tarfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def tree(path):
    return {
        p.relative_to(path).as_posix(): p.read_bytes()
        for p in path.rglob("*")
        if p.is_file()
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--ref", default="origin/main")
    args = parser.parse_args()
    out = args.output.resolve()
    if out == REPO or REPO in out.parents:
        parser.error("output outside repository")
    out.mkdir(parents=True, exist_ok=False)
    baseline = out / "main"
    data = subprocess.check_output(["git", "archive", args.ref], cwd=REPO)
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        archive.extractall(baseline, filter="data")
    results = []
    for name, component, extra in [
        ("color-rime", "color-rime", []),
        ("color-box", "color-box", []),
        ("color-glass-tinted", "color-glass", ["--profile", "tinted"]),
        ("color-glass-neutral", "color-glass", ["--profile", "neutral"]),
        ("color-liquid-a", "color-liquid", ["--profile", "a"]),
        ("color-liquid-c", "color-liquid", ["--profile", "c"]),
    ]:
        for mode in ("source", "prerendered"):
            paths = []
            for label, repo in [("main", baseline), ("branch", REPO)]:
                dest = out / (label + "-" + name + "-" + mode) / name
                script = repo / "Skin_Keyboard/万象-元书" / component / "assemble.py"
                subprocess.run(
                    [
                        sys.executable,
                        str(script),
                        str(dest),
                        "--version",
                        "regression",
                        "--mode",
                        mode,
                    ]
                    + extra,
                    check=True,
                )
                paths.append(dest)
            before, after = map(tree, paths)
            assert before.keys() == after.keys(), name + ": file set changed"
            diffs = [p for p in before if before[p] != after[p]]
            assert not diffs, name + ": changed bytes " + str(diffs)
            results.append(
                {
                    "skin": name,
                    "mode": mode,
                    "files": len(before),
                    "byte_differences": 0,
                }
            )
            print(json.dumps(results[-1]), flush=True)
    (out / "regression.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
