#!/usr/bin/env python3
"""Generate the drop-in PrismLauncher / MultiMC patch JSON files.

Inputs (pinned in the repo):
  lwjgl/lwjgl.json       LWJGL 3 versions, modules and verified artifact data
  config/launchers.json  launch-layer jars and JVM args (lazarus, lwjgl3ify)
  config/jvm-args.json   JVM flags (shared + per Minecraft version)
  VERSION                release version written into the patches

Outputs:
  manifests/<mc>/patches/org.lwjgl3.json              LWJGL 3, ARM64 natives only
  manifests/<mc>/patches/zz-mc-legacy-win-arm64.json  JVM tuning + Java 21 hint
  manifests/1.8.9/patches/lol.trq.lazarus.json        Lazarus main class + jar
  manifests/1.12.2/patches/me.eigenraven.lwjgl3ify.forgepatches.json
  manifests/1.12.2/patches/me.eigenraven.lwjgl3ify.launchargs.json

Run after every change to the inputs:  python scripts/generate_manifests.py
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import common  # noqa: E402

UID_TUNING = "org.zitmanhein.mc-legacy-win-arm64"
ARM64_RULE = [{"action": "allow", "os": {"name": "windows-arm64"}}]


def artifact_ref(info):
    return {
        "path": info["path"],
        "sha1": info["sha1"],
        "size": info["size"],
        "url": info["url"],
    }


def library(module, version, artifact, classifier=None):
    name = "org.lwjgl:%s%s:%s" % (module, ("-" + classifier) if classifier else "", version)
    entry = {
        "name": name,
        "downloads": {"artifact": artifact_ref(artifact)},
    }
    if classifier:
        entry["rules"] = ARM64_RULE
    return entry


def lwjgl_patch(mc_version, target, artifacts):
    version = target["lwjgl"]
    libs = []
    for module in target["modules"]:
        info = artifacts[module]
        libs.append(library(module, version, info["java"]))
        libs.append(library(module, version, info["natives"], classifier="natives-windows-arm64"))
    return {
        "formatVersion": 1,
        "uid": "org.lwjgl3",
        "name": "LWJGL 3 %s (Windows ARM64 native)" % version,
        "version": version,
        "order": 500,
        "releaseTime": "2026-12-31T00:00:00+00:00",
        "type": "release",
        "volatile": True,
        "conflicts": [{"uid": "org.lwjgl"}],
        "libraries": libs,
    }


def tuning_patch(mc_version, release_version, jvm_args):
    args = list(jvm_args["shared"]) + list(jvm_args["per_version"].get(mc_version, []))
    return {
        "formatVersion": 1,
        "uid": UID_TUNING,
        "name": "mc-legacy-win-arm64 tuning (Java 21, Windows ARM64)",
        "version": release_version,
        "order": 900,
        "compatibleJavaMajors": list(jvm_args["compatible_java_majors"]),
        "compatibleJavaName": "Eclipse Temurin 21 (Windows AArch64)",
        "+jvmArgs": args,
    }


def lazarus_patch(launchers):
    info = launchers["1.8.9"]["lazarus"]
    return {
        "formatVersion": 1,
        "uid": "lol.trq.lazarus",
        "name": "lol.trq.lazarus %s (Forge 1.8.9 on modern Java)" % info["version"],
        "version": info["version"],
        "order": 50,
        "mainClass": info["mainClass"],
        "libraries": [
            {
                "name": info["jar"]["name"],
                "downloads": {"artifact": artifact_ref(info["jar"])},
            }
        ],
    }


def lwjgl3ify_forgepatches_patch(launchers):
    info = launchers["1.12.2"]["lwjgl3ify"]
    return {
        "formatVersion": 1,
        "uid": "me.eigenraven.lwjgl3ify.forgepatches",
        "name": "LWJGL3ify Early Classpath",
        "version": info["version"],
        "order": 3,
        "+jvmArgs": list(info["java9args"]),
        "libraries": [
            {
                "name": info["forgePatches"]["name"],
                "downloads": {"artifact": artifact_ref(info["forgePatches"])},
            }
        ],
    }


def lwjgl3ify_launchargs_patch(launchers):
    info = launchers["1.12.2"]["lwjgl3ify"]
    return {
        "formatVersion": 1,
        "uid": "me.eigenraven.lwjgl3ify.launchargs",
        "name": "LWJGL3ify launch args",
        "version": info["version"],
        "order": 100,
        "mainClass": info["mainClass"],
    }


def build_all():
    """Return {(mc_version, filename): patch_dict} for every generated patch."""
    lwjgl = common.read_json(common.repo_path("lwjgl", "lwjgl.json"))
    launchers = common.read_json(common.repo_path("config", "launchers.json"))
    jvm_args = common.read_json(common.repo_path("config", "jvm-args.json"))
    with open(common.repo_path("VERSION"), "r", encoding="utf-8") as f:
        release_version = f.read().strip()

    out = {}
    for mc_version, target in sorted(lwjgl["targets"].items()):
        lwjgl_version = target["lwjgl"]
        artifacts = lwjgl["artifacts"].get(lwjgl_version)
        if not artifacts:
            common.fail(
                "No pinned artifacts for LWJGL %s. Run: python scripts/update_pins.py --lwjgl"
                % lwjgl_version
            )
        missing = [m for m in target["modules"] if m not in artifacts]
        if missing:
            common.fail("lwjgl.json has no artifacts for modules: %s" % ", ".join(missing))

        out[(mc_version, "org.lwjgl3.json")] = lwjgl_patch(mc_version, target, artifacts)
        out[(mc_version, "zz-mc-legacy-win-arm64.json")] = tuning_patch(
            mc_version, release_version, jvm_args
        )

    out[("1.8.9", "lol.trq.lazarus.json")] = lazarus_patch(launchers)
    out[("1.12.2", "me.eigenraven.lwjgl3ify.forgepatches.json")] = lwjgl3ify_forgepatches_patch(
        launchers
    )
    out[("1.12.2", "me.eigenraven.lwjgl3ify.launchargs.json")] = lwjgl3ify_launchargs_patch(
        launchers
    )
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    patches = build_all()
    for (mc_version, filename), data in sorted(patches.items()):
        path = common.repo_path("manifests", mc_version, "patches", filename)
        common.write_json(path, data)
        print("manifests/%s/patches/%s" % (mc_version, filename))


if __name__ == "__main__":
    main()
