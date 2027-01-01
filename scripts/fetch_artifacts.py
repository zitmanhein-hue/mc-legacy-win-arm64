#!/usr/bin/env python3
"""Download every jar needed to run Minecraft on Windows ARM64 on any launcher.

The script reads the pinned data in lwjgl/lwjgl.json, config/launchers.json and
runtime/runtime.json, downloads each jar, checks size and SHA-256, and writes a
ready-to-use class path file. It does not need a specific launcher.

Usage:
  python scripts/fetch_artifacts.py --minecraft 1.12.2 --out-dir dist/artifacts
"""

import argparse
import os
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import common  # noqa: E402
import launch_config  # noqa: E402


def download_one(info, dest):
    os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
    if os.path.isfile(dest) and os.path.getsize(dest) == info["size"]:
        if common.sha256_file(dest) == info["sha256"]:
            print("  cached: " + os.path.relpath(dest))
            return dest
    print("  downloading: " + info["url"])
    common.download(info["url"], dest=dest, timeout=300)
    if os.path.getsize(dest) != info["size"]:
        common.fail("Size mismatch: " + info["url"])
    if common.sha256_file(dest) != info["sha256"]:
        common.fail("SHA-256 mismatch: " + info["url"])
    return dest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minecraft", required=True, choices=launch_config.MC_VERSIONS)
    parser.add_argument("--out-dir", default="dist/artifacts")
    args = parser.parse_args()

    profile = launch_config.build_profile(args.minecraft)
    base = os.path.join(args.out_dir, args.minecraft, "libraries")
    mod_dir = os.path.join(args.out_dir, args.minecraft, "mods")
    os.makedirs(base, exist_ok=True)

    classpath = []
    for lib in profile["libraries"]:
        dest = os.path.join(base, *lib["path"].split("/"))
        download_one(
            {"url": lib["url"], "size": lib["size"], "sha256": lib["sha256"]},
            dest,
        )
        classpath.append(os.path.abspath(dest))

    for mod in profile["mods"]:
        os.makedirs(mod_dir, exist_ok=True)
        dest = os.path.join(mod_dir, mod["filename"])
        download_one(
            {"url": mod["url"], "size": mod["size"], "sha256": mod["sha256"]},
            dest,
        )

    # Write helper files for any launcher.
    out = os.path.join(args.out_dir, args.minecraft)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "classpath.txt"), "w", encoding="utf-8", newline="\n") as f:
        for path in sorted(classpath):
            f.write(path + "\n")
    with open(os.path.join(out, "jvm-args.txt"), "w", encoding="utf-8", newline="\n") as f:
        for arg in profile["jvm_args"]:
            f.write(arg + "\n")
    with open(os.path.join(out, "main-class.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(profile["main_class"] + "\n")
    common.write_json(os.path.join(out, "launch-profile.json"), profile)

    print("")
    print("Artifacts ready for Minecraft %s:" % args.minecraft)
    print("  libraries: %s" % os.path.abspath(base))
    print("  mods:      %s" % os.path.abspath(mod_dir))
    print("  classpath: %s" % os.path.join(os.path.abspath(out), "classpath.txt"))
    print("  jvm args:  %s" % os.path.join(os.path.abspath(out), "jvm-args.txt"))
    print("  main class:%s" % profile["main_class"])


if __name__ == "__main__":
    main()
