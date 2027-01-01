#!/usr/bin/env python3
"""Build one combined LWJGL 3 ARM64 natives jar for a Minecraft version.

Every input natives jar is checked against the pinned sha1/sha256 and every DLL
inside it must be a Windows ARM64 PE file. Output jar keeps only native files
and a minimal manifest.

Usage:
  python scripts/build_natives_jar.py --minecraft 1.12.2 --out dist/lwjgl
"""

import argparse
import io
import os
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import common  # noqa: E402

SKIP_ENTRIES = {"META-INF/MANIFEST.MF", "META-INF/INDEX.LIST", "META-INF/versions/9/module-info.class"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minecraft", required=True, help="Minecraft version from lwjgl/lwjgl.json")
    parser.add_argument("--out", default="dist/lwjgl")
    args = parser.parse_args()

    lwjgl = common.read_json(common.repo_path("lwjgl", "lwjgl.json"))
    if args.minecraft not in lwjgl["targets"]:
        common.fail("Unknown Minecraft version: " + args.minecraft)
    target = lwjgl["targets"][args.minecraft]
    version = target["lwjgl"]
    artifacts = lwjgl["artifacts"].get(version, {})

    out_name = "mc-legacy-win-arm64-lwjgl3-%s-natives-windows-arm64.jar" % version
    out_path = os.path.join(args.out, out_name)
    os.makedirs(args.out, exist_ok=True)

    dll_count = 0
    entries = {}
    for module in target["modules"]:
        info = artifacts.get(module, {}).get("natives")
        if not info:
            common.fail("Missing pinned natives artifact for %s %s" % (module, version))
        blob = common.download(info["url"], timeout=300)
        if len(blob) != info["size"] or common.sha1_bytes(blob) != info["sha1"]:
            common.fail("Checksum mismatch for " + info["url"])
        if common.sha256_bytes(blob) != info["sha256"]:
            common.fail("SHA-256 mismatch for " + info["url"])

        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            for name in z.namelist():
                if name.endswith("/") or name in SKIP_ENTRIES:
                    continue
                data = z.read(name)
                if name.lower().endswith(".dll"):
                    machine = common.pe_machine(data)
                    if machine != common.ARM64:
                        common.fail(
                            "%s!%s is %s, not arm64" % (info["url"], name, common.machine_name(machine))
                        )
                    if "/arm64/" not in "/" + name:
                        common.fail("%s!%s is not in an arm64 resource path" % (info["url"], name))
                    dll_count += 1
                    print("  %s  %s  %d bytes  %s" % (module, name, len(data), common.machine_name(machine)))
                entries[name] = data

    manifest = (
        "Manifest-Version: 1.0\r\n"
        "Implementation-Title: mc-legacy-win-arm64 LWJGL %s natives\r\n"
        "Implementation-Version: %s\r\n"
        "Created-By: mc-legacy-win-arm64\r\n\r\n" % (version, version)
    )
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr("META-INF/MANIFEST.MF", manifest)
        for name in sorted(entries):
            z.writestr(name, entries[name])

    if dll_count == 0:
        common.fail("No DLL files were packed")
    print(
        "Wrote %s (%d DLLs, %d bytes, sha256 %s)"
        % (out_path, dll_count, os.path.getsize(out_path), common.sha256_file(out_path))
    )


if __name__ == "__main__":
    main()
