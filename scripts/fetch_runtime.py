#!/usr/bin/env python3
"""Download, verify and extract the native Windows ARM64 Java runtime.

Steps:
  1. Read runtime/runtime.json (pinned URL, size, sha256).
  2. Download the Temurin JRE zip and check size + sha256.
  3. Check that java.exe and javaw.exe are ARM64 PE files (machine 0xaa64).
  4. Extract to <out-dir>/runtime and write runtime-manifest.json.
  5. Write the release zip <out-dir>/mc-legacy-win-arm64-runtime-<version>.zip.

Usage:
  python scripts/fetch_runtime.py --out-dir dist
"""

import argparse
import os
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import common  # noqa: E402


def safe_extract(z, dest):
    dest_abs = os.path.abspath(dest)
    for member in z.infolist():
        target = os.path.abspath(os.path.join(dest_abs, member.filename))
        if not target.startswith(dest_abs + os.sep) and target != dest_abs:
            raise RuntimeError("Unsafe path in archive: " + member.filename)
    z.extractall(dest_abs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", default="dist")
    parser.add_argument("--work-dir", default="work")
    args = parser.parse_args()

    spec = common.read_json(common.repo_path("runtime", "runtime.json"))
    os.makedirs(args.work_dir, exist_ok=True)
    os.makedirs(args.out_dir, exist_ok=True)
    zip_path = os.path.join(args.work_dir, spec["filename"])

    if os.path.exists(zip_path) and os.path.getsize(zip_path) == spec["size"]:
        if common.sha256_file(zip_path) == spec["sha256"]:
            print("Using cached " + zip_path)
            cached = True
        else:
            cached = False
    else:
        cached = False
    if not cached:
        print("Downloading %s (%s)" % (spec["url"], spec["version"]))
        common.download(spec["url"], dest=zip_path, timeout=600)
        if os.path.getsize(zip_path) != spec["size"]:
            common.fail("Size mismatch for runtime zip")
        if common.sha256_file(zip_path) != spec["sha256"]:
            common.fail("SHA-256 mismatch for runtime zip")

    runtime_dir = os.path.join(args.out_dir, "runtime")
    if os.path.exists(runtime_dir):
        import shutil

        shutil.rmtree(runtime_dir)

    with zipfile.ZipFile(zip_path) as z:
        roots = {n.split("/")[0] for n in z.namelist() if n.split("/")[0]}
        if len(roots) != 1:
            common.fail("Runtime zip must have one top-level directory, found: %s" % sorted(roots))
        root = roots.pop()
        safe_extract(z, args.out_dir)
    os.replace(os.path.join(args.out_dir, root), runtime_dir)

    checked = {}
    for key in ("java_exe", "javaw_exe"):
        rel = spec[key]
        exe = os.path.join(runtime_dir, *rel.split("/"))
        if not os.path.isfile(exe):
            common.fail("Missing " + rel + " in runtime")
        with open(exe, "rb") as f:
            machine = common.pe_machine(f.read())
        if machine != common.ARM64:
            common.fail("%s is %s, not arm64" % (rel, common.machine_name(machine)))
        checked[rel] = "0x%04x" % machine
        print("  %s: %s" % (rel, common.machine_name(machine)))

    release_file = os.path.join(runtime_dir, "release")
    release_meta = {}
    if os.path.isfile(release_file):
        with open(release_file, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                if "=" in line:
                    k, v = line.strip().split("=", 1)
                    release_meta[k] = v.strip('"')

    manifest = {
        "schema": 1,
        "vendor": spec["vendor"],
        "version": spec["version"],
        "java_major": spec["java_major"],
        "os": spec["os"],
        "arch": spec["arch"],
        "source_url": spec["url"],
        "source_sha256": spec["sha256"],
        "verified_pe": checked,
        "release": release_meta,
    }
    common.write_json(os.path.join(runtime_dir, "runtime-manifest.json"), manifest)

    bundle = os.path.join(
        args.out_dir, "mc-legacy-win-arm64-runtime-%s.zip" % spec["version"]
    )
    with zipfile.ZipFile(bundle, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as out:
        for base, _dirs, files in os.walk(runtime_dir):
            for name in sorted(files):
                full = os.path.join(base, name)
                arc = os.path.join("runtime", os.path.relpath(full, runtime_dir))
                out.write(full, arc.replace(os.sep, "/"))
    print(
        "Runtime %s ready: %s (%d bytes, sha256 %s)"
        % (
            spec["version"],
            bundle,
            os.path.getsize(bundle),
            common.sha256_file(bundle),
        )
    )


if __name__ == "__main__":
    main()
