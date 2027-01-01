# mc-legacy-win-arm64

Run Minecraft 1.8.9 and 1.12.2 natively on Windows 10/11 ARM64.
The Java runtime, the graphics bridge and the audio bridge are all native ARM64 code. No x64 emulation is used.

> Not an official Minecraft product. Not approved by or associated with Mojang or Microsoft.

## What you get

| Layer | Choice | Pin |
| --- | --- | --- |
| Java runtime | Eclipse Temurin JRE, Windows AArch64 | 21.0.12.1+1 (`runtime/runtime.json`) |
| Graphics and audio | LWJGL 3 with `natives-windows-arm64` DLLs | 1.8.9: 3.4.3, 1.12.2: 3.3.3 (`lwjgl/lwjgl.json`) |
| 1.8.9 launch layer | lol.trq.lazarus (Forge 1.8.9 on modern Java, LWJGL 3) | 0.5.0 |
| 1.12.2 launch layer | lwjgl3ify + MixinBooter (Forge 1.12.2 on modern Java, LWJGL 3) | 1.0.1 + 12.8 |
| Client manifests | Optional PrismLauncher / MultiMC patch JSON | `manifests/` |
| JVM tuning | G1 flags for short pauses and stable frame times | `config/jvm-args.json` |
| Any launcher | Launcher-agnostic profile, class path and fetch script | `scripts/launch_config.py`, `scripts/fetch_artifacts.py`, `docs/ANY_LAUNCHER.md` |

## Java 8: read this first

Native Windows ARM64 OpenJDK 8 does not exist. No vendor ships it. Upstream OpenJDK 8 never had a Windows/AArch64 port: that port landed in JDK 16 and was backported to JDK 11 only. A build workflow cannot produce it from upstream sources.

So this repository does not ship a fake or emulated Java 8. It runs both Minecraft versions on a native ARM64 Java 21 runtime and replaces their x86 LWJGL 2 natives with native ARM64 LWJGL 3 natives through lwjgl3ify (1.12.2) and Lazarus (1.8.9). Nothing in the Java, OpenGL or audio path uses x64 emulation.

If a native Windows ARM64 JDK 8 build appears later, change `runtime/runtime.json` and `config/jvm-args.json`. The rest of the repository does not depend on the Java version. Sources and options: [docs/JAVA8.md](docs/JAVA8.md).

## What is verified, and what is not

- `ci.yml` downloads every pinned artifact and checks size, SHA-1 and SHA-256.
- It opens every LWJGL natives jar and checks that each DLL is an ARM64 PE file (`0xaa64`) in an `arm64` resource path.
- It checks that the runtime zip contains ARM64 `java.exe` and `javaw.exe`.
- `build-runtime.yml` runs the extracted runtime on GitHub's Windows ARM64 runner (`windows-11-arm`), checks `os.arch = aarch64` and checks that each tuning JVM flag is accepted.
- CI does **not** start Minecraft: the hosted ARM64 runner has no GPU. FPS, frame time and input latency still need a measurement on a real Windows ARM64 device. See [docs/PERFORMANCE.md](docs/PERFORMANCE.md).

## Quick start

Full steps for PrismLauncher: [docs/INSTALL.md](docs/INSTALL.md).
Full steps for any launcher: [docs/ANY_LAUNCHER.md](docs/ANY_LAUNCHER.md).

1. Get the runtime: `python scripts/fetch_runtime.py --out-dir dist`, or use the release zip.
2. Get the libraries: `python scripts/fetch_artifacts.py --minecraft 1.8.9 --out-dir dist/artifacts` (and `1.12.2`).
3. Create a Minecraft 1.8.9 + Forge 11.15.1.2318 instance, or a 1.12.2 + Forge 14.23.5.2860 instance.
4. Set the Java path to `...\runtime\bin\javaw.exe`.
5. Set the main class, JVM arguments and class path from `dist/artifacts/<version>/` (see docs/ANY_LAUNCHER.md). PrismLauncher / MultiMC users can instead copy `manifests/<version>/patches/*.json`.

## Layout

```
runtime/runtime.json      pinned native ARM64 Java runtime
lwjgl/lwjgl.json          pinned LWJGL 3 versions, modules, ARM64 natives
config/jvm-args.json      JVM tuning flags (shared + per Minecraft version)
config/launchers.json     pinned launcher jars and lwjgl3ify JVM args
manifests/<mc>/patches/   generated drop-in PrismLauncher / MultiMC patches
scripts/                  pin update, manifest generation, verification, build helpers
docs/                     architecture, Java 8 status, install, performance
.github/workflows/        CI, runtime build + ARM64 smoke test, natives build, release
```

## Develop

```sh
python scripts/update_pins.py            # refresh runtime/lwjgl pins from upstream
python scripts/generate_manifests.py     # regenerate manifests from the pins
python scripts/verify_repo.py --online   # full verification (checksums + PE headers)
python scripts/fetch_runtime.py --out-dir dist
python scripts/build_natives_jar.py --minecraft 1.12.2 --out dist/lwjgl
```

Tag a commit as `vX.Y.Z` to run `release.yml`. It builds the runtime, the natives jars and a bundle zip, and attaches the zip to a GitHub release.

More: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/PERFORMANCE.md](docs/PERFORMANCE.md), [manifests/README.md](manifests/README.md).
