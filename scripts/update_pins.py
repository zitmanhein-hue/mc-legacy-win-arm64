#!/usr/bin/env python3
"""Refresh pinned runtime/lwjgl artifact data (URL, size, sha1, sha256).

Usage:
  python scripts/update_pins.py --runtime   # latest Temurin 21 JRE, windows aarch64
  python scripts/update_pins.py --lwjgl     # all LWJGL artifacts in lwjgl/lwjgl.json
  python scripts/update_pins.py             # both
"""

import argparse
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import common  # noqa: E402

ADOPTIUM_API = (
    "https://api.adoptium.net/v3/assets/latest/{major}/hotspot"
    "?architecture={arch}&image_type=jre&os={os}&vendor=eclipse"
)


def update_runtime(java_major, arch, os_name):
    url = ADOPTIUM_API.format(major=java_major, arch=arch, os=os_name)
    assets = common.download(url)
    import json

    releases = json.loads(assets)
    if not releases:
        common.fail("Adoptium API returned no assets for " + url)
    rel = releases[0]
    pkg = rel["binary"]["package"]
    version = rel["version"]["semver"]

    with tempfile.TemporaryDirectory() as tmp:
        dest = os.path.join(tmp, pkg["name"])
        print("Downloading %s (%s) ..." % (pkg["name"], version))
        common.download(pkg["link"], dest=dest, timeout=600)
        size = os.path.getsize(dest)
        digest = common.sha256_file(dest)
    if digest != pkg["checksum"]:
        common.fail(
            "Adoptium checksum mismatch: API=%s downloaded=%s" % (pkg["checksum"], digest)
        )

    data = {
        "schema": 1,
        "vendor": "Eclipse Temurin",
        "version": version,
        "java_major": int(java_major),
        "os": os_name,
        "arch": "aarch64",
        "filename": pkg["name"],
        "url": pkg["link"],
        "size": size,
        "sha256": digest,
        "java_exe": "bin/java.exe",
        "javaw_exe": "bin/javaw.exe",
        "pe_machine": "0xaa64",
        "release_link": rel["release_link"],
        "source": "https://api.adoptium.net/v3/assets/latest/%s/hotspot" % java_major,
    }
    common.write_json(common.repo_path("runtime", "runtime.json"), data)
    print("runtime/runtime.json <- %s (%d bytes, sha256 %s)" % (version, size, digest))


def artifact_url(repo, module, version, classifier):
    suffix = "-" + classifier if classifier else ""
    path = "org/lwjgl/%s/%s/%s-%s%s.jar" % (module, version, module, version, suffix)
    return repo.rstrip("/") + "/" + path, path


def update_lwjgl():
    path = common.repo_path("lwjgl", "lwjgl.json")
    data = common.read_json(path)
    repo = data["repository"]
    classifier = data["classification"]
    artifacts = {}
    cache = {}

    for mc_version, target in sorted(data["targets"].items()):
        lwjgl_version = target["lwjgl"]
        artifacts.setdefault(lwjgl_version, {})
        for module in target["modules"]:
            entry = {}
            for kind, klass in (("java", ""), ("natives", classifier)):
                url, maven_path = artifact_url(repo, module, lwjgl_version, klass)
                if url in cache:
                    entry[kind] = cache[url]
                    continue
                print("Downloading %s ..." % url)
                blob = common.download(url, timeout=300)
                if kind == "natives":
                    # Every native jar must contain ARM64 PE files only.
                    import io
                    import zipfile

                    with zipfile.ZipFile(io.BytesIO(blob)) as z:
                        dlls = [n for n in z.namelist() if n.lower().endswith(".dll")]
                        if not dlls:
                            common.fail("%s contains no DLL" % url)
                        for name in dlls:
                            machine = common.pe_machine(z.read(name))
                            if machine != common.ARM64:
                                common.fail(
                                    "%s!%s is %s, not arm64"
                                    % (url, name, common.machine_name(machine))
                                )
                info = {
                    "url": url,
                    "path": maven_path,
                    "size": len(blob),
                    "sha1": common.sha1_bytes(blob),
                    "sha256": common.sha256_bytes(blob),
                }
                cache[url] = info
                entry[kind] = info
            artifacts[lwjgl_version][module] = entry

    data["artifacts"] = artifacts
    common.write_json(path, data)
    print("lwjgl/lwjgl.json <- %d LWJGL versions, %d modules" % (
        len(artifacts), sum(len(v) for v in artifacts.values())
    ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", action="store_true")
    parser.add_argument("--lwjgl", action="store_true")
    args = parser.parse_args()
    if not args.runtime and not args.lwjgl:
        args.runtime = args.lwjgl = True

    if args.runtime:
        runtime_path = common.repo_path("runtime", "runtime.json")
        current = common.read_json(runtime_path) if os.path.exists(runtime_path) else {}
        update_runtime(current.get("java_major", 21), "aarch64", "windows")
    if args.lwjgl:
        update_lwjgl()


if __name__ == "__main__":
    main()
