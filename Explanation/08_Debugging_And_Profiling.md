# 08 · Debugging And Profiling: GCBudget

**Rule:** every command, switch and console variable here was checked in the UE 5.8.4 source, and cites where it is parsed or defined (relative to `Engine/Source/` unless stated). The project's own instruments come first, then the engine's. **Current to:** the end of Phase 5 (written in Phase 6). Phase 2's measurement notes are in [Phase2_Raw_Notes/B_measurement.md](Phase2_Raw_Notes/B_measurement.md).

---

## 1. The project's own instruments

| Instrument | What it shows | Explained in |
|---|---|---|
| **Telemetry CSV stats** (category `GCBudget`) | Per frame: `BracketMs` (the time around the engine's GC call), `GCFrame`, `CycleStarts`, `CyclePauseMs`, `UObjects`. Switch them off with `gcb.Telemetry 0` | `05` B1–B2; `02` §4.1 |
| **Workload CSV stats** (category `GCBWorkload`) | Per frame: `Items`, `Expired`, `UpdateMs`, `UpdateNsPerItem`, `ProbeNsPerLookup`, `ProbeErrors`, `GCTrigger` (the request frame), `ClusterMs` (U1's rebuild); the events `BenchStart` and `BenchEnd` | `05` C8 |
| **The director's log** (`LogGCBBench`) | Every GC variable it set or recorded, with the old value; the run description; "Populated N items in X ms"; both struct element sizes; `BenchStart` and `BenchEnd` with their frames; the report path with its checksum and probe errors. **A rejected run logs an `Error` saying why** (unknown configuration, items out of range, U1 without the director's cadence…) and stays idle | `05` C8 |
| **The run report** (`Saved\GCBRuns\<tag>.json`) | Settings, frame counters, GC requests against the cycles seen inside and outside the bracket, cluster rebuilds and the largest cluster's member count (`cluster_objects_max`: at most 1,024 in a correct U1 run), expiries, probe totals, the checksum | `05` C8 |
| `Tools\check_batch.py <batch>` | Offline checks of a recorded batch: cycle cadence, the engine's cycle count, pauses only on cycle frames, the report's counters, the GC settings in the log, the UObject range, `ClusterMs` and GameThreadTime on request frames. Exit 1 if anything fails | `05` D5 |
| `Tools\validate_bracket.py --label <label>` | The bracket against Insights' own GC timer, frame by frame, with both alignments checked (`--reuse-export` reruns the comparison without Insights) | `05` D6; `09` S2-6 |
| `Tools\csv_stats.py --selftest` | The statistics against hand-worked values, the hitch rule included | `05` D3 |

## 2. The CSV profiler

| Item | Use here | Source |
|---|---|---|
| `-csvStartOnEvent=BenchStart`, `-csvStopOnEvent=BenchEnd` | Start and stop a capture on a named `CSV_EVENT`, whatever its category | `Runtime/Core/Private/ProfilingDebugging/CsvProfiler.cpp:5081, 5090` |
| Output folder | `<Saved>\Profiling\CSV\`; the runner moves each file to `Benchmarks\Raw` | `CsvProfiler.cpp:4741` |
| The `FrameTime` column | **The previous frame's duration**: measured at the start of a frame, after the frame-rate wait (unless `csv.UseLegacyFrameTime 1`). Attribute work per frame with GameThreadTime, or read the next row | `CsvProfiler.cpp:150–155, 4369–4390`; `09` S6 |
| The engine's GC columns | `GC/Count` (a cross-check of our cycle count); `Exclusive/GameThread/GarbageCollection` (partial: Pre, gather, cluster dissolving and Post fall outside it, `07` §2) | `Runtime/CoreUObject/Private/UObject/GarbageCollection.cpp:80, 5674` |
| The CSV event `GC` | Fired by every reachability pass: the first one and each incremental slice (U2) | `GarbageCollection.cpp:5650, 5660` |

## 3. Unreal Insights

| Item | Use here | Source |
|---|---|---|
| `-trace=default,counters -tracefile="<path>.utrace"` | Writes a trace to a file; `counters` is needed for the 5.8 "UObject Count" counter. **Never together with `-traceautostart=0`**, which blocks a requested trace | `Runtime/Core/Private/ProfilingDebugging/TraceAuxiliary.cpp:1952, 2000, 2017–2021`; the counters channel `:138` |
| `Trace.Start`, `Trace.File`, `Trace.Stop` (console) | Start, start to a file and stop tracing at run time. `Trace.Stop` before quitting is the first thing Phase 7 tries against exit 777003 | `TraceAuxiliary.cpp:1837, 1846, 1856` |
| The `ConditionalCollectGarbage` timer | Wraps the engine's GC call exactly, once per frame: the trace-side twin of our bracket | `Runtime/Engine/Private/LevelTick.cpp:1969` |
| The region `GarbageCollection` | One span per cycle, from its start to the end of its purge, across frames | `GarbageCollection.cpp:5716, 4876, 5959` |
| The "UObject Count" counter | The live object count, from the world tick | `LevelTick.cpp:105, 1973` |
| A headless export | `UnrealInsights.exe -OpenTraceFile=<trace> -AutoQuit -NoUI -ExecOnAnalysisCompleteCmd="@=<file>"`, the file holding `TimingInsights.ExportTimingEvents "<csv>" -columns=… -threads=GameThread -timers=ConditionalCollectGarbage`. **Forward slashes in the path**: the command reads it with escapes on | `Developer/TraceInsights/Private/Insights/TimingProfiler/TimingProfilerManager.cpp:802, 817–818`; `…/Insights/InsightsManager.cpp:1089–1100` |

## 4. GC console variables, commands and logs

| Name | Kind | Use here | Source |
|---|---|---|---|
| `-NoVerifyGC` / `-VERIFYGC` | switches | Set `gc.VerifyAssumptions` from the command line: off for every timed run, on for the cluster check (`run_bench.py --verify-gc`) | `Runtime/CoreUObject/Private/UObject/Obj.cpp:5915–5944` |
| `gc.TimeBetweenPurgingPendingKillObjects` | cvar | The engine's GC timer; the director parks it at 3600 s and triggers cycles itself. It must stay > 0 | `05` C8; `Runtime/Engine/Private/UnrealEngine.cpp:2284` |
| `gc.AllowIncrementalReachability`, `gc.IncrementalReachabilityTimeLimit` | cvars | U2's incremental reachability and its slice | `GarbageCollection.cpp:304, 312` |
| `gc.AllowParallelGC` | cvar | Recorded in every capture | `GarbageCollection.cpp:4720` |
| `gc.CreateGCClusters`, `gc.MinGCClusterSize` | cvars | Clustering on or off (U1 refuses to cluster when off) and the smallest cluster kept | `Runtime/CoreUObject/Private/UObject/UObjectClusters.cpp:28, 45`; `Config/BaseEngine.ini:1752–1753` |
| `gc.ListClusters [Hierarchy]` | command | Dumps every cluster, and with `Hierarchy` every member: how to see U1's pages as clusters | `UObjectClusters.cpp:569` |
| `gc.FindStaleClusters`, `gc.DumpRefsToCluster Root=<name>` | commands | Clusters nothing references; everything that references a cluster's objects | `UObjectClusters.cpp:575, 581` |
| `gc.DumpAnalyticsToLog 1` | cvar | At the end of each GC, the engine's own phase totals (reachability, gather, unhash, destroy; object and cluster counts) | `GarbageCollection.cpp:377`; `Runtime/CoreUObject/Private/UObject/ReachabilityAnalysisState.cpp:83–107` |
| `gc.CollectGarbageEveryFrame` | cvar | A GC every frame: a stress test for references the GC can't see. Never in a timed run | `UnrealEngine.cpp:1767` |
| `obj gc` | command | A collection now | `UnrealEngine.cpp:9340` |
| `obj list class=GCBItemObject [-countsort]` | command | Counts and memory of the live objects of a class: U0's items, pages and definitions | `UnrealEngine.cpp:9607, 9879` |
| `stat GC` | command | The engine's GC stat group | `Runtime/CoreUObject/Public/UObject/GarbageCollection.h:38` |
| `-LogCmds="LogGarbage Log"` | switch | `LogGarbage` defaults to Warning. At Log level each cycle prints "Collecting garbage", "… ms for Verify GC Assumptions", "GC Reachability Analysis total time …", "… ms for Gather Unreachable Objects …", "… ms for dissolving GC clusters", "… ms for unhashing unreachable objects …" and "GC purged …". `Verbose` adds the mark phase and each incremental purge slice. The lines cost game-thread time inside GC, so only diagnostic batches use them (Phase 8's drill-downs) | `GarbageCollection.h:37`; `Runtime/Core/Private/Logging/LogSuppressionInterface.cpp:519–540`; `GarbageCollection.cpp:5780, 5817, 6077, 5425, 5861, 6341, 5234, 4568, 5225` |
| `-LLM`, `-LLMCSV` | switches | Low-level memory tracking (tags `UObject`, `GC`), with its own CSV | `Runtime/Core/Private/HAL/LLM/LLM.cpp:2318, 2324` |

## 5. Crash reporting, for exit 777003

| Switch | What it does in 5.8.4 | Source |
|---|---|---|
| `-crashreports` | Sets `GAlwaysReportCrash` | `Runtime/Launch/Private/Windows/LaunchWindows.cpp:216` |
| `-nocrashreports` | Skips submitting **ensure** reports only. It doesn't stop the crash-reporting thread, the one that exits with 777003, so it can't test that cause | `Runtime/Core/Private/Misc/AssertionMacros.cpp:607, 666`; `Runtime/Core/Private/Windows/WindowsPlatformCrashContext.cpp:1300–1345` |
| `-unattended` | No error dialogs | `LaunchWindows.cpp:211–214` |

## 6. Recipes for this project

| Symptom | First step | Then |
|---|---|---|
| A run has no report | The log's `LogGCBBench: Error` line says which setting was rejected | Fix the command line; nothing was measured |
| Checksums differ between configurations | `check_batch.py` on the batch: are the frame counts equal? | The same frames but a different checksum is a store bug: run U0 and the suspect store with the same seed and compare the reports' expiry counts |
| A crash or garbage values in U1 | A `-VERIFYGC` run (`run_bench.py --verify-gc --configs U1`) | `gc.ListClusters Hierarchy` in an editor session: is every live item a member of its page's cluster? (`07` §5) |
| Probe errors > 0 | The report's `probe_errors`, with `probe_stale` and `probe_resolved` | A resolved reference to the wrong item is a handle or weak-pointer bug (`05` B3, C5) |
| U1's rebuild cost grows much faster than N | The report's `cluster_objects_max`: is it above 1,024? | A cluster has absorbed its root's owner (`07` §2). `gc.ListClusters` shows how many clusters really exist |
| A hitch that isn't in the GC bracket | GameThreadTime and `ClusterMs` in the **same** row | U1's rebuild runs in the director's tick, outside the bracket (`09` S6) |
| The bracket and Insights disagree | `validate_bracket.py --label <traced batch>` | Check the alignment flags first, then the "other frames" overhead against the floor |
| Exit 777003 on a traced run | The log: did it reach "Log file closed"? Is there a `Saved\Crashes` folder? | Phase 7's investigation (`09`) |

## 7. Showcase media: how the real-time capture was checked (Stage B, 2026-12-21; media only)

Nothing in this section is a result of the project. These are checks that the **recording** is honest and smooth. The numbers on screen in the gameplay video are each run's own and are labelled illustrative; every number in a caption or on a card is from 09.

**Why a real-time capture at all.** Movie Render Queue frames contain no `stat` display and no on-screen messages (06 §33), and a GC pause only shows as time. So `stat unit`, its graph and the director's status lines exist only in a recording of the packaged Showcase build (`Build_Showcase\`, packaged by `package_showcase.bat`, queue job `20261221_194721_32df47`, 88.8 s, "0 error(s), 0 warning(s)"; the bench package `Build\` is not used and not changed).

**The probe.** `capture_gameplay.py --config <cfg> --probe` runs the same command as a take with the CSV profiler on: 2,400 frames, the first 600 left out, so 1,800 frames (30 s) per run, 15 of them GC request frames. A frame is a request frame when the bench's own CSV column `GCBWorkload/GCTrigger` is set (05 C8), so the split is the workload's, not a guess. 100,000 items, a GC request every 120 frames, `t.MaxFPS 60`, 1920×1080.

**Probe 1, the Showcase as built** (queue jobs `20261221_195155_121ae3` U0, `20261221_195059_48f24c` U1, `20261221_195254_1e7ad1` S0):

| Config | Normal frames: frame median / p99 | GPU median / p99 | Request frames: frame median / max | Request frames: game thread median | Frames over 25 ms |
|---|---|---|---|---|---|
| U0 | 16.66 / 18.03 ms | 12.79 / 18.03 ms | 22.62 / 24.83 ms | 7.79 ms | 0 |
| U1 | 16.66 / 18.24 ms | 11.50 / 16.93 ms | 41.22 / 43.76 ms | 25.90 ms | 15 (all 15 request frames) |
| S0 | 16.66 / 19.28 ms | 13.18 / 17.93 ms | 19.33 / 20.07 ms | 4.38 ms | 0 |

- Normal frames hold 60 fps in all three, but the GPU's p99 (17–18 ms) is at the edge of the 16.7 ms frame, so a take would show GPU misses unrelated to the GC.
- **The order of the request frames matches the bench** (S0 < U0 < U1, with U1's cluster rebuild in the request frame; 09 S6 and the U1 fix). The values are not the bench's: this is the packaged Showcase build with a full scene, one run each, not pinned to cores.

**Probe 2, lower render cost for this process** (`--cvars r.Shadow.Virtual.Enable=1,sg.GlobalIlluminationQuality=2,sg.ReflectionQuality=2,sg.ShadowQuality=2`; jobs `20261221_200517_8d3619` U0, `20261221_203041_7e519e` S0):

| Config | Normal frames: frame median / p99 | GPU median / p99 | Request frames: frame median / max | Request frames: game thread median | Frames over 25 ms |
|---|---|---|---|---|---|
| U0 | 16.65 / 17.82 ms | 5.98 / 8.09 ms | 22.27 / 23.30 ms | 8.02 ms | 0 |
| S0 | 16.66 / 17.62 ms | 6.27 / 9.17 ms | 19.67 / 21.12 ms | 4.66 ms | 0 |

- The GPU now has half the frame to spare, so a held frame in the take is the game thread's (the GC request frame), not the GPU's. U1 was not probed again: its request frames are game-thread bound (25.9 ms of game thread in Probe 1), which the render settings don't change.
- **These four settings are the takes' only render changes**, set with `-dpcvars=` for that process (05 S8). The 4K cinematic frames use the project's own settings, so the gameplay video's shadows and GI differ slightly from the film's.

**The takes** (`capture_gameplay.py --config <cfg> --cvars … --wait-cycles 5`, jobs `20261221_203646_07fc4d` U0, `20261221_203733_e08d06` U1, `20261221_203819_16b63a` S0, each about 46 s). Each take waits for five logged GC cycles, so all three record the same part of the camera path; then 21 s of the window are recorded with Windows Graphics Capture at the display's 165 Hz. The CSV profiler is off in a take. **Nothing else ran on the machine during the final takes:** two earlier sets of takes were discarded: the first was recorded at the project's render settings, with S0 on another part of the path (43–51 game frames per real second), the second while image scripts ran (07, 09 Stage B).

**Verified on the files** (`make_videos.py retime` → `take_<cfg>_60.json`; `gameplay` → `gameplay_repeats.json`):

| Take | Captured frames | Game frames written (19.5 s) | Game frames per real second | Gaps between presented frames: mean / p99 / max | Output frames held |
|---|---|---|---|---|---|
| U0 | 1,241 | 1,161 | 58–61 | 16.80 / 31.0 / 42.0 ms | 9 |
| U1 | 1,224 | 1,145 | 56–61 | 17.03 / 36.0 / 49.0 ms | 25 |
| S0 | 1,243 | 1,163 | 57–60 | 16.77 / 31.0 / 37.0 ms | 7 |

- **U1's holds are its GC frames.** Its request frames take about 40 ms (Probe 1), two and a half 60 Hz slots, so the frame before stays up; that is what the video is meant to show, and `stat unit`'s graph shows the same spikes.
- Finished file `GCBudget_Gameplay_1080p60.mp4` (1920×1080, 60 fps, 57.5 s): **36 repeated frames of 3,329 checked (1.08 %), longest run 2.** Per take: U0 8 of 1,110 (0.72 %), U1 23 of 1,110 (2.07 %), S0 5 of 1,110 (0.45 %). The rule (under 2 %, no run of 3) holds for the file; the U1 part alone is just over 2 % because of its real hitches, and is shown as they were.
- Labels and on-screen values checked on frames at 5, 14.5, 24, 33.4, 43 and 52 s: each take's label matches the config in the director's status line, and U1's graph shows the spikes.

**How to repeat it.** Package the Showcase (`package_showcase.bat`, through the queue), then `capture_gameplay.py --config <cfg> --probe --cvars …` through the queue and read the `PROBE` line; then the same without `--probe` and with `--wait-cycles 5`, on an otherwise idle machine; then `make_videos.py retime` and `gameplay`.
