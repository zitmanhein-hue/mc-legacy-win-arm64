# Performance notes

No FPS number in this file was measured by this repository. CI cannot start the game (no GPU on the hosted ARM64 runner). Treat the flags below as a tested-for-validity starting point: the JVM accepts them on native ARM64 (checked in `build-runtime.yml`), and they target the known causes of frame-time spikes and input delay. Measure on your own device.

## JVM flags (`config/jvm-args.json`)

```text
-Xms1G -Xmx4G
-XX:+UseG1GC -XX:+ParallelRefProcEnabled -XX:MaxGCPauseMillis=20
-XX:+UnlockExperimentalVMOptions -XX:+DisableExplicitGC -XX:+AlwaysPreTouch
-XX:G1NewSizePercent=30 -XX:G1MaxNewSizePercent=40 -XX:G1HeapRegionSize=8M
-XX:G1ReservePercent=20 -XX:G1HeapWastePercent=5 -XX:G1MixedGCCountTarget=4
-XX:InitiatingHeapOccupancyPercent=15 -XX:G1MixedGCLiveThresholdPercent=90
-XX:G1RSetUpdatingPauseTimePercent=5 -XX:SurvivorRatio=32
-XX:+PerfDisableSharedMem -XX:MaxTenuringThreshold=1
-Dfile.encoding=UTF-8
```

Why each group matters for frame times:

- **G1 with `MaxGCPauseMillis=20`.** G1 is the default collector of Java 21 and has short pauses on small heaps. A 20 ms target asks it to keep pauses under one frame at 50 FPS instead of accepting longer ones.
- **Large young generation (`G1NewSizePercent=30`, `G1MaxNewSizePercent=40`, `SurvivorRatio=32`, `MaxTenuringThreshold=1`).** Minecraft allocates many short-lived objects per frame. A large eden area collects them with fewer, shorter young collections instead of promoting them to the old generation, where later mixed collections would cost more.
- **`AlwaysPreTouch`.** Touches every heap page at startup. Startup is slower, but the game does not take page faults while the heap grows.
- **`PerfDisableSharedMem`.** Stops the JVM from writing the `hsperfdata` file. That file causes occasional stalls on Windows and is only used by monitoring tools.
- **`ParallelRefProcEnabled`.** Processes weak/soft references in parallel during GC.
- **`DisableExplicitGC`.** Ignores `System.gc()` calls from mods.
- **`InitiatingHeapOccupancyPercent=15`.** Starts the concurrent marking cycle early, so old-generation cleanup does not arrive as one long pause.

Tuning advice:

- **Heap size.** `-Xms1G -Xmx4G` suits most systems. If you have RAM to spare, use a larger heap and set minimum close to maximum, for example `-Xms4G -Xmx4G` with `AlwaysPreTouch`. Stay below 32 GB so compressed oops stay on (the JVM default).
- **Prism's memory setting.** Prism also passes memory arguments. If Prism overrides the values from the patch, set the same numbers in Prism's Java settings (see `docs/INSTALL.md`, troubleshooting).
- **Very large heaps / heavy modpacks.** Consider generational ZGC instead of the G1 flags: keep `-Xms`/`-Xmx`, remove the G1 flags and add `-XX:+UseZGC -XX:+ZGenerational` (Java 21). ZGC has sub-millisecond pauses but uses more CPU and memory. Compare on your device.
- **Do not add** `-XX:TieredStopAtLevel=1` (slower steady-state rendering), `-XX:+UseLargePages` (needs the `SeLockMemoryPrivilege` Windows right, otherwise the JVM fails or ignores it), or x64-only flags.
- **ARM64 notes.** Compressed oops and compressed class pointers are on by default on Windows AArch64. Tiered compilation (C1 then C2) is on by default and is the right choice for steady FPS. No ARM64-specific flag is required.

After any edit, run `python scripts/generate_manifests.py`, then copy the updated `zz-mc-legacy-win-arm64.json` into the instance, or re-run `python scripts/verify_repo.py --online`.

## Input latency and frame pacing

- **V-Sync off for the lowest input latency.** In Minecraft video settings, turn V-Sync off and set an FPS limit at about 2x your display refresh rate (for example 120 FPS on a 60 Hz screen). This keeps the present queue short without letting the GPU run flat out.
- **V-Sync on for the most even frame times.** With V-Sync on, frames wait for the display, so input latency is up to one refresh interval higher. Choose one; do not use driver-forced V-Sync on top of the in-game setting.
- **GLFW swap interval.** LWJGL 3 uses GLFW for the window and swap control. The in-game V-Sync option controls the swap interval.
- **Window mode.** Test borderless windowed and exclusive fullscreen. Some ARM64 GPU drivers handle flip presentation differently for each. Keep whichever gives lower latency in your measurement.
- **Power and thermals.** Use the Windows power mode "Best Performance" and plug in the charger. Frame-time spikes on thin ARM64 laptops are often thermal or power-limit related, not GC related.

## Graphics driver

- Minecraft uses OpenGL. Check which OpenGL driver your ARM64 GPU uses: the GPU vendor's native ARM64 OpenGL driver is the direct path.
- If OpenGL is only available through a D3D12 translation layer supplied by the GPU driver, the path is still pure ARM64 (no x64 emulation), but the extra translation can add frame time. Nothing in this repository can avoid that; the manifests only make sure the Java side is native.
- Remove or avoid overlay tools and screen recorders that inject x64 DLLs into the process; they would reintroduce x64 code into the game process. Check Task Manager's Platform column if unsure.

## How to measure

1. **Frame time, not just FPS.** Use Microsoft PresentMon or a frame-time overlay to record per-frame times. Look at the 99th percentile and the worst frames, not only the average FPS.
2. **In-game FPS.** The F3 debug screen shows FPS. Compare scenes: standing still, flying through generated chunks, and a busy base.
3. **Input latency.** Compare a quick mouse flick or key press before and after a change (V-Sync off, heap change). PresentMon shows display latency for the presented frame.
4. **Change one thing at a time.** Record the flag set, runtime version, LWJGL version, GPU driver version and Minecraft settings with each result.
