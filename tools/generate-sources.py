#!/usr/bin/env python3
"""Generate flatpak-builder sources for Sage's third-party ("upstream") files.

Sage pins every third-party package it may build in build/pkgs/<pkg>/:
  type               standard / optional / experimental
  package-version.txt
  checksums.ini      tarball (pattern), sha256, upstream_url (pattern);
                     several blocks for packages shipped as platform wheels

This script reads a Sage source tree (e.g. a git checkout of a release tag) and
writes a JSON list of `file` sources that places each standard package's file
into upstream/, which is where Sage's build looks first (SAGE_DISTFILES). With
it, the git-tag build runs without network access, like the release tarball.

Usage:
  tools/generate-sources.py SAGE_SOURCE_DIR [-o sage-upstream-sources.json]
      [--python 3.13] [--arch x86_64] [--tag 10.9]
"""
import argparse
import configparser
import json
import os
import re
import sys


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read().strip()


def parse_checksums(path):
    """Return a list of {tarball, sha256, upstream_url} blocks (in file order)."""
    blocks, cur = [], {}
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = (s.strip() for s in line.split("=", 1))
        if key == "tarball" and cur:
            blocks.append(cur)
            cur = {}
        cur[key] = val
    if cur:
        blocks.append(cur)
    return blocks


def substitute(pattern, version):
    """Sage's VERSION / VERSION_MAJOR / ... substitution (also ${...} forms)."""
    parts = version.split(".")
    values = {
        "VERSION_MAJOR": parts[0] if len(parts) > 0 else "",
        "VERSION_MINOR": parts[1] if len(parts) > 1 else "",
        "VERSION_MICRO": parts[2] if len(parts) > 2 else "",
        "VERSION": version,
    }
    for var in ("VERSION_MAJOR", "VERSION_MINOR", "VERSION_MICRO", "VERSION"):
        pattern = pattern.replace("${" + var + "}", values[var]).replace(var, values[var])
    return pattern


def dependencies(pkg_dir):
    """Package names on the first line of build/pkgs/<pkg>/dependencies."""
    path = os.path.join(pkg_dir, "dependencies")
    if not os.path.isfile(path):
        return []
    first = open(path, encoding="utf-8").readline()
    return [t for t in first.replace("|", " ").split() if not t.startswith("$")]


def wheel_rank(name, py, arch):
    """Lower is better; None if the file cannot be used on this platform."""
    if not name.endswith(".whl"):
        return 50  # sdist: works anywhere, but may need extra build tools (e.g. Rust)
    tags = name[:-4].split("-")[-3:]  # python tag, abi tag, platform tag
    pytag, abitag, plattag = tags
    cp = "cp" + py.replace(".", "")
    if plattag == "any":
        return 30 if pytag.startswith("py3") or pytag == cp else None
    if "manylinux" not in plattag or arch not in plattag:
        return None
    if pytag == cp and abitag == cp:
        return 10
    if abitag == "abi3" and pytag.startswith("cp3") and int(pytag[3:]) <= int(py.split(".")[1]):
        return 20
    return None


def pick(blocks, py, arch):
    if len(blocks) == 1:
        return blocks[0]
    ranked = [(wheel_rank(b["tarball"], py, arch), i, b) for i, b in enumerate(blocks)]
    ranked = [r for r in ranked if r[0] is not None]
    if not ranked:
        return None
    return min(ranked)[2]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sage_root")
    ap.add_argument("-o", "--output", default="sage-upstream-sources.json")
    ap.add_argument("--python", default="3.13", help="Python version of the flatpak runtime")
    ap.add_argument("--arch", default="x86_64")
    ap.add_argument("--tag", help="Sage release tag, for the GitHub release mirror URL "
                    "(default: VERSION.txt)")
    ap.add_argument("--types", default="standard", help="comma-separated package types")
    args = ap.parse_args()

    pkgs_dir = os.path.join(args.sage_root, "build", "pkgs")
    tag = args.tag or read(os.path.join(args.sage_root, "VERSION.txt")).split()[-1]
    # Fallbacks: Sage's mirror network (layout spkg/upstream/<pkg>/<file>) and,
    # last, the assets of the GitHub release (which do not contain every file).
    sage_mirrors = ["https://mirrors.mit.edu/sage", "https://mirror.koddos.net/sagemath",
                    "https://www-ftp.lip6.fr/pub/math/sagemath"]
    gh_release = f"https://github.com/sagemath/sage/releases/download/{tag}/"
    types = set(args.types.split(","))

    # Packages of the requested types, plus everything they depend on (a standard
    # package may depend on an optional one, e.g. rpy2 -> rpy2_rinterface).
    wanted = {p for p in os.listdir(pkgs_dir)
              if os.path.isfile(os.path.join(pkgs_dir, p, "type"))
              and read(os.path.join(pkgs_dir, p, "type")) in types}
    todo = list(wanted)
    while todo:
        for dep in dependencies(os.path.join(pkgs_dir, todo.pop())):
            if dep not in wanted and os.path.isdir(os.path.join(pkgs_dir, dep)):
                wanted.add(dep)
                todo.append(dep)

    sources, problems, seen = [], [], set()
    for pkg in sorted(wanted):
        d = os.path.join(pkgs_dir, pkg)
        cfile = os.path.join(d, "checksums.ini")
        if not os.path.isfile(cfile):
            continue  # script package or built from Sage's own tree
        version = re.sub(r"\.p\d+$", "", read(os.path.join(d, "package-version.txt")))
        block = pick(parse_checksums(cfile), args.python, args.arch)
        if block is None:
            problems.append(f"{pkg}: no file usable for Python {args.python} on {args.arch}")
            continue
        name = substitute(block["tarball"], version)
        if "sha256" not in block:
            problems.append(f"{pkg}: no sha256 for {name}")
            continue
        if name in seen:
            continue  # shared by several packages (e.g. gcc/gfortran)
        seen.add(name)
        url = substitute(block["upstream_url"], version) if block.get("upstream_url") else None
        urls = ([url] if url else []) + [f"{m}/spkg/upstream/{pkg}/{name}" for m in sage_mirrors]
        urls.append(gh_release + name)
        src = {"type": "file", "url": urls[0], "mirror-urls": urls[1:],
               "dest": "upstream", "dest-filename": name, "sha256": block["sha256"]}
        sources.append(src)

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(sources, f, indent=2)
        f.write("\n")
    print(f"wrote {len(sources)} sources to {args.output}", file=sys.stderr)
    for p in problems:
        print("WARNING:", p, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
