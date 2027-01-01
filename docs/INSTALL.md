# Install (PrismLauncher, Windows ARM64)

For a launcher other than PrismLauncher, see [ANY_LAUNCHER.md](ANY_LAUNCHER.md).

This guide sets up one instance for Minecraft 1.8.9 and one for 1.12.2. The result uses a native ARM64 Java runtime and native ARM64 LWJGL 3 libraries. Nothing runs as x64 emulation.

## 0. Requirements

- Windows 10 (1809 or newer) or Windows 11 on an ARM64 device.
- PrismLauncher for Windows.
- Python 3.9 or newer only if you build the runtime locally.
- About 2 GB of free disk space for both instances, worlds and the runtime.

## 1. Get the native runtime

**Option A: build it locally (verified, recommended).** From the repository root:

```sh
python scripts/fetch_runtime.py --out-dir dist
```

This downloads Eclipse Temurin JRE 21.0.12.1+1 for Windows AArch64, checks its size and SHA-256 against `runtime/runtime.json`, and checks that `java.exe` and `javaw.exe` are ARM64 PE files. Result: `dist/runtime/bin/javaw.exe`.

**Option B: use the release zip.** Extract `mc-legacy-win-arm64-<tag>.zip`. It contains `runtime/`, the combined natives jars under `lwjgl/`, `manifests/`, `config/`, `docs/` and `scripts/`.

Check the runtime in a terminal (Windows Terminal or cmd, not required to be anything special):

```bat
dist\runtime\bin\java.exe -XshowSettings:properties -version
```

Look for `os.arch = aarch64`. If it says `amd64`, you have an x64 runtime and not this one.

## 2. Minecraft 1.8.9 instance

The 1.8.9 launch layer is lol.trq.lazarus 0.5.0. It runs Forge 1.8.9 on Java 17+ with LWJGL 3.

1. Start PrismLauncher. Add a new instance: **Minecraft 1.8.9**, then **Forge 11.15.1.2318**. Name it, for example, `mc-1.8.9-arm64`.
2. Close PrismLauncher so it does not write over your files.
3. Copy the three files from `manifests/1.8.9/patches/` into `instances\mc-1.8.9-arm64\patches\` (create the folder if it does not exist):
   - `lol.trq.lazarus.json`
   - `org.lwjgl3.json`
   - `zz-mc-legacy-win-arm64.json`
4. Start PrismLauncher again. Open **Settings → Java** for the instance:
   - **Java path**: `...\dist\runtime\bin\javaw.exe`
   - Turn on **Skip Java compatibility checks**.
   - Memory: set the maximum to 4096 MB (or edit `-Xmx` in the tuning patch and set the same value here).
5. Start the instance. On first launch Prism downloads `lol.trq.lazarus-0.5.0.jar` from its GitHub release (pinned URL and SHA-1 in `manifests/1.8.9/patches/lol.trq.lazarus.json`).

What each patch does:

- `lol.trq.lazarus.json` sets the main class to `lol.trq.lazarus.launch.Lazarus` and adds the Lazarus jar. Lazarus relaunches the JVM once with its agent; this is normal.
- `org.lwjgl3.json` replaces Mojang's LWJGL 2 with LWJGL 3.4.3 and removes the `org.lwjgl` component. Only `natives-windows-arm64` jars are listed.
- `zz-mc-legacy-win-arm64.json` adds the JVM flags from `config/jvm-args.json` and marks Java 21 as the compatible version.

If you need to install offline: create `instances\mc-1.8.9-arm64\libraries\lol\trq\lazarus\lol.trq.lazarus\0.5.0\` and put `lol.trq.lazarus-0.5.0.jar` there.

## 3. Minecraft 1.12.2 instance

The 1.12.2 launch layer is lwjgl3ify 1.0.1 with MixinBooter 12.8.

1. Start PrismLauncher. Add a new instance: **Minecraft 1.12.2**, then **Forge 14.23.5.2860**. Name it `mc-1.12.2-arm64`.
2. Close PrismLauncher.
3. Download two mod jars into `instances\mc-1.12.2-arm64\minecraft\mods\`:
   - `lwjgl3ify-1.0.1.jar` from <https://github.com/TwilightFlower/lwjgl3ify/releases/tag/1.0.1>
   - `mixinbooter-12.8.jar` from <https://github.com/CleanroomMC/MixinBooter/releases/tag/12.8>
4. Copy the four files from `manifests/1.12.2/patches/` into `instances\mc-1.12.2-arm64\patches\`:
   - `me.eigenraven.lwjgl3ify.forgepatches.json`
   - `me.eigenraven.lwjgl3ify.launchargs.json`
   - `org.lwjgl3.json`
   - `zz-mc-legacy-win-arm64.json`
5. Start PrismLauncher. Open **Settings → Java** for the instance:
   - **Java path**: `...\dist\runtime\bin\javaw.exe`
   - Turn on **Skip Java compatibility checks**.
   - Memory: maximum 4096 MB (same note as above).
6. Start the instance. The launcher downloads `lwjgl3ify-1.0.1-forgePatches.jar` via the forgepatches patch (pinned URL and SHA-1 in the patch file).

What each patch does:

- `me.eigenraven.lwjgl3ify.forgepatches.json` adds lwjgl3ify's required Java 21 `--add-opens` arguments and the early class path jar.
- `me.eigenraven.lwjgl3ify.launchargs.json` sets the main class to `com.gtnewhorizons.retrofuturabootstrap.Main`.
- `org.lwjgl3.json` replaces LWJGL 2 with LWJGL 3.3.3 and removes the `org.lwjgl` component. Only `natives-windows-arm64` jars are listed.
- `zz-mc-legacy-win-arm64.json` adds the JVM flags and marks Java 21 as the compatible version.

You do not need to copy lwjgl3ify's own `prism-libraries` folder. The files above contain the same values, with pinned URLs and ARM64-only LWJGL.

## 4. Confirm that the game runs natively

While the game is running:

1. Open Task Manager → **Details**.
2. Right-click a column header → **Select columns** → enable **Platform**.
3. Find `javaw.exe`. The Platform column must say **ARM64**.

You can also check `dist\runtime\runtime-manifest.json`: it lists `verified_pe` with `0xaa64` for `bin/java.exe` and `bin/javaw.exe`.

## 5. Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| Error about Java 8, or the game will not start at all | Prism still uses its own Java. Set the Java path to `...\dist\runtime\bin\javaw.exe` and enable Skip Java compatibility checks. |
| `UnsatisfiedLinkError`, or "wrong ELF/PE architecture" | The `org.lwjgl3.json` patch is missing from `instances\<name>\patches\`, or another patch/mod forces LWJGL 2. Remove other LWJGL patches and try again. |
| Crash in `RfbSystemClassLoader` or `java.lang.ClassLoader` | lwjgl3ify patches are missing or out of order. Copy all four 1.12.2 patch files again. |
| 1.8.9 crashes before the window opens | Forge version is not 11.15.1.2318, or the Lazarus patch is missing. |
| 1.12.2 freezes at startup | MixinBooter 12.8 is not in `minecraft\mods\`. |
| Game starts without any error but with an x64 `javaw.exe` in Task Manager | You picked the wrong Java path (for example Prism's downloaded JRE). Select the runtime from step 1. |
| Prism asks about memory or ignores `-Xmx4G` | Prism passes its own memory arguments. Set the same value in Prism's Java settings, or remove `-Xms`/`-Xmx` from `config/jvm-args.json`, regenerate the manifests and set memory only in Prism. |
