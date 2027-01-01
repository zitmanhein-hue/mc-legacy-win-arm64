#!/usr/bin/env python3
"""Verify pins, manifests and ARM64 binaries.

Offline checks (always):
  - runtime/runtime.json and lwjgl/lwjgl.json are complete and internally consistent
  - manifests/ matches scripts/generate_manifests.py exactly (no drift)
  - no manifest uses x86/x64 natives; every natives library is arm64-only
  - JVM tuning patch matches config/jvm-args.json

Online checks (--online):
  - every pinned artifact exists, matches size/sha1/sha256
  - every DLL in every LWJGL natives jar is an ARM64 PE file in an arm64 path
  - the runtime zip contains ARM64 java.exe / javaw.exe

Usage:
  python scripts/verify_repo.py --online
"""

import argparse
import io
import os
import sys
import tempfile
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import common  # noqa: E402
import generate_manifests as gen  # noqa: E402

errors = []
checks = 0


def check(condition, message):
    global checks
    checks += 1
    if not condition:
        errors.append(message)
    return condition


def fetch_artifact(info, cache_dir):
    """Download one pinned artifact (with cache) and verify size, sha1, sha256."""
    name = os.path.basename(info["path"] if "path" in info else info["url"].split("?")[0])
    local = os.path.join(cache_dir, name)
    if not (os.path.isfile(local) and os.path.getsize(local) == info["size"]):
        common.download(info["url"], dest=local, timeout=600)
    label = info["url"]
    check(os.path.getsize(local) == info["size"], "size mismatch: " + label)
    if "sha1" in info:
        check(common.sha1_file(local) == info["sha1"], "sha1 mismatch: " + label)
    if "sha256" in info:
        check(common.sha256_file(local) == info["sha256"], "sha256 mismatch: " + label)
    with open(local, "rb") as f:
        return f.read()


def verify_runtime(online, cache_dir):
    spec = common.read_json(common.repo_path("runtime", "runtime.json"))
    for key in ("version", "java_major", "arch", "url", "size", "sha256"):
        check(key in spec, "runtime.json missing field: " + key)
    check(spec.get("arch") == "aarch64", "runtime must be aarch64")
    check(spec.get("pe_machine") == "0xaa64", "runtime pe_machine must be 0xaa64")
    if not online:
        return
    blob = fetch_artifact(spec, cache_dir)
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        roots = {n.split("/")[0] for n in z.namelist() if n.split("/")[0]}
        check(len(roots) == 1, "runtime zip must have one top-level directory")
        root = next(iter(roots)) if roots else ""
        for exe in ("bin/java.exe", "bin/javaw.exe"):
            member = root + "/" + exe
            if check(member in z.namelist(), "runtime zip missing " + exe):
                machine = common.pe_machine(z.read(member))
                check(
                    machine == common.ARM64,
                    "%s is %s, not arm64" % (exe, common.machine_name(machine)),
                )


def verify_lwjgl(online, cache_dir):
    spec = common.read_json(common.repo_path("lwjgl", "lwjgl.json"))
    classifier = spec["classification"]
    check(classifier == "natives-windows-arm64", "unexpected classification: " + classifier)
    for mc_version, target in sorted(spec["targets"].items()):
        version = target["lwjgl"]
        artifacts = spec["artifacts"].get(version, {})
        for module in target["modules"]:
            entry = artifacts.get(module, {})
            for kind in ("java", "natives"):
                info = entry.get(kind)
                if not check(bool(info), "lwjgl.json missing %s %s %s" % (version, module, kind)):
                    continue
                url = info["url"]
                expect = "/%s/%s/%s-%s%s.jar" % (
                    module, version, module, version,
                    ("-" + classifier) if kind == "natives" else "",
                )
                check(url.endswith(expect), "unexpected artifact URL: " + url)
                check(len(info.get("sha1", "")) == 40, "bad sha1: " + url)
                check(len(info.get("sha256", "")) == 64, "bad sha256: " + url)
                if not online:
                    continue
                blob = fetch_artifact(info, cache_dir)
                with zipfile.ZipFile(io.BytesIO(blob)) as z:
                    dlls = [n for n in z.namelist() if n.lower().endswith(".dll")]
                    if kind == "java":
                        check(not dlls, "java jar contains DLLs: " + url)
                        continue
                    check(len(dlls) > 0, "natives jar has no DLL: " + url)
                    for name in dlls:
                        check("/arm64/" in "/" + name, "DLL not in arm64 path: %s!%s" % (url, name))
                        machine = common.pe_machine(z.read(name))
                        check(
                            machine == common.ARM64,
                            "%s!%s is %s, not arm64" % (url, name, common.machine_name(machine)),
                        )


def verify_launchers(online, cache_dir):
    spec = common.read_json(common.repo_path("config", "launchers.json"))
    jars = [spec["1.8.9"]["lazarus"]["jar"]]
    lwjgl3ify = spec["1.12.2"]["lwjgl3ify"]
    jars.append(lwjgl3ify["forgePatches"])
    jars.append(lwjgl3ify["mod"])
    jars.extend(lwjgl3ify["modDependencies"])
    for info in jars:
        check(len(info.get("sha1", "")) == 40, "bad sha1: " + info["url"])
        check(len(info.get("sha256", "")) == 64, "bad sha256: " + info["url"])
        if online:
            fetch_artifact(info, cache_dir)
    if online:
        check(common.url_exists(spec["1.8.9"]["lazarus"]["jar"]["url"]), "lazarus jar URL unreachable")
        check(common.url_exists(lwjgl3ify["mod"]["url"]), "lwjgl3ify mod URL unreachable")
        for dep in lwjgl3ify["modDependencies"]:
            check(common.url_exists(dep["url"]), "dependency URL unreachable: " + dep["url"])


def verify_manifests():
    expected = gen.build_all()
    manifest_root = common.repo_path("manifests")

    # No unexpected or stale patch files.
    actual_files = set()
    for mc_version in sorted(os.listdir(manifest_root)):
        patch_dir = os.path.join(manifest_root, mc_version, "patches")
        if not os.path.isdir(patch_dir):
            continue
        for name in sorted(os.listdir(patch_dir)):
            if name.endswith(".json"):
                actual_files.add((mc_version, name))
    for key in sorted(set(expected) - actual_files):
        errors.append("missing generated manifest: %s/patches/%s" % key)
    for key in sorted(actual_files - set(expected)):
        errors.append("unexpected manifest file: %s/patches/%s" % key)

    for (mc_version, filename), want in sorted(expected.items()):
        path = os.path.join(manifest_root, mc_version, "patches", filename)
        if not os.path.isfile(path):
            continue
        got = common.read_json(path)
        check(got == want, "manifest differs from generator output (run generate_manifests.py): %s/%s" % (mc_version, filename))

        # ARM64-only invariant for every natives library.
        for lib in got.get("libraries", []):
            name = lib["name"]
            if "natives" in name:
                check(
                    "-natives-windows-arm64:" in name,
                    "non-arm64 natives library in %s: %s" % (filename, name),
                )
                check(
                    lib.get("rules") == gen.ARM64_RULE,
                    "natives library must be restricted to windows-arm64: " + name,
                )
            elif name.startswith("org.lwjgl:"):
                check("rules" not in lib, "arch-neutral LWJGL library has rules: " + name)
            for banned in ("natives-windows:", "natives-windows-x86:", "-natives-linux:", "-natives-macos:"):
                check(banned not in name, "x64/foreign natives library found: " + name)
            artifact = lib.get("downloads", {}).get("artifact", {})
            for key in ("url", "sha1", "size"):
                check(key in artifact, "library missing artifact.%s: %s" % (key, name))

    # Tuning patch must match config/jvm-args.json.
    jvm_args = common.read_json(common.repo_path("config", "jvm-args.json"))
    for mc_version in sorted(os.listdir(manifest_root)):
        path = os.path.join(manifest_root, mc_version, "patches", "zz-mc-legacy-win-arm64.json")
        if not os.path.isfile(path):
            continue
        got = common.read_json(path)
        want_args = list(jvm_args["shared"]) + list(jvm_args["per_version"].get(mc_version, []))
        check(got.get("+jvmArgs") == want_args, "JVM args drifted for " + mc_version)
        check(got.get("compatibleJavaMajors") == jvm_args["compatible_java_majors"], "compatibleJavaMajors drifted")
        check(got.get("order") == 900, "tuning patch order must be 900")
        check(got.get("uid") == gen.UID_TUNING, "tuning patch uid mismatch")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--online", action="store_true", help="download artifacts and verify checksums/PE headers")
    parser.add_argument("--work-dir", default="work/verify")
    args = parser.parse_args()

    with tempfile.TemporaryDirectory() as tmp:
        cache_dir = os.path.abspath(args.work_dir) if args.online else tmp
        os.makedirs(cache_dir, exist_ok=True)

        verify_manifests()
        verify_runtime(args.online, cache_dir)
        verify_lwjgl(args.online, cache_dir)
        verify_launchers(args.online, cache_dir)

    if errors:
        print("FAILED: %d of %d checks failed" % (len(errors), checks), file=sys.stderr)
        for err in errors:
            print("  - " + err, file=sys.stderr)
        raise SystemExit(1)
    print("OK: %d checks passed%s" % (checks, " (online)" if args.online else ""))


if __name__ == "__main__":
    main()
