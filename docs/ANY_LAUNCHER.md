# Use with any launcher (Windows ARM64)

The runtime, LWJGL 3 natives, JVM flags and launch layers in this repository are
launcher-agnostic. The files under `manifests/<version>/patches/` are only one
format (PrismLauncher / MultiMC patch JSON). Any launcher can use the same
artifacts by following the steps below.

## 1. Get the native runtime

```sh
python scripts/fetch_runtime.py --out-dir dist
```

Use `dist/runtime/bin/javaw.exe` as the Java executable. It must report
`os.arch = aarch64`.

## 2. Get the libraries and mods

```sh
python scripts/fetch_artifacts.py --minecraft 1.8.9 --out-dir dist/artifacts
python scripts/fetch_artifacts.py --minecraft 1.12.2 --out-dir dist/artifacts
```

This downloads every LWJGL 3 jar, the launch-layer jars and the 1.12.2 mods,
checks each SHA-256, and writes `classpath.txt`, `jvm-args.txt` and
`main-class.txt`.

## 3. Create a Forge instance

Create a normal Minecraft instance with Forge:

- 1.8.9: Forge 11.15.1.2318
- 1.12.2: Forge 14.23.5.2860

## 4. Point the launcher at the ARM64 runtime

Set the Java path to `dist/runtime/bin/javaw.exe`. Enable "skip Java
compatibility checks" if the launcher has that option.

## 5. Set the main class

- 1.8.9: `lol.trq.lazarus.launch.Lazarus`
- 1.12.2: `com.gtnewhorizons.retrofuturabootstrap.Main`

## 6. Add the JVM arguments

Paste the contents of `jvm-args.txt` into the launcher's JVM arguments field.
These include the G1 tuning flags and, for 1.12.2, the lwjgl3ify `--add-opens`
arguments.

## 7. Add the libraries to the class path

Add every jar listed in `classpath.txt` to the instance class path. If the
launcher has no class path field, put those jars in the instance `libraries`
folder in the same relative paths as under `dist/artifacts/<version>/libraries`.

LWJGL 3 loads its own native DLLs from the class path. Keep the
`natives-windows-arm64` jars on the class path. Do not add x64 natives.

## 8. Add the mods (1.12.2 only)

Copy the two jars from `dist/artifacts/1.12.2/mods/` into the instance `mods`
folder:

- `lwjgl3ify-1.0.1.jar`
- `mixinbooter-12.8.jar`

## 9. Verify

Start the game, then check Task Manager → Details → Platform for `javaw.exe`.
It must say `ARM64`. If it says `x64`, the launcher is still using its own
Java or an x64 runtime.

## PrismLauncher / MultiMC shortcut

For PrismLauncher or MultiMC, copy `manifests/<version>/patches/*.json` into
`instances/<name>/patches/` instead of steps 5-7. The patch files contain the
same values with pinned URLs and SHA-1 hashes.

## Inspect the profile

```sh
python scripts/launch_config.py --minecraft 1.8.9
python scripts/launch_config.py --minecraft 1.12.2 --format json
```
