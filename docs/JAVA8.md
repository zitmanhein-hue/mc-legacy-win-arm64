# Java 8 on Windows ARM64

## The facts

- **No vendor ships native Windows ARM64 OpenJDK 8.** Eclipse Adoptium (Temurin), Azul (Zulu), BellSoft (Liberica), Amazon (Corretto) and Microsoft offer JDK 8 for Windows x64 and Linux ARM64, but not for Windows ARM64.
- **Upstream OpenJDK 8 has no Windows/AArch64 port.** The port landed in JDK 16 (JEP 388, "Windows/AArch64 Port") and was backported to JDK 11 only. It was never backported to the jdk8u update project.
- Adoptium answered the request in issue [adoptium-support#1488](https://github.com/adoptium/adoptium-support/issues/1488) (June 2026): Java 8 on Windows aarch64 is "not available, and that is by design", because the upstream port does not exist. Adoptium distributes binaries; it does not fork the JDK.
- Microsoft answered the same request in [microsoft/openjdk#655](https://github.com/microsoft/openjdk/discussions/655) (July 2025): a Java 8 build for Windows on ARM is not planned.

## What this means for the project

Building JDK 8 for Windows AArch64 is not a CI step. It is a porting project: template interpreter, C1/C2, runtime, AWT/desktop, compiler intrinsics and platform files for a new OS/CPU pair, on a code base that no longer receives such changes. A workflow cannot produce a working runtime from upstream sources, so this repository does not pretend to do it.

The alternative that works today, with zero x64 emulation:

1. Run both Minecraft versions on the official native ARM64 JDK 21 (Temurin JRE 21 for Windows AArch64).
2. Replace the x86 LWJGL 2 binaries with native ARM64 LWJGL 3 binaries.
3. Use the launch layers that make old Forge work on modern Java: lol.trq.lazarus for 1.8.9, lwjgl3ify for 1.12.2.

This is what `manifests/` and `runtime/runtime.json` implement. Java 21 also brings a better JIT, G1 improvements and modern GC choices, which help frame times.

## If a native Windows ARM64 JDK 8 build appears

1. Put its URL, size and SHA-256 into `runtime/runtime.json` and set `"java_major": 8`.
2. Set `compatible_java_majors` in `config/jvm-args.json` to `[8]`.
3. Remove flags that need Java 9+ (`--enable-native-access`, `--add-opens` in `config/launchers.json`) and `-Djava.security.manager=allow`.
4. Drop `manifests/*/patches/zz-mc-legacy-win-arm64.json` only if the stock x64 Java 8 launch ever fails on ARM64 (it runs under emulation, so that is not needed for correctness).
5. Run `python scripts/generate_manifests.py` and `python scripts/verify_repo.py --online`.

Watch these places for news:

- [openjdk/jdk8u-dev](https://github.com/openjdk/jdk8u-dev): upstream 8u development.
- [adoptium/adoptium-support#1488](https://github.com/adoptium/adoptium-support/issues/1488): Adoptium's answer on Windows ARM64 JDK 8.
- [microsoft/openjdk-aarch64](https://github.com/microsoft/openjdk-aarch64): Microsoft's Windows ARM64 port (JDK 11 and newer).
