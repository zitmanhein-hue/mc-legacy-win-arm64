#!/usr/bin/env python3
"""Print a launcher-agnostic run profile for Minecraft on Windows ARM64.

The profile contains everything a launcher needs that is not launcher-specific:
the native ARM64 Java runtime, the main class, the full JVM argument list,
every LWJGL 3 and launch-layer jar (URL, SHA-256, size, Maven path), the
1.12.2 mod jars, and the combined natives jar name.

Launchers that support JSON patches can keep using manifests/<version>/patches/.
Every other launcher can use this profile plus scripts/fetch_artifacts.py.
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import common  # noqa: E402

MC_VERSIONS = ("1.8.9", "1.12.2")


def load_pins():
    return (
        common.read_json(common.repo_path("lwjgl", "lwjgl.json")),
        common.read_json(common.repo_path("config", "launchers.json")),
        common.read_json(common.repo_path("config", "jvm-args.json")),
        common.read_json(common.repo_path("runtime", "runtime.json")),
    )


def lib_entry(kind, name, info):
    return {
        "kind": kind,
        "name": name,
        "url": info["url"],
        "sha256": info["sha256"],
        "size": info["size"],
        "path": info["path"],
    }


def build_profile(mc_version):
    lwjgl, launchers, jvm_args, runtime = load_pins()
    if mc_version not in lwjgl["targets"]:
        common.fail("Unknown Minecraft version: " + mc_version)

    target = lwjgl["targets"][mc_version]
    lwjgl_version = target["lwjgl"]
    artifacts = lwjgl["artifacts"].get(lwjgl_version)
    if not artifacts:
        common.fail("No pinned artifacts for LWJGL " + lwjgl_version)

    libraries = []
    for module in target["modules"]:
        info = artifacts[module]
        libraries.append(lib_entry("lwjgl-java", "org.lwjgl:%s:%s" % (module, lwjgl_version), info["java"]))
        libraries.append(
            lib_entry(
                "lwjgl-natives",
                "org.lwjgl:%s:%s:natives-windows-arm64" % (module, lwjgl_version),
                info["natives"],
            )
        )

    mods = []
    java9args = []
    if mc_version == "1.8.9":
        lazarus = launchers["1.8.9"]["lazarus"]
        libraries.append(lib_entry("launch-layer", lazarus["jar"]["name"], lazarus["jar"]))
        main_class = lazarus["mainClass"]
    else:
        lwjgl3ify = launchers["1.12.2"]["lwjgl3ify"]
        libraries.append(lib_entry("launch-layer", lwjgl3ify["forgePatches"]["name"], lwjgl3ify["forgePatches"]))
        main_class = lwjgl3ify["mainClass"]
        java9args = list(lwjgl3ify["java9args"])
        mods.append(
            {
                "filename": lwjgl3ify["mod"]["filename"],
                "url": lwjgl3ify["mod"]["url"],
                "sha256": lwjgl3ify["mod"]["sha256"],
                "size": lwjgl3ify["mod"]["size"],
            }
        )
        for dep in lwjgl3ify["modDependencies"]:
            mods.append(
                {
                    "filename": dep["filename"],
                    "url": dep["url"],
                    "sha256": dep["sha256"],
                    "size": dep["size"],
                }
            )

    args = list(java9args) + list(jvm_args["shared"]) + list(jvm_args["per_version"].get(mc_version, []))

    profile = {
        "schema": 1,
        "minecraft": mc_version,
        "runtime": {
            "vendor": runtime["vendor"],
            "version": runtime["version"],
            "java_major": runtime["java_major"],
            "arch": runtime["arch"],
            "java_executable": runtime["javaw_exe"],
            "source_url": runtime["url"],
            "source_sha256": runtime["sha256"],
        },
        "main_class": main_class,
        "jvm_args": args,
        "libraries": libraries,
        "mods": mods,
        "natives": {
            "combined_jar": "mc-legacy-win-arm64-lwjgl3-%s-natives-windows-arm64.jar" % lwjgl_version,
            "source_jars": [lib["name"] for lib in libraries if lib["kind"] == "lwjgl-natives"],
            "load_note": "Keep every LWJGL 3 jar (java + natives-windows-arm64) on the class path. LWJGL 3 loads its own natives from the class path.",
        },
        "forge": {
            "1.8.9": "11.15.1.2318",
            "1.12.2": "14.23.5.2860",
        }[mc_version],
        "notes": [
            "Use a native ARM64 Java 21 runtime: %s." % runtime["javaw_exe"],
            "Set the main class to %s." % main_class,
            "Add every entry in 'libraries' to the class path.",
            "For 1.12.2, put every entry in 'mods' into the mods directory.",
            "Launchers that support JSON patches can instead copy manifests/%s/patches/*.json." % mc_version,
        ],
    }
    return profile


def print_text(profile):
    print("Minecraft %s on Windows ARM64" % profile["minecraft"])
    print("Java (ARM64): %s (Java %d)" % (profile["runtime"]["java_executable"], profile["runtime"]["java_major"]))
    print("Forge: %s" % profile["forge"])
    print("Main class: %s" % profile["main_class"])
    print("")
    print("JVM arguments (%d):" % len(profile["jvm_args"]))
    for arg in profile["jvm_args"]:
        print("  " + arg)
    print("")
    print("Libraries (%d):" % len(profile["libraries"]))
    for lib in profile["libraries"]:
        print("  [%s] %s" % (lib["kind"], lib["name"]))
    if profile["mods"]:
        print("")
        print("Mods (%d):" % len(profile["mods"]))
        for mod in profile["mods"]:
            print("  " + mod["filename"])
    print("")
    print("Natives: keep every LWJGL 3 jar on the class path (%s)." % profile["natives"]["combined_jar"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minecraft", required=True, choices=MC_VERSIONS)
    parser.add_argument("--format", choices=("json", "text"), default="text")
    parser.add_argument("--out-dir", default=None, help="write profile, jvm-args and library list to this directory")
    args = parser.parse_args()

    profile = build_profile(args.minecraft)

    if args.format == "json":
        print(json.dumps(profile, indent=2))
    else:
        print_text(profile)

    if args.out_dir:
        os.makedirs(args.out_dir, exist_ok=True)
        common.write_json(os.path.join(args.out_dir, "launch-profile-%s.json" % args.minecraft), profile)
        with open(os.path.join(args.out_dir, "jvm-args-%s.txt" % args.minecraft), "w", encoding="utf-8", newline="\n") as f:
            for arg in profile["jvm_args"]:
                f.write(arg + "\n")
        with open(os.path.join(args.out_dir, "libraries-%s.txt" % args.minecraft), "w", encoding="utf-8", newline="\n") as f:
            for lib in profile["libraries"]:
                f.write("%s  %s  %s\n" % (lib["name"], lib["sha256"], lib["url"]))
        with open(os.path.join(args.out_dir, "main-class-%s.txt" % args.minecraft), "w", encoding="utf-8", newline="\n") as f:
            f.write(profile["main_class"] + "\n")
        print("")
        print("Wrote launch profile to " + args.out_dir)


if __name__ == "__main__":
    main()
