#!/usr/bin/env python3
"""Compare all six existing skin payloads in both modes against the base branch."""

import argparse
import io
import json
import subprocess
import sys
import tarfile
from pathlib import Path

from check_gloss_regression import tree, REPO


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--ref", default="origin/main")
    args = parser.parse_args()
    out = args.output.resolve()
    assert out != REPO and REPO not in out.parents, "output outside repository"
    out.mkdir(parents=True, exist_ok=False)
    data = subprocess.check_output(["git", "archive", args.ref], cwd=REPO)
    baseline = out / "main"
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        archive.extractall(baseline, filter="data")
    results = []
    skins = [("color-rime", "color-rime", []), ("color-box", "color-box", []),
             ("color-glass-tinted", "color-glass", ["--profile", "tinted"]),
             ("color-glass-neutral", "color-glass", ["--profile", "neutral"]),
             ("color-liquid", "color-liquid", []), ("color-gloss", "color-gloss", [])]
    for name, component, extra in skins:
        for mode in ("source", "prerendered"):
            paths = []
            for label, repo in (("main", baseline), ("branch", REPO)):
                dest = out / (label + "-" + name + "-" + mode) / name
                subprocess.run([sys.executable, str(repo / "Skin_Keyboard/万象-元书" / component / "assemble.py"),
                                str(dest), "--version", "regression", "--mode", mode] + extra, check=True)
                paths.append(dest)
            before, after = map(tree, paths)
            assert before == after, name + ": payload bytes changed"
            results.append({"skin": name, "mode": mode, "files": len(before), "byte_differences": 0})
            print(json.dumps(results[-1]), flush=True)
    (out / "regression.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
