#!/usr/bin/env python3
"""Assemble the release zip from build artifacts.

Expected layout of --staging:
  runtime/                 extracted native ARM64 JRE (from build-runtime.yml)
  lwjgl/*.jar              combined natives jars (from build-lwjgl.yml)

Usage:
  python scripts/assemble_release.py --version v1.0.0 --staging staging --out dist
"""

import argparse
import os
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import common  # noqa: E402

INCLUDE_DIRS = ["manifests", "config", "docs", "lwjgl", "scripts"]
INCLUDE_FILES = ["README.md", "LICENSE", "VERSION"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True)
    parser.add_argument("--staging", default="staging")
    parser.add_argument("--out", default="dist")
    args = parser.parse_args()

    os.makedirs(args.out, exist_ok=True)
    out_path = os.path.join(args.out, "mc-legacy-win-arm64-%s.zip" % args.version)

    runtime_src = os.path.join(args.staging, "runtime")
    lwjgl_src = os.path.join(args.staging, "lwjgl")
    if not os.path.isdir(runtime_src):
        common.fail("Missing staged runtime: " + runtime_src)
    if not os.path.isdir(lwjgl_src) or not os.listdir(lwjgl_src):
        common.fail("Missing staged lwjgl jars: " + lwjgl_src)

    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for base, _dirs, files in os.walk(runtime_src):
            for name in sorted(files):
                full = os.path.join(base, name)
                arc = os.path.join("runtime", os.path.relpath(full, runtime_src))
                z.write(full, arc.replace(os.sep, "/"))
        for name in sorted(os.listdir(lwjgl_src)):
            if name.endswith(".jar"):
                z.write(os.path.join(lwjgl_src, name), "lwjgl/" + name)
        for d in INCLUDE_DIRS:
            if d == "lwjgl":
                continue
            src = common.repo_path(d)
            if not os.path.isdir(src):
                continue
            for base, _dirs, files in os.walk(src):
                for name in sorted(files):
                    if name.endswith(".pyc") or "__pycache__" in base:
                        continue
                    full = os.path.join(base, name)
                    arc = os.path.relpath(full, common.ROOT).replace(os.sep, "/")
                    z.write(full, arc)
        for f in INCLUDE_FILES:
            src = common.repo_path(f)
            if os.path.isfile(src):
                z.write(src, f)
        z.writestr("RELEASE", "tag=%s\n" % args.version)

    print(
        "%s (%d bytes, sha256 %s)"
        % (out_path, os.path.getsize(out_path), common.sha256_file(out_path))
    )


if __name__ == "__main__":
    main()
