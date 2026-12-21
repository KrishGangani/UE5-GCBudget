# 05 · Line By Line Code Explanation: GCBudget

**Rule:** every file in `GCBudget\` and `Tools\` is explained here, line by line. Phase 5 wrote these notes step by step; Phase 6 consolidated them into **one pass over the final code**, ordered by area. The history of each design choice (what review found, what changed and when) stays in the rows as *found in review* notes, and in full in `03` and `09`.

| Part | Area | Files |
|---|---|---|
| A | Project, build rules and config | `.uproject`, two `Target.cs`, two `Build.cs`, two module `.cpp`, `.uplugin`, three config `.ini` |
| B | The plugin `GCBudgetCore` | `GCBudgetTelemetrySubsystem.h/.cpp`, `GCBudgetHandle.h/.cpp`, `Private/Tests/GCBudgetHandleTests.cpp` |
| C | The game module `GCBudget` | `GCBItemDef.h`, `GCBWorkload.h/.cpp`, `GCBItemObject.h`, `GCBItemStore.h/.cpp`, `GCBObjectItemStore.h/.cpp`, `GCBStructItemStores.h/.cpp`, `GCBBenchmarkSubsystem.h/.cpp`, `Private/Tests/GCBStoreTests.cpp` |
| D | The tools | four `.bat` scripts, `cpu_affinity.py`, `csv_stats.py`, `run_bench.py`, `check_batch.py`, `validate_bracket.py`, `check_citations.py`, `make_charts.py` |
| N | The Showcase director (media only, Stage B) | `GCBShowcaseDirector.h/.cpp` |
| S | The Showcase media pipeline (media only, Stage B) | `Tools\fetch_assets.py`, `Tools\annotate.py`, `Tools\fiverr_kit.py`, `Tools\showcase\*`, one line of `Tools\package.bat` |

Engine facts cite `File:line` in UE 5.8.4, relative to `Engine/Source/` unless stated.

---

## Part A · Project, build rules and config

### A1. `GCBudget.uproject`: the project descriptor

```json
{
	"FileVersion": 3,
	"EngineAssociation": "5.8",
	"Category": "",
	"Description": "P04 GCBudget: garbage-collection-aware gameplay data (UE 5.8.4 portfolio project).",
	"Modules": [ { "Name": "GCBudget", "Type": "Runtime", "LoadingPhase": "Default" } ],
	"Plugins": [
		{ "Name": "GCBudgetCore", "Enabled": true },
		{ "Name": "AndroidFileServer", "Enabled": false }
	]
}
```

| Line | What it does, and why |
|---|---|
| `"FileVersion": 3` | The descriptor schema version. 3 is what Epic's 5.8 `TP_Blank` template uses (`Templates/TP_Blank/TP_Blank.uproject`). A wrong value makes the editor refuse or upgrade the file |
| `"EngineAssociation": "5.8"` | Tells the launcher and the "Generate project files" shell action which installed engine opens the project. A launcher build is identified by its version string. The template leaves it blank, which makes double-clicking the file prompt for an engine |
| `"Category"`, `"Description"` | Shown in the project browser. Cosmetic |
| `"Modules"` | Every C++ module the **project** owns. UnrealBuildTool compiles exactly these, plus plugin modules |
| `"Name": "GCBudget"` | The module name. It must match the folder `Source\GCBudget\` and the class in `GCBudget.Build.cs`. Module names are unique per project (UBT keys them in one dictionary, `research/04` §0) |
| `"Type": "Runtime"` | Built into game **and** editor targets. *Alternative:* `Editor` (editor-only), which would leave the benchmark code out of packaged builds, and packaged builds are the only ones this project measures |
| `"LoadingPhase": "Default"` | Loads after engine startup and before the first world exists. That is early enough for the module's classes (the world subsystems in Phase 5) to be registered before the map loads |
| `"Plugins"` / `"GCBudgetCore"` | Enables the project's own plugin explicitly. The plugin is `EnabledByDefault`, so it would load anyway; stating it keeps the dependency visible in one place |
| `"AndroidFileServer"`, `"Enabled": false` | Turns **off** an engine plugin that is `EnabledByDefault` (`Engine/Plugins/Runtime/AndroidFileServer/AndroidFileServer.uplugin:15`). Its editor module (`AndroidFileServerEditor`, :25–26) writes a settings section with a **random `SecurityToken`** into `Config\DefaultEngine.ini` the first time the editor binary runs, which happened in the first Phase 4 smoke run (`09` F-3a). A security token must not reach a public repository, and this project never deploys to Android, so the plugin is disabled and the section deleted (a portfolio-wide rule since 2026-11-21) |
| *Not included:* `ModelingToolsEditorMode` | The template enables this editor-only plugin. This project authors no meshes, so it is left out |

### A2. `Source\GCBudget.Target.cs` and `GCBudgetEditor.Target.cs`: build targets

```csharp
using UnrealBuildTool;

public class GCBudgetTarget : TargetRules
{
	public GCBudgetTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Game;
		DefaultBuildSettings = BuildSettingsVersion.V7;
		IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_8;
		ExtraModuleNames.Add("GCBudget");
	}
}
```

| Line | What it does, and why |
|---|---|
| `// P04 GCBudget - game target …` | A one-line header comment saying which target this file defines |
| `using UnrealBuildTool;` | Target files are **C#**, compiled by UBT itself, not by the C++ compiler. This brings `TargetRules`, `TargetType` and the version enums into scope |
| `public class GCBudgetTarget : TargetRules` | UBT finds targets by class name `<Name>Target`, so this class defines the target `GCBudget`. That is why `build.bat GCBudget …` works |
| `(TargetInfo Target) : base(Target)` | UBT passes in the platform, configuration and architecture being built; the base constructor stores them |
| `Type = TargetType.Game` | A standalone game executable with no editor code: the target that gets packaged and measured. The editor file uses `TargetType.Editor`, which builds DLLs loaded by `UnrealEditor.exe` |
| `DefaultBuildSettings = BuildSettingsVersion.V7` | Opts into the newest default build settings. `V7` is `Latest` in 5.8.4 (`Programs/UnrealBuildTool/Configuration/Rules/TargetRules.cs:170, 177`). Older values keep older defaults for compatibility |
| `IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_8` | Uses 5.8's header include order, also `Latest` (`TargetRules.cs:235, 242`). Pinning it means an engine upgrade doesn't silently change what our code includes |
| `ExtraModuleNames.Add("GCBudget")` | Tells the target which project module to build (`TargetRules.cs:2819`). Plugin modules come in through the plugin system |

**Why two target files?** The editor and a packaged game are different executables with different module sets, so UBT needs one target rule for each. The editor target is needed even though nothing is measured in the editor: the cook step runs the editor binary (`UnrealEditor-Cmd`), which loads the project's modules.

### A3. `Source\GCBudget\GCBudget.Build.cs`: the game module's build rules

```csharp
public class GCBudget : ModuleRules
{
	public GCBudget(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		// GCBudgetCore is public: a public header (GCBStructItemStores.h) includes its GCBudgetHandle.h.
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "GCBudgetCore" });
	}
}
```

| Line | What it does, and why |
|---|---|
| The two header comments | Say what this module is for, and the dependency rule (game → plugin, never the reverse, `02` §3) |
| `class GCBudget : ModuleRules` | The class name **must equal the module name**; UBT maps each `*.Build.cs` to its module by it |
| `ReadOnlyTargetRules Target` | A module can read target settings (platform, configuration) but not change them, so module rules can't fight each other |
| `PCHUsage = UseExplicitOrSharedPCHs` | Use a **shared precompiled header** from the engine unless the module names its own (`Rules/ModuleRules.cs:220`). The build log shows it: `SharedPCH.Engine.Project…` for the game target, `SharedPCH.UnrealEd.Project…` for the editor. Precompiled headers make each `.cpp` compile faster. *Rejected:* `NoPCHs` (slow), a private PCH (unneeded for a small module) |
| `PublicDependencyModuleNames …` | Modules whose **headers our public headers will include**. Phase 5's public headers declare UObjects and world subsystems, so `Core` (containers, strings), `CoreUObject` (UObject, reflection, GC) and `Engine` (worlds, subsystems) are public |
| `GCBudgetCore` in `PublicDependencyModuleNames` | **Rule of thumb: private unless a public header needs it.** Until S4 only `.cpp` files used the plugin, so it was private. Since S5 a public header, `GCBStructItemStores.h`, includes the plugin's `GCBudgetHandle.h`, so the dependency is public (C6). Over-using public dependencies spreads include paths and slows builds |
| *Not included:* `InputCore`, `EnhancedInput` | The template adds them, but this project reads no player input in code. The dependency list stays honest |

### A4. `Source\GCBudget\Private\GCBudgetModule.cpp`

```cpp
#include "Modules/ModuleManager.h"
IMPLEMENT_PRIMARY_GAME_MODULE(FDefaultGameModuleImpl, GCBudget, "GCBudget");
```

| Line | What it does, and why |
|---|---|
| `// P04 GCBudget - primary game module registration.` | Header comment |
| `#include "Modules/ModuleManager.h"` | Declares `IMPLEMENT_PRIMARY_GAME_MODULE` and `FDefaultGameModuleImpl`. Include the specific header, not a giant one ("include what you use") |
| the comment above the macro | Says why no custom module class exists |
| `IMPLEMENT_PRIMARY_GAME_MODULE(…)` | Generates the module's entry point (`Runtime/Core/Public/Modules/ModuleManager.h:1094–1136`). In a **monolithic** (packaged) build it also defines `GInternalProjectName` from `UE_PROJECT_NAME`, which UBT passes in from the `.uproject`, and `GIsGameAgnosticExe = false` (:1100–1104). It then expands to `IMPLEMENT_MODULE`, which in monolithic builds creates a static `FStaticallyLinkedModuleRegistrant` (:946–951) and in modular (editor) builds a `FModuleInitializerEntry` whose function returns `new ModuleImplClass()` (:955–969). **Primary** means "the project's main game module"; a project needs at least one. *Without it:* the module never registers, and a packaged game has no project name to start from |
| `FDefaultGameModuleImpl` | An engine class with empty startup and shutdown that reports `IsGameModule() == true` (`ModuleManager.h:892–900`). We have no startup logic, so our own class would be an extra class with no reason |
| `GCBudget` | The module name; it must match the `.uproject` and `Build.cs`. The macro's static assert warns on a mismatch (:950, :968) |
| `"GCBudget"` | The old "game name" argument. **Ignored in 5.8**: the monolithic overloads name it `DEPRECATED_GameName`, and Epic's comment says specifying it "is no longer necessary" (:1094–1100). We pass the project name anyway, because the macro still takes three arguments |

**Why there is no `GCBudget.h`:** the template ships an empty module header that nothing includes. It adds nothing, so it is left out.

### A5. `Plugins\GCBudgetCore\GCBudgetCore.uplugin`: the plugin descriptor

| Field | Value | Why |
|---|---|---|
| `FileVersion`, `Version`, `VersionName` | 3, 1, "1.0" | The same schema as Epic's plugins in 5.8 (e.g. `Plugins/Runtime/SignificanceManager/SignificanceManager.uplugin:2`) |
| `FriendlyName`, `Description`, `Category` | "GC Budget Core", one sentence, "Performance" | Shown in the editor's Plugins window. The description says exactly what Phase 5 will put in it: GC telemetry and generational handles |
| `CreatedBy…`, `DocsURL`, `MarketplaceURL`, `SupportURL` | empty | Optional fields, kept so the file has the standard shape. No links are published from a portfolio plugin |
| `EnabledByDefault` | `true` | A project that copies the plugin gets it working without editing its `.uproject`. Epic's own optional plugins use `false`, because they ship with every project; ours is copied in on purpose |
| `CanContainContent` | `false` | Code only. Saying so avoids an empty content mount point |
| `IsBetaVersion`, `IsExperimentalVersion` | `false`, `false` | No warning badge. That is honest for small, tested code, which still doesn't make it "production-ready" |
| `Installed` | `false` | Part of the project, not installed into the engine |
| `Modules[0]` | `GCBudgetCore`, `Runtime`, `Default` | One runtime module (it must exist in packaged builds) at the default phase |

### A6. `GCBudgetCore.Build.cs` and `Private\GCBudgetCoreModule.cpp`

- **`Build.cs`:** the same pattern as A3, with `Core`, `CoreUObject` and `Engine` **public**. Phase 5's public plugin headers declare a USTRUCT handle (`CoreUObject`) and a `UWorldSubsystem` (`Engine`), so any module that includes them needs those include paths. The header comment repeats the dependency rule: the plugin must never depend on a game module.
- **`IMPLEMENT_MODULE(FDefaultModuleImpl, GCBudgetCore);`** is the non-primary version of A4: an ordinary module entry point (`ModuleManager.h:943–969`). `FDefaultModuleImpl` is the empty default implementation (:884–886).

The build log line `[Adaptive Build] Excluded from GCBudgetCore unity file: GCBudgetCoreModule.cpp` is normal. UBT compiles files that git reports as changed on their own instead of inside the "unity" batch file, to speed up iteration ("Using 'git status' to determine working set for adaptive non-unity build", in the same log).

### A7. `Config\DefaultEngine.ini`

| Section / key | Why |
|---|---|
| Header comments | Say that benchmark-relevant keys restate engine defaults on purpose |
| `GameMapsSettings: GameDefaultMap / EditorStartupMap = /Engine/Maps/Templates/Template_Default` | A shipped engine map with a floor and lights, so no map has to be authored and the project stays buildable from text files. The cook includes it automatically as the default map |
| `[/Script/Engine.Engine] bSmoothFrameRate=False, bUseFixedFrameRate=False` | Both are already the engine defaults. Restated so nobody can turn on smoothing or a frame cap without it showing in a diff; either would make frame time stop reflecting real work |
| `[SystemSettings] r.VSync=0` | Restated for the same reason: VSync makes Present wait for the monitor |
| `[/Script/Engine.GarbageCollectionSettings]` | The engine applies this section to the matching `gc.*` cvars at startup with project-setting priority (`Runtime/Launch/Private/LaunchEngineLoop.cpp:2820`) |
| `gc.TimeBetweenPurgingPendingKillObjects=61.1` | `BaseEngine.ini`'s value (`Engine/Config/BaseEngine.ini:1749`). In Phase 5 the director overrides it from code for every run (`02` §6); the restatement keeps the project's own baseline explicit |
| `gc.AllowParallelGC=True` | `BaseEngine.ini:1747`. Parallel reachability stays on in every configuration, as shipped (`01b` #6) |
| `gc.IncrementalBeginDestroyEnabled=True` | `BaseEngine.ini:1751`. Destruction is time-sliced, 2 ms per frame (`01b` #3) |
| `gc.CreateGCClusters=True` | `BaseEngine.ini:1752`. Must stay on, or U1's `CreateCluster` asserts (`Runtime/CoreUObject/Private/UObject/UObjectClusters.cpp:929`) |
| `gc.AssetClustreringEnabled=False`, `gc.ActorClusteringEnabled=False` | `BaseEngine.ini:1754–1755` (the misspelling "Clustrering" is the engine's own cvar name). Automatic clustering of loaded assets and levels stays off, so the only clusters in the project are the ones U1 creates |
| `gc.AllowIncrementalReachability=0`, `gc.AllowIncrementalGather=0` | Not in `BaseEngine.ini`; these are the C++ defaults (`Runtime/CoreUObject/Private/UObject/GarbageCollection.cpp:302, 318`). Restated because U2 turns the first one on from code, and the baseline must be visibly off |
| `RendererSettings`, `WindowsTargetSettings` | DX12 with Shader Model 6, virtual shadow maps, no static lighting, as in Epic's 5.8 template. Standard modern defaults, not benchmark choices |
| *(removed)* `[/Script/AndroidFileServerEditor.AndroidFileServerRuntimeSettings]` | The engine's Android File Server editor module appended this section, with a random `SecurityToken`, on the first editor-binary run (`09` F-3a). It was **deleted before any commit**, and the plugin is disabled in the `.uproject` (A1) so it can't come back. Job 3 (`09` F-3c) confirms the file stays clean |

### A8. `Config\DefaultGame.ini` and `Config\DefaultInput.ini`

- **`DefaultGame.ini`** sets the project name and description shown by the engine. Nothing else is needed: the default map is cooked automatically, and the project has no content of its own.
- **`DefaultInput.ini`** sets only `DefaultPlayerInputClass=/Script/EnhancedInput.EnhancedPlayerInput` and `DefaultInputComponentClass=/Script/EnhancedInput.EnhancedInputComponent`, the two keys Epic's template sets for Enhanced Input.
  - *Why it exists:* the C++ defaults are the classic `UPlayerInput` and `UInputComponent` (`Runtime/Engine/Private/UserInterface/InputSettings.cpp:52–53`), and `BaseInput.ini` doesn't override them.
  - The Enhanced Input plugin is enabled by default. Its local-player subsystem then finds no Enhanced player-input object and warns at startup: "does not have a valid PlayerInput object. Failed to load user settings." (`Engine/Plugins/EnhancedInput/Source/EnhancedInput/Private/EnhancedInputSubsystems.cpp:116–119`).
  - The first Phase 4 smoke run showed exactly that warning; the file fixes it (`09` F-3a/F-3b).
  - The rest of the template's input file (axis configs, touch settings) is not needed: the project reads no input.

## Part B · The plugin `GCBudgetCore`: telemetry and handles

### B1. `GCBudgetTelemetrySubsystem.h` (public)

| Line(s) | What it does, and why |
|---|---|
| `#include "Engine/EngineBaseTypes.h"` | Declares `ELevelTick` (`Runtime/Engine/Classes/Engine/EngineBaseTypes.h:69`), the type of the world delegates' second parameter |
| `#include "Subsystems/WorldSubsystem.h"` | The base class `UWorldSubsystem` |
| `#include "GCBudgetTelemetrySubsystem.generated.h"` | UnrealHeaderTool's generated code for this header. It must be the **last** include |
| `#define UE_API GCBUDGETCORE_API` … `#undef UE_API` | 5.8's export convention (the reference project and Epic's 5.8 plugins use it). `GCBUDGETCORE_API` is `dllexport` while compiling this module and `dllimport` in modules that include the header. `#undef` at the end keeps the short name from leaking into other headers |
| `struct FGCBudgetFrameStats` | One frame's results as **plain data**: no UObject, no reflection, because it is only passed to C++ listeners and copied once per frame |
| `double BracketMs = -1.0` | The bracketed time, in ms. `double`, because `FPlatformTime::Seconds()` is double and a sub-millisecond value must not lose precision. **−1 means "not measured"**: the bracket opens only when actors tick (02 §12, limit 9), and a missing value must never look like 0 ms |
| `bool bGCFrame` | Whether this frame can contain GC work. The offline floor is computed from frames where this is false (01b §4) |
| `int32 CycleStarts` | `PreGarbageCollect` broadcasts in this frame. The engine fires that delegate once per cycle, not per incremental slice (`GarbageCollection.cpp:5724–5742`) |
| `double CyclePauseMs` | The engine's own timing of the blocking call (`GetLastGCDuration`), the per-cycle pause metric M1 |
| `int32 UObjects` | The live UObject count, the same value as 5.8's "UObject Count" trace counter (`LevelTick.cpp:1973`), because the CSV `ObjectCount` stat is compiled out (01b B-4) |
| `DECLARE_MULTICAST_DELEGATE_OneParam(FOnGCBudgetFrameStats, …)` | A native (C++-only) multicast delegate type. Native, not dynamic: no Blueprint binding is needed, and a native broadcast is a cheap list walk, not a reflection call |
| `UCLASS(MinimalAPI)` | Exports only what other modules need to *use* the class (`StaticClass`, so `GetSubsystem<UGCBudgetTelemetrySubsystem>()` works from the game module). The members marked `UE_API` are exported individually |
| `class UGCBudgetTelemetrySubsystem : public UWorldSubsystem` | One instance per world, created and destroyed with it. *Rejected:* an engine subsystem (there is no world tick to bracket), an actor (needs a map to place it), a tickable subsystem (a tick runs *inside* the frame, but the bracket must sit *around* the engine's GC call). The class comment also lists what else runs inside the bracket (async-trace finish, net-driver flushes, the FX and SpeedTree ticks, the CSV world counts): small and steady in this workload, removed as the floor, and checked against Insights' own timer |
| `GENERATED_BODY()` | Inserts the reflection boilerplate UHT generated for this class |
| `FOnGCBudgetFrameStats OnFrameStats` | The public event later steps (the demo overlay) can bind to. A plain member, not a `UPROPERTY`: native delegates aren't reflected |
| `GetLastFrameStats()`, `GetTotalCycleStarts()`, `GetCycleStartsOutsideBracket()` | Inline read-only accessors. The director's run report uses the two counters: cycles that started inside this world's bracket (they must equal the director's requests) and cycles that started elsewhere (map load, another world's tick, telemetry switched off) |
| `Initialize` / `Deinitialize` (`UE_API virtual … override`) | `USubsystem`'s lifetime hooks. The delegates are **global**, so binding happens once per subsystem and unbinding is mandatory. A missed `Remove` would leave a dangling `this` in a process-wide delegate |
| `DoesSupportWorldType` (protected) | Restricts creation to Game and PIE worlds. Protected in the base (`Runtime/Engine/Public/Subsystems/WorldSubsystem.h:61–66`), so the override is too |
| `HandlePostActorTick`, `HandleWorldTickEnd`, `HandlePreGarbageCollect`, `ResetFrame` (private) | The three callbacks, whose parameter lists match the delegate types exactly (`Runtime/Engine/Classes/Engine/World.h:4519, 4526`; `FSimpleMulticastDelegate`), and one helper that closes the bracket and clears the frame's scratch state |
| `FDelegateHandle …Handle` ×3 | What `Add…` returns; `Remove(Handle)` needs it to unbind precisely this binding |
| `double BracketStartSeconds = -1.0` | The clock value when the bracket opened; negative while it is closed |
| `bool bWorkPendingAtOpen`, `int32 CycleStartsThisFrame`, `int32 TotalCycleStarts`, `int32 CycleStartsOutsideBracket`, `FGCBudgetFrameStats LastFrame` | Per-frame scratch state and the run totals |

### B2. `GCBudgetTelemetrySubsystem.cpp`

| Line(s) | What it does, and why |
|---|---|
| Includes | `Engine/World.h` (`FWorldDelegates`, `UWorld`), `HAL/IConsoleManager.h` (the cvar), `HAL/PlatformTime.h` (the clock), `ProfilingDebugging/CsvProfiler.h` (CSV macros), `UObject/GarbageCollection.h` (`GetLastGCDuration`, `GarbageCollection.h:199`), `UObject/UObjectArray.h` (`GUObjectArray`, `UObjectArray.h:1674`), `UObject/UObjectGlobals.h` (the pending-work queries, `UObjectGlobals.h:979, 986, 1000`, and `FCoreUObjectDelegates`) |
| `#include UE_INLINE_GENERATED_CPP_BY_NAME(…)` | Compiles UHT's generated `.gen.cpp` into this file instead of separately, the 5.x pattern for faster builds |
| `CSV_DEFINE_CATEGORY(GCBudget, true)` | Creates the CSV category, enabled by default. Every stat below becomes a column `GCBudget/<Name>` (category prefix, no thread prefix for custom stats: `Runtime/Core/Private/ProfilingDebugging/CsvProfiler.cpp:2447–2457`) |
| `TAutoConsoleVariable<int32> CVarTelemetry(TEXT("gcb.Telemetry"), 1, …, ECVF_Default)` | A console variable owned by this file. `ECVF_Default`, not a cheat flag, so it can be set from config or the command line in any build. The `gcb.` prefix keeps the project's cvars apart from the engine's `gc.` ones |
| `IsGCWorkPending()` | True while the current cycle still owes work: an incremental reachability slice, unhashing or purging. Those three queries are exactly what `ConditionalCollectGarbage` checks before choosing its branch (`UnrealEngine.cpp:2276–2294`) |
| `DoesSupportWorldType` | Game and PIE only |
| `Initialize` | `AddUObject(this, &ThisClass::…)` binds a member function. The binding checks that the object is alive before each call. `ThisClass` is the alias `GENERATED_BODY` provides |
| `Deinitialize` | Removes all three bindings before `Super::Deinitialize()`, the reverse of `Initialize` |
| `HandlePostActorTick` | Ignores other worlds and the "off" setting. It records whether work is already pending, then reads the clock **last**, so the checks themselves are outside the bracket |
| `HandlePreGarbageCollect` | The delegate is global: **every** process-wide GC fires it. Only a cycle that starts while this world's bracket is open (`BracketStartSeconds >= 0`) ran inside the bracket, so only that one is counted for the frame. A cycle started anywhere else is counted in `CycleStartsOutsideBracket` and never published as a GC frame. *Found in review (S1):* the first version counted every cycle, so a GC during map load or another PIE world's tick would have been attributed to the next frame's bracket |
| `HandleWorldTickEnd` | Ignores other worlds. When telemetry is off it still calls `ResetFrame()`, so switching it back on can never publish a stale start time (*found in review*). Otherwise it reads the clock **first**, so building and publishing the stats is outside the bracket |
| `Stats.CyclePauseMs = … GetLastGCDuration() * 1000.0` | **A subtle point found in the source.** `GetLastGCDuration()` is stored *after* the blocking GC call returns, and that is after `PostGarbageCollect` has already fired (`GarbageCollection.cpp:5666–5675` vs :5943). A `PostGarbageCollect` handler would read the **previous** cycle's value. `OnWorldTickEnd` runs after `ConditionalCollectGarbage` returns, so the value read there is this cycle's |
| `GUObjectArray.GetObjectArrayNumMinusAvailable()` | The live object count (`UObjectArray.h:1266–1269`) |
| Five `CSV_CUSTOM_STAT(GCBudget, …, ECsvCustomStatOp::Set)` | One value per frame per column. `Set` replaces, so the last write in a frame wins. The `bool` is written as 0/1 (`int32` overload; the double overload carries the ms values, `CsvProfiler.h:438–443`). Each call costs tens of nanoseconds, so five per frame are negligible |
| `ResetFrame()`, then `OnFrameStats.Broadcast(Stats)` | Listeners get the finished frame. Resetting *before* broadcasting means a listener can't observe a half-reset state |

**What would break if…**
- *…the clock were read before the pending checks in `HandlePostActorTick`?* The bracket would include three function calls of our own: a small, constant bias in every frame. The floor would remove it, but it is better not to measure ourselves.
- *…`CyclePauseMs` were read in a `PostGarbageCollect` handler?* Every value would belong to the previous cycle. With identical cycles nobody would notice, until the first spike appeared one cycle late.

### B3. `GCBudgetHandle.h` (public)

| Line(s) | What it does, and why |
|---|---|
| `#include "Containers/BitArray.h"`, `"CoreMinimal.h"`, `"GCBudgetHandle.generated.h"` | `TBitArray` for the alive flags; the core types; UHT's generated code (last) |
| `USTRUCT(BlueprintType) struct UE_API FGCBudgetHandle` | A reflected struct, so a handle can be a `UPROPERTY` (saved, copied, seen by tools) and pass through Blueprint as an opaque value. `UE_API` (= `GCBUDGETCORE_API`) exports its generated reflection function, because other modules use the type in their own reflected classes |
| `GENERATED_BODY()` | The reflection boilerplate; it also makes `StaticStruct()` available |
| Two constructors | `= default` keeps the default member initialisers (an invalid handle). `(InIndex, InGeneration)` is how the allocator issues handles (`04` §14) |
| `UPROPERTY() int32 Index = INDEX_NONE` | The slot. `INDEX_NONE` (−1) for "never issued". No specifiers: saved and copied, but not editable or visible in Blueprint, so nobody can forge one |
| `UPROPERTY() int32 Generation = 0` | Generations start at 1, so 0 can never match a live slot. `int32`, because Blueprint has no `uint32` |
| `IsSet()` | "Was ever issued", which is **not** "is valid". Only the allocator knows whether the slot still holds that generation |
| `operator==` / `!=`, `GetTypeHash` | Value semantics, so handles can be compared and used as `TMap`/`TSet` keys. `HashCombineFast` mixes the two fields (`Runtime/Core/Public/Templates/TypeHash.h:89`) |
| `class FGCBudgetSlotAllocator` | Plain C++, no UObject: it holds only integers, so the automation tests can create it on the stack. **The owner keeps the data array** (B5 and Part C explain why) |
| `Allocate()` / `Release()` (`UE_API`) | Defined in the `.cpp` (B4) and exported for other modules |
| `IsValid(Handle)` (inline) | Three checks in the cheapest order: the index is in range (`IsValidIndex` also rejects −1), the slot is alive (one bit), the generations match. Inline, because the probe calls it a thousand times per frame |
| `Resolve(Handle)` | Index or `INDEX_NONE`: the one call a lookup needs |
| `IsSlotAlive`, `GetHandle`, `Num`, `NumSlots` | Small read-only queries. `GetHandle` returns the *current* handle of a live slot, which is how a store hands out a reference |
| `Reserve`, `Reset` (`UE_API`) | Pre-sizing for a known population; forgetting everything |
| `SetGenerationForTesting(Index, Generation)` (`#if WITH_DEV_AUTOMATION_TESTS`) | *Phase 7.* A test hook that sets one slot's generation, so the wrap-around test reaches `MAX_int32` without 2³¹ releases. It exists only where development tests are compiled, so no Test or Shipping build can call it (`04` §19) |
| Private members | `TArray<int32> Generations` (per slot), `TArray<int32> FreeSlots` (LIFO stack), `TBitArray<> Alive` (one bit per slot), `int32 NumAlive` |
| The wrap-around limit in the class comment | After 2³¹ − 1 releases of one slot the generation returns to 1, and a very old handle could match again. Stated, not hidden (02 §12) |

### B4. `GCBudgetHandle.cpp`

| Line(s) | What it does, and why |
|---|---|
| `#include UE_INLINE_GENERATED_CPP_BY_NAME(GCBudgetHandle)` | Compiles the USTRUCT's generated code here |
| `Allocate()` | Pops the most recently released slot (`Pop(EAllowShrinking::No)`, `Runtime/Core/Public/Containers/Array.h:1440`: no shrinking, so a churn-heavy store never reallocates the stack) or appends a new slot at generation 1 with a new alive bit. Marks it alive and counts it |
| `Release(Handle)` | Refuses anything that isn't current (`false`): a stale, foreign or double release can't corrupt the bookkeeping. Otherwise it clears the alive bit, **increments the generation** (wrapping to 1, never 0), pushes the slot on the free stack and uncounts it |
| `Reserve`, `Reset` | Forward to the three containers |

*Why LIFO:* a slot released this frame is refilled this frame, so the store stays dense, and the reused memory is the hottest in the cache. A FIFO queue would spread reuse over the whole array.

### B5. `Private/Tests/GCBudgetHandleTests.cpp`

| Test | What it proves |
|---|---|
| `GCBudget.Handles.DefaultIsInvalid` | A default handle is never valid, generation 0 never matches, releasing it does nothing |
| `GCBudget.Handles.AllocateResolve` | Slots 0, 1, …; generation 1; `Resolve`, `Num`, `NumSlots`, `GetHandle`; out-of-range indices rejected |
| `GCBudget.Handles.ReleaseMakesStale` | A released handle is stale, a second release fails, the slot remains |
| `GCBudget.Handles.LifoReuseNewGeneration` | Reuse is LIFO, a reused slot has generation 2, and the old handle stays stale |
| `GCBudget.Handles.Reset` | Everything is forgotten; allocation restarts at slot 0 |
| `GCBudget.Handles.RandomAgainstModel` | 1,000,000 seeded random operations (45% allocate, 45% release, 10% check). After each: the live count matches the model; sampled live handles resolve to themselves; sampled released handles are stale. Expected mismatches: **0** |
| `GCBudget.Handles.GenerationWrapsToOne` *(Phase 7)* | With the hook: a release at `MAX_int32` doesn't overflow; the slot comes back at generation **1**, never 0; the old handle is stale; default and generation-0 handles stay invalid. It also **asserts the documented limit**: after a full wrap, a handle from the slot's first life matches again |
| `GCBudget.Handles.GrowShrinkRegrow` *(Phase 7)* | Grow to 1,000, release every other slot (holes), grow by 700: the 500 holes are refilled first at generation 2, then 200 slots are appended at generation 1. No handle from before the shrink is current again |

- `#if WITH_DEV_AUTOMATION_TESTS` compiles the tests only where development tests exist: every configuration except Test and Shipping (`Programs/UnrealBuildTool/Configuration/UEBuildTarget.cs:6315, 6331`).
- `IMPLEMENT_SIMPLE_AUTOMATION_TEST(Class, "Pretty.Name", Flags)` declares a test class; its `RunTest` is the body (`Runtime/Core/Public/Misc/AutomationTest.h:4297`).
- The flags `EditorContext | ClientContext | ProductFilter` make the tests run in the headless editor run and appear under the product filter.

## Part C · The game module `GCBudget`: workload, stores and director

### C1. `GCBItemDef.h`

| Line(s) | What it does, and why |
|---|---|
| `UCLASS() class UGCBItemDef : public UObject` | Shared definition data stays a UObject in **every** configuration, as an item or effect definition asset would in a game. Only *per-item* state moves to structs |
| `UPROPERTY() int32 Index` | The definition's position in the table: what S0 items store instead of a pointer, and what the checksum folds in (so U and S stores produce the same CRC) |
| `UPROPERTY() int32 DecayQ16`, `BaseMagnitude` | The parameters every item reads each frame. Fixed point (C2) |
| `CanBeInCluster() const override { return false; }` | Keeps definitions out of U1's page clusters. Otherwise the first page's `CreateCluster` would absorb them (they are in the same package and referenced), every later page would reference that page's cluster, and rebuilding page 0 would dissolve every cluster that references it (`UObjectClusters.cpp:136–178, 741–751`). As "mutable objects" outside any cluster, the GC simply visits these 16 objects |

### C2. `GCBWorkload.h` / `.cpp`

| Line(s) | What it does, and why |
|---|---|
| `namespace GCBWorkload` | Free functions, not a class: the workload has no state of its own |
| `NumDefinitions = 16`, `TicksPerSecond = 60`, `MinLifetimeTicks`, `MaxLifetimeTicks` | `01` §6.1's numbers as `constexpr`: 16 definitions; lifetimes uniform in [50, 150] s, so 1% of the items expire per second |
| `struct FItemParams` | What a new item starts with |
| `Hash32(X)` | MurmurHash3's 32-bit finaliser: shifts and multiplies that spread consecutive inputs over all 32 bits. `FORCEINLINE`, because it is a handful of instructions |
| `MakeItemParams(Seed, Lane, Generation)` | A **pure function**: the same arguments always give the same item, whatever the store, its iteration order or its slot reuse. Three chained hashes give the definition, the lifetime and (generation 0 only) a random start point inside the lifetime, so expiries are spread out from the first frame |
| `MakeDefinition(Seed, DefIndex, …)` | Decay 1–32 / 65536 per tick (0.0015–0.05%) and a start magnitude of 64–127, both from the seed |
| `MakeSerial(Lane, Generation, NumLanes)` | `Generation × N + Lane`: unique for every item of the run, so the probe can tell whether a reference found *the* item it was taken from |
| `AgeItem(TicksLeft, Magnitude, DecayQ16, Ticks)` | One tick of work: `TicksLeft -= Ticks`; `Magnitude -= (Magnitude × DecayQ16 × Ticks) >> 16` in 64-bit, so the product can't overflow. Returns "expired" |
| *Why integer math* | Every store computes **bit-identical** state, whatever its memory layout and the compiler's floating-point choices. The end-of-run checksum can then prove that all configurations did exactly the same work (SC7). Floats could differ by contraction or reassociation between call sites |
| `ChecksumItem(Crc, …)` | Folds five fields into a running `FCrc::MemCrc32` (`Runtime/Core/Public/Misc/Crc.h:29`). Order-sensitive, so the lanes are always visited in order |

### C3. `GCBItemObject.h`: `UGCBItemObject` and `UGCBItemPage`

| Line(s) | What it does, and why |
|---|---|
| `UGCBItemObject : UObject` | U0–U2's item: the same five fields as the structs. Each field is a `UPROPERTY`, as real gameplay code would mark them (reflection, saving). Only `Def` is a reference the GC follows |
| `UPROPERTY() TObjectPtr<UGCBItemDef> Def` | `TObjectPtr`, never a raw pointer: U2's incremental reachability needs the write barrier (`01b` #9) |
| `CanBeInCluster() … return true` | Epic's recipe for runtime clusters. The default asks the outer chain, which is fine here too, but stating it makes U1 independent of what the outer classes decide |
| `UGCBItemPage : UObject`, `Capacity = 1024`, `UPROPERTY() TArray<TObjectPtr<UGCBItemObject>> Items` | Groups items, so a cluster covers 1,024 of them (02 §7). U0 and U2 use the same pages without clusters, so U1 differs **only** by clustering |
| `bool bChanged = true` | Set when an item is replaced. It starts true, so the first `PrepareForGC` builds every cluster |
| `UGCBItemPage::CanBeInCluster() … return true` | *Added 2026-12-21.* The default asks the outer (`UObjectClusters.cpp:922–925`), and the page's outer, the store, now answers **false** (C5). Every item names its page as its Outer, so cluster construction meets the root again as a reference. With `true` that is a no-op (`:659–660`). With an inherited `false` the root would be listed among its own "mutable objects" (`:741–745`), a state Epic's recipe never produces and this project has not tested. So the page states its own answer |

### C4. `GCBItemStore.h` / `.cpp`: the store interface

| Line(s) | What it does, and why |
|---|---|
| `struct FGCBProbeResult` | Counts for one probe pass. `Sink` sums the magnitudes read, so the compiler can't remove the reads as unused |
| `UCLASS(Abstract) class UGCBItemStore : public UObject` | A UObject so the director can own it as a `UPROPERTY` and the GC sees everything it references. `Abstract`: it can't be instantiated |
| `ProbePoolSize = 4096`, `ProbeRefreshPerFrame = 8` | 4,096 stored references, 8 re-pointed per frame, so a reference lives about 8.5 s and some of them see their item expire. Stale-reference detection is exercised every frame |
| `Populate(Count, Seed, Defs)` (non-virtual) | Sets the lane state, calls the store's `PopulateItems`, then fills the probe pool with references to lanes spread over the store and restarts both probe cursors (*found in the clean-up pass*: without that, a second `Populate` with fewer lanes could leave a cursor past the end of the new pool) |
| `Update`, `RunProbe`, `Checksum` | `PURE_VIRTUAL(…)`: UObject classes can't be truly abstract in C++ (the engine must be able to construct a class default object), so the macro gives each function a body that asserts if it is ever called |
| `PrepareForGC()` | A no-op by default; U1 overrides it |
| `CurrentSerial(Lane)` | The ground truth: which item a lane holds *now* |
| `NextLife(Lane, OutSerial)` | Advances a lane's generation and returns its next item. The only place a lane changes, so the truth can't drift from the stores |
| `template <typename ResolveFunction> ProbeLoop(Lookups, Resolve)` | The probe loop all stores share. Each store passes a **lambda** that resolves one reference in its own way; because it's a template, the lambda is inlined into the loop (no virtual call per lookup). Each result is checked: a resolved reference must find its own item's serial, and a rejected one must really be stale |
| `UPROPERTY() TArray<TObjectPtr<UGCBItemDef>> Defs` | The definitions, held by the store too (as a real store would) |
| Private `FProbeEntry`, `ProbePool`, cursors, `SetProbeEntry` | The pool's lane/serial records; the concrete store keeps the matching native references |

### C5. `GCBObjectItemStore.h` / `.cpp` (U0, U1, U2)

| Line(s) | What it does, and why |
|---|---|
| `bool bClusterPages` | U1's switch, set by the director before `Populate` |
| `UGCBObjectItemStore::CanBeInCluster() … return false` | *The U1 fix of 2026-12-21 (`09`, Mega-polish finish).* Cluster construction visits every member's **Outer** like any other reference (`FastReferenceCollector.h:1018–1019`), and an object that may be clustered and lies in the root's package is taken in (`UObjectClusters.cpp:741–757`). The store is the Outer of every page. While it could be clustered, the first page's `CreateCluster` absorbed the store, and through the store's `Pages` array **every other page and every item**: the whole store was one cluster (measured: 10,011 members at 10,000 items, 100,099 at 100,000), and each "page rebuild" dissolved and rebuilt all of it. That is why the rebuild cost grew with N² (about 15 ms per cycle at 10,000 items, about 1.4 s at 100,000). With `false`, the store is recorded as a "mutable object" outside the clusters (`:741–745`), which the GC simply visits, and a page's cluster holds that page's items only |
| `GetLargestClusterObjects()`, `LargestClusterObjects` | *Added 2026-12-21.* The member count of the largest cluster built by the last `PrepareForGC` (`FUObjectCluster::Objects`, the root not counted, `UObjectArray.h:1577`). It makes the design claim "one cluster per page" checkable: a test asserts it is 1,024 (C9), and the director writes the run's maximum into the report as `cluster_objects_max` |
| `PopulateItems()` | Resets the pages and the probe references, so a second `Populate` starts from scratch like the struct stores (*found in review*). Then creates `ceil(N / 1024)` pages and N items with `NewObject<UGCBItemObject>(Page)`. The page is the outer, so every item is in the world's package and `CreateCluster` may include it (`UObjectClusters.cpp:741–751`) |
| `CreateItem(...)` | `NewObject` plus the five fields. This is the per-item allocation cost a UObject design pays on every expiry: name, hash entries, object-array slot |
| `Update(Ticks)` | Pages in order, slots in order (= lane order). `AgeItem` through `Item->Def->DecayQ16`: two pointer reads per item, which is what a UObject design does. On expiry: `NextLife`, **`MarkAsGarbage()`** (so a `TWeakObjectPtr` fails at once, as with a destroyed actor; `UObjectBaseUtility.h:207–216`), a new object in the slot, the page marked changed. **In U1 the new object joins the page's cluster at once** (`AddToCluster(Page)`, `UObjectClusters.cpp:877–900`): the GC never traces a cluster root's own references (`GarbageCollection.cpp:3130–3139`), so an item outside the cluster would be freed while the page still points at it. *Found in review:* the first version relied on the rebuild before each requested cycle, which a GC started any other way (the engine timer under `-GCBGCFrames=0`, a request deferred by a running purge) would not get |
| `PrepareForGC()` (U1) | Skips unless clustering; refuses to call `CreateCluster` if `gc.CreateGCClusters` is 0 (it would assert, `UObjectClusters.cpp:929`) and logs that once per store (*found in review*: a function-level `static` logged it once per process). For each changed page: `GUObjectClusters.DissolveCluster(Page)` if it has one, then `Page->CreateCluster()` (`UObjectBaseUtility.h:425`; `UObjectArray.h:1593–1650`). The dissolve comes first because a clustered object stays reachable while its cluster is kept (`GarbageCollection.cpp:4324–4346`); the new cluster contains only the items the page references now. A rebuild is counted only if a cluster exists afterwards: `CreateCluster` frees one below `gc.MinGCClusterSize` (`UObjectClusters.cpp:958–995`; *found in review*). For each cluster that exists, its member count updates `LargestClusterObjects` |
| `Checksum()` | Lane order; the definition's `Index`, so the CRC is layout-independent |
| `CaptureProbeRef` / `RunProbe` | `TWeakObjectPtr<UGCBItemObject>`: the engine's own index + serial-number reference (`WeakObjectPtr.h:570–574`). `Get()` returns null for a garbage or destroyed object. The references are deliberately **not** `UPROPERTY`: a weak reference must not keep anything alive |

### C6. `GCBStructItemStores.h` / `.cpp` (S1 and S0)

| Line(s) | What it does, and why |
|---|---|
| `#include "GCBudgetHandle.h"` | The plugin's handles and slot allocator (B3). This public header includes a plugin header, so the plugin is a **public** dependency of the game module (A3) |
| `USTRUCT() struct FGCBItemData` | **S0's element**, the proposed design: `DefIndex`, `TicksLeft`, `Magnitude`, `Charges`, `Serial`, five `int32` fields. No field is an object reference, so a `UPROPERTY` array of these adds nothing to the class's GC schema and the collector never looks inside it (`Runtime/CoreUObject/Private/UObject/GarbageCollection.cpp:6869–6872`; `01b` #5). 20 bytes per item (`04` §30; logged, `09` S7-7) |
| `USTRUCT() struct FGCBItemDataRef` | **S1's element**: the same fields with `TObjectPtr<UGCBItemDef> Def` instead of `DefIndex`. Because it holds a strong reference, a `UPROPERTY` array of these is walked **element by element** by the GC (`GarbageCollection.cpp:6874–6876`). That is the point of S1: as many references as U0, but almost no UObjects (H2). 24 bytes per item |
| `namespace GCBStructItem { GetDef; SetDef }` | How the shared code reads and writes an element's definition: one pair of overloads per element type. S1's returns or stores the pointer; S0's reads `Defs[Item.DefIndex]` and stores `Def->Index`. They are declared **before** the templates that call them, because a qualified call is looked up where the template is defined (`04` §29) |
| `UCLASS(Abstract) class UGCBStructItemStoreBase` | The code both struct stores share. A `UCLASS` can't be a template, so the shared code is a set of **member templates** over the element type, and each concrete class owns its own `UPROPERTY` array. S0 and S1 therefore differ **only** in the element type |
| `PopulateStructItems(Items)` | Clears the items, the slot allocator and the probe handles (*found in review*: a second `Populate` kept the old handles), then allocates slots 0…N−1 in order; `check(Handle.Index == Lane)` states that lane = slot (`06` §26). `AddDefaulted`, then `WriteItem` |
| `UpdateStructItems(Items, Ticks)` | Slot order (= lane order). Skips a free slot, which never happens in this workload but keeps the store correct with holes. `AgeItem` through `GetDef(Item, Defs)->DecayQ16`. On expiry: `NextLife`, then `Release` the slot's handle and `Allocate` again. The allocator is LIFO, so the **same** slot comes back with a new generation (`check(Reused.Index == Slot)`): every outstanding handle to the old item is now stale, and the array stays dense |
| `RunStructProbe(Items, Lookups)` | The shared probe loop (C4) with a lambda that resolves a handle: `Slots.Resolve(Handle)` (one bounds check, one bit, one compare), then reads the item. `[this, &Items]` captures the array by reference, which is safe because the lambda never outlives the call (`04` §23) |
| `StructChecksum(Items)` | Lane order, the definition's `Index`: the same CRC as U0 for the same work (SC7) |
| `CaptureProbeRef(PoolIndex, Lane)` | The probe's reference is the lane's current **handle** (`Slots.GetHandle(Lane)`), a plain value that keeps nothing alive |
| `Slots`, `ProbeHandles` | The allocator and the probe's handles: plain C++, not `UPROPERTY`, because they hold no object references |
| `WriteItem(Item, Params, Serial)` (private) | Fills one element from the workload's parameters; `SetDef` stores the definition the element type's way |
| `UCLASS() class UGCBStructRefItemStore` (S1) and `UGCBStructItemStore` (S0) | Four one-line overrides each (`Update`, `RunProbe`, `Checksum`, `PopulateItems`) that call the templates with the class's own `UPROPERTY() TArray<…> Items` |
| `.cpp` | Only the generated reflection code; all the logic is in the header's templates |

### C7. `GCBBenchmarkSubsystem.h`: the director

| Line(s) | What it does, and why |
|---|---|
| `enum class EGCBConfig : uint8 { None, E0, U0, U1, U2, S1, S0 }` | The configurations of `01` §6.2. `None` means "no `-GCBConfig`": the world behaves like a normal empty map with the engine's default GC |
| Class comment | The cadence design, the per-frame work, the run timeline and every command-line value with its default, so the file explains itself |
| `UCLASS()` + `UTickableWorldSubsystem` | One director per game world that ticks every frame (`Runtime/Engine/Public/Subsystems/WorldSubsystem.h:80`). It ticks inside `FTickableGameObject::TickObjects`, before the engine's GC call in the same frame (`LevelTick.cpp:1821, 1970`). No `MinimalAPI`: nothing outside this module uses it |
| `OnWorldBeginPlay`, `Deinitialize`, `Tick`, `GetStatId`, `DoesSupportWorldType` (protected) | The engine's entry points (C8). Game and PIE worlds only |
| `struct FRunSettings` | Every command-line value, read once into plain fields. Defaults match `02` §7: GC every 120 frames, 1,000 lookups per frame, 10 s warm-up, 60 s capture |
| `bStopTraceBeforeExit` (`-GCBStopTraceBeforeExit`) | *Phase 7.* A diagnostic switch for the exit-777003 probe (C8, `09`). Built and compiled, **never run** (the probe was cancelled) |
| `enum class ERunPhase` | `Idle` → `WarmUp` → `Capture` → `Done`. A rejected run stays `Idle` |
| `struct FRunTotals` | Run totals (warm-up included) for the report: expiries, the probe's lookups, hits, stale references, errors and sink, U1's cluster rebuilds and the largest cluster it built (`LargestClusterObjects`), GC requests, populate time. 64-bit counters, so a long run can't wrap them |
| The private helpers | `ReadRunSettings`, `ParseConfig`, `ValidateRunSettings`, `ApplyGCSettings`, `SetGCVariable`, `CreateWorkload`, `UpdateWorkload`, `UpdateGCCadence`, `WriteRunReport`: one responsibility each (C8) |
| `ChangedConsoleVariables` | Every console variable the run changed, with its previous value, for `Deinitialize` |
| `int64 FrameIndex`, `BenchStartFrame`, `BenchEndFrame` | Frame counters, 64-bit so they can never wrap, even in a long soak |
| `UPROPERTY(Transient) Definitions`, `Store` | Owned by the director, so the GC sees them; `Transient`, because nothing is saved (`06` §25) |

### C8. `GCBBenchmarkSubsystem.cpp`

| Line(s) | What it does, and why |
|---|---|
| `DEFINE_LOG_CATEGORY_STATIC(LogGCBBench, Log, All)` | A log category private to this file, verbosity `Log` |
| `CSV_DEFINE_CATEGORY(GCBWorkload, true)` | The workload's CSV columns and the category of the capture events |
| `ParkedTimerSeconds = TEXT("3600")` | The value that moves the engine's own GC timer out of the way. It must stay **> 0**, because `ConditionalCollectGarbage` starts a cycle only if the interval is positive (`Runtime/Engine/Private/UnrealEngine.cpp:2284`), and `ForceGarbageCollection` relies on that branch |
| `IncrementalTimeLimit = TEXT("0.002")` | U2's reachability slice: Epic's documented example (`02` §7) |
| `ExitDelayFrames = 3` | Gives the CSV profiler time to write its file before the game quits (the value the reference project verified) |
| `MaxItems = 1000000`, `MaxGCFrames = 3600` | Together they keep U0's peak object count near 1.65 million: 1,000,000 live items, at most 61.1 s of garbage at 1% per second (611,000), 977 pages and about 35,500 engine objects. That is below the cooked game's 2,097,152-object limit (`Runtime/CoreUObject/Private/UObject/UObjectBase.cpp:1363`). *Found in review:* the first version bounded only the item count, so a long GC interval could pile up enough garbage to hit the limit |
| `SetConsoleVariable(Name, Value, OutPrevious)` (static) | Finds the cvar, remembers its current value, sets the new one with `ECVF_SetByCode` (above project settings and the command line, `Runtime/Core/Public/HAL/IConsoleManager.h:155–187`), logs both and writes the new one into the CSV metadata. A missing cvar is an `Error`, which makes the runner reject the run |
| `JsonEscape(Value)` (static) | A few lines of hand-written escaping: a backslash before every `"` and `\`, and a four-digit unicode escape (`\u00XX`) for every character below 0x20, so a run tag can never break the report's JSON. *Found in review, twice:* the first version wrote the tag unescaped; the second used `FString::ReplaceCharWithEscapedChar()`, whose set includes `\'` (`Runtime/Core/Public/Containers/UnrealString.h.inl:1881`), which JSON does not allow, and which leaves every other control character as it is |
| `RecordConsoleVariable(Name)` (static) | Logs a cvar and writes it into the CSV metadata without changing it: every capture states its own GC environment |
| `DoesSupportWorldType` | Game and PIE only, so the director never runs in an editor world |
| `SetGCVariable(Name, Value)` / `Deinitialize()` | Every change goes through `SetGCVariable`, which records the previous value; `Deinitialize` sets each one back. A world that outlives the benchmark (PIE, map travel) then never inherits a parked GC timer or incremental reachability (*found in review*: the first version never restored them) |
| `ReadRunSettings` | `FParse::Value` for each `-GCB…=` value and `FParse::Param` for the `-GCBExit` flag (`06` §14). The prefix keeps them apart from engine switches |
| `ParseConfig` | A small table, matched case-insensitively; anything else → `None`. The one place that lists the configurations this build accepts |
| `ValidateRunSettings` | Rejects: an unknown configuration; items with E0; items outside 1…1,000,000 for every other configuration; impossible timings; `-GCBGCFrames` outside 0…3,600; negative lookups; and U1 with `-GCBGCFrames=0`, because U1 rebuilds its clusters only before the cycles the director requests (*found in review*). **A rejected run stays idle and writes no report**, so the runner flags it (report missing, log errors) instead of measuring an empty world by mistake |
| `ApplyGCSettings` | Parks the timer through `SetGCVariable` (unless `-GCBGCFrames=0`, a diagnostic run at the engine's default cadence). U2 also sets `gc.AllowIncrementalReachability 1` and `gc.IncrementalReachabilityTimeLimit 0.002`; every other configuration records both unchanged. Every run records `gc.VerifyAssumptions` (which must read false under `-NoVerifyGC`), parallel GC, clustering and the purge time limit |
| `CreateWorkload()` | The 16 shared definitions in **every** configuration, E0 included, so object counts compare like for like. Then, unless E0: the configuration's store (`UGCBObjectItemStore` for U0/U1/U2, with `bClusterPages` for U1; `UGCBStructRefItemStore` for S1; `UGCBStructItemStore` for S0) and `Populate`, timed (`populate_ms`). It logs both struct element sizes, read from the compiler (`04` §30) |
| `OnWorldBeginPlay` | Reads and validates the settings, applies the GC settings, creates the workload, starts the warm-up and writes the run description into the CSV metadata |
| `UpdateWorkload(DeltaTime)` | Ticks = round(Δt × 60), at least 1: exactly 1 in fixed-step runs. Times `Update` and the probe separately and publishes `Items`, `Expired`, `UpdateMs`, `UpdateNsPerItem` (M6), `ProbeNsPerLookup` (M7) and `ProbeErrors` |
| `UpdateGCCadence` | `FrameIndex % GCFrames == 0` gives a request every 120 frames. First `Store->PrepareForGC()`, timed as `ClusterMs` (U1's rebuild; nothing elsewhere), so U1's maintenance lands in the cycle's own frame and shows as its own column. Then `GEngine->ForceGarbageCollection(false)`, which only moves the engine's timer (`UnrealEngine.cpp:2136–2139`): the cycle starts later in the **same** frame, inside `ConditionalCollectGarbage`, through the normal branch (:2282–2287), or after a still-running purge finishes. `GCTrigger` marks the request frame |
| `Tick` | Counts frames; runs the workload and the cadence in warm-up and capture; moves through the timeline. `CSV_EVENT(GCBWorkload, TEXT("BenchStart"))` is the capture's start event: `-csvStartOnEvent=BenchStart` matches the event name whatever its category (`Runtime/Core/Private/ProfilingDebugging/CsvProfiler.cpp:5081`) |
| The trace probe, in `Tick` *(Phase 7)* | One frame after `BenchEnd`, right after the report, if `-GCBStopTraceBeforeExit` was given and a trace is active (`FTraceAuxiliary::IsConnected()`), it calls `FTraceAuxiliary::Stop()` and logs "Trace stopped before exit: yes/no". The exit request follows two frames later, so the trace ends while the engine is fully running instead of during shutdown (`06` §28) |
| `WriteRunReport` | A JSON file written one frame after `BenchEnd` (outside the capture): the settings (strings escaped), the frame counters, the populate time, the GC requests, the telemetry's cycle counts inside and outside the bracket, U1's cluster rebuilds and the largest cluster's member count (`cluster_objects_max`, 0 outside U1), expiries, the probe totals and the end-of-run **checksum**. 24 format specifiers for 24 arguments; `%lld` for `int64`, which is `long long` on this platform |

**Why the director owns the cadence instead of setting the engine timer to 2 s:** the timer field is private (`Runtime/Engine/Classes/Engine/Engine.h:2006–2012`), and U1 must do work in the frame *before* a cycle. Only the code that triggers the cycle knows which frame that is (`02` §6).

### C9. `Private/Tests/GCBStoreTests.cpp` *(Phase 7)*

Store-level automation tests, run with the handle tests by `Tools\run_tests.bat` (filter `GCBudget`). They create the stores in the transient package: U0 (`UGCBObjectItemStore`), S1, S0 and, since 2026-12-21, U1 (`MakeClusteredStore`: the object store with `bClusterPages`). `CreateCluster` has no editor-only path (`UObjectClusters.cpp:927–999`; it only asserts `gc.CreateGCClusters`), so an editor test builds the same clusters a packaged game does. The first version left U1 to packaged `-VERIFYGC` runs only (`09` S4-7); those passed while every "page cluster" held the whole store, because such a cluster is consistent, just far too large. Only a test that looks at the cluster's size can see that.

| Test | What it proves |
|---|---|
| `GCBudget.Stores.StaleAfterExpiry` | With 1,000 items, every fresh probe reference resolves. After one update longer than the longest lifetime (every item expires exactly once and is replaced), **every reference to a removed item is rejected**: weak pointers fail at once (`MarkAsGarbage`, no GC needed), handles fail on their generation. None resolves to the replacement, and there are no errors. After the pool is re-pointed (125 frames × 8), every reference resolves again |
| `GCBudget.Stores.RepopulateShrinkGrow` | A store populated with 3,000 items and run 300 frames, then populated with 500 (shrink) and then 2,500 (grow), has the same `Num()` and the **same checksum** as a fresh store of that size (after 600 more frames for the grown case), with no probe errors. This is the reset path the S3–S5 review fixed (`09` S4, S5) |
| `GCBudget.Stores.ChecksumsAgree` | 4,000 items, 1,200 frames: U0, S1 and S0 give one checksum. SC7 at unit level, without a packaged build |
| `GCBudget.Stores.EmptyAndSingle` *(2026-12-21)* | The two smallest stores, for U0, S1, S0 and U1. **N = 0:** `Update`, `RefreshProbe`, `PrepareForGC` and `RunProbe` are harmless no-ops, and the checksum is 0. **N = 1:** the one reference resolves, is rejected after the item expires, and resolves again once re-pointed; all four stores give the same checksum. U1's one-item page is below `gc.MinGCClusterSize`, so it gets no cluster and must still work |
| `GCBudget.Stores.ClusterPerPage` *(2026-12-21)* | U1's design claim. 3,000 items are three pages (1,024 + 1,024 + 952). After `PrepareForGC`: three clusters, and the largest holds **1,024** objects. After every item is replaced (each replacement joins its page's cluster) and the clusters are rebuilt: the same. A third `PrepareForGC` rebuilds nothing, because no page changed. **Before the fix this test failed with 3,003** (3,000 items + the two other pages + the store). The store is deliberately not rooted here: a rooted object is never absorbed (`UObjectClusters.cpp:741`), which would have hidden the bug |
| `GCBudget.Stores.MassExpiryThenGC` *(2026-12-21)* | Every item expires in one update, then a **real** GC cycle runs (`CollectGarbage(GARBAGE_COLLECTION_KEEPFLAGS, true)`), for U0, S1, S0 and U1. Before the GC an object store holds 3 pages + 3,000 live + 3,000 expired items (`GetObjectsWithOuter`, `UObjectHash.h:128`); after it, 3 pages + 3,000 items: the expired objects are purged, clustered or not, and no live one is. Every re-pointed reference resolves, there are no probe errors, and all four checksums agree |

- `TestEqual` has no `uint32` overload (`Runtime/Core/Public/Misc/AutomationTest.h:1985–1987`), so checksums are compared as `int64`. The per-store messages are built with `*FString::Printf(…)`, which picks the `const TCHAR*` overloads.
- `Run(Store, Frames)` advances a store the way the director does: one tick, then the probe refresh, per frame.
- *Added 2026-12-21.* Three includes for the new tests: `UObject/GarbageCollection.h` for `GARBAGE_COLLECTION_KEEPFLAGS` (`:28`: `RF_Standalone` in the editor, so editor assets survive the test's GC), `UObject/UObjectGlobals.h` for `CollectGarbage` (`:952`), and `UObject/UObjectHash.h` for `GetObjectsWithOuter` (`:128`; by default it includes nested objects, so the pages' items are counted through their pages). Each is included where it is declared rather than relied on through another header (`06` §29).
- `MakeClusteredStore()` creates the object store in the transient package and sets `bClusterPages = true` before `Populate`, exactly what the director does for U1 (C8). `MakeStores()` stays U0/S1/S0, so the three v1 tests are unchanged; the new tests add U1 with `Stores.Emplace(TEXT("U1"), …)`.
- `ClusterPerPage` reads `GetClustersRebuilt()` and `GetLargestClusterObjects()` after each `PrepareForGC` (C5). `UGCBItemPage::Capacity` is the expected size, so the test follows the page size if it ever changes.
- **Rooting in `MassExpiryThenGC`.** The test holds only raw pointers, and a GC frees whatever nothing references. So every definition and every store gets `AddToRoot()` **before the first pass** and `RemoveFromRoot()` at the end. *The first version rooted each store at the start of its own pass:* the GC of the first pass collected the stores of the later passes, and the next `AddToRoot()` asserted on a destroyed object (`UObjectArray.h:1083`; `09`, job J1). The other tests run no GC, so they need no root.

## Part D · The tools (`Tools\`)

### D1. `build.bat`, `package.bat`, `smoke_game.bat`, `run_tests.bat`

| Script | Key lines | Why |
|---|---|---|
| all three | `@echo off`, `setlocal`, `set "UE_ROOT=C:\Program Files\Epic Games\UE_5.8"` | Quiet output, variables local to the script, and one place to change the engine path. The `rem` header says how to use the script and that it must run through the machine-wide UE job queue |
| `build.bat [Target] [Config]` | `call "%UE_ROOT%\Engine\Build\BatchFiles\Build.bat" %TARGET% Win64 %CONFIG% -Project=… -WaitMutex -NoHotReloadFromIDE` then `exit /b %ERRORLEVEL%` | A reproducible command-line build. `-WaitMutex` waits if another UBT is running instead of failing. `call` returns to this script so `exit /b` can pass UBT's exit code on to the queue. `%~dp0` (this script's folder) makes it work from any working directory |
| `package.bat [Config]` | `RunUAT.bat BuildCookRun -project=… -noP4 -utf8output -unattended -platform=Win64 -clientconfig=%CONFIG% -build -cook -stage -pak -archive -archivedirectory=…` | Builds, cooks, stages, paks and archives a standalone game into `..\Build\Windows\` (git-ignored). **Development by default**, because the launcher engine can't build Test (`research/04` §0b) and Shipping has no CSV profiler |
| `smoke_game.bat [uncooked\|packaged] [args]` | `set "HERE=%~dp0"` **before** any `shift` | **A bug found in Phase 4:** in a batch file, `shift` also shifts `%0`, so `%~dp0` after it no longer means "this script's folder". The first version built its paths after `shift`; the packaged exe path was then wrong and the uncooked log went to the wrong folder (`09` F-5a, `07`). Capturing the folder first fixes both |
| `smoke_game.bat` mode `uncooked` | `UnrealEditor-Cmd.exe <uproject> -game -nullrhi -nosound -unattended -nosplash -traceautostart=0 -ExecCmds="quit" -log -abslog=…` | Runs the uncooked game with the editor binary, no window and no GPU, loads the default map, then quits. `-traceautostart=0` stops an open Insights from tracing it (`Runtime/Core/Private/ProfilingDebugging/TraceAuxiliary.cpp:267–268`); `-abslog=` names the log file (`Runtime/Core/Private/GenericPlatform/GenericPlatformOutputDevices.cpp:87`) |
| `smoke_game.bat` mode `packaged` | `Build\Windows\GCBudget.exe -windowed -ResX=1280 -ResY=720 -nosound -unattended -nosplash -traceautostart=0 -ExecCmds="quit" -log -abslog=…` | Runs the packaged Development build on the real GPU at the benchmark resolution (`-Windowed`, `Runtime/Engine/Private/GameEngine.cpp:291`; `ResX=`, :326) and quits after the map loads. Its log names the chosen GPU adapter |
| `%1 … %9` after `shift` | Passes up to nine extra arguments through | `%*` would still contain the mode word, because `shift` doesn't change `%*` |
| `run_tests.bat [Filter]` | `UnrealEditor-Cmd.exe <uproject> -ExecCmds="Automation RunTests %FILTER%;Quit" -unattended -nullrhi -nosound -nosplash -nopause -log -abslog=… -ReportExportPath=…` | Runs the automation tests headless in the editor (default filter `GCBudget`) and returns its exit code. The engine sets a critical error when any test fails, so the process exits non-zero (`Developer/AutomationController/Private/AutomationCommandline.cpp:491–504`) and the queue job fails. It captures `%~dp0` first, the Phase 4 lesson (`07` §1) |

All four scripts are launched **only through the UE job queue** (`python -I -u …\tools\ue_queue.py run …`), never directly. The exact queue command lines are in `09`.

### D2. `cpu_affinity.py`

Copied from the portfolio's reference project (UE5-UpdateBudget, `Tools/run_bench.py`) so this repository stays standalone. Phase 5's `run_bench.py` imports it.

| Part | What it does, and why |
|---|---|
| Module docstring | Says why the file exists and how the Phase 5 runner must use it: (1) pin **itself** with `pin_self(performance_core_mask())` before recording the environment or launching anything; (2) record `applied_mask()`; (3) launch the real game exe directly with `subprocess.Popen`, wait with a timeout, kill the tree in `finally`. It also says what not to do: `cmd /c start /affinity` always returns exit code 0, which would hide failed runs |
| `from __future__ import annotations` | Allows the `int \| None` annotation style on every supported Python version |
| `import ctypes, struct, sys` | Windows API calls, unpacking binary records, and the platform check |
| `KERNEL32 = …` block | Loads `kernel32` once, only on Windows (`use_last_error=True` keeps Windows' error code available), and declares the C types of the three calls used, so 64-bit handles and masks pass through intact. Off Windows it stays `None` and every function degrades gracefully |
| `performance_core_mask()` | Calls `GetLogicalProcessorInformationEx(RelationProcessorCore)` twice: once to learn the buffer size, once to fill it. It walks the variable-length records, ORs each core's group-0 affinity mask (offset 32) into a per-`EfficiencyClass` total (byte 9), and returns the total of the **highest** class, the P-cores. It returns `None` on a non-hybrid CPU (one class only), so the runner can fall back to no pinning |
| `pin_self(mask)` | `SetProcessAffinityMask(GetCurrentProcess(), mask)` on the runner itself. A child process inherits its parent's affinity **from its first instruction**, so each game runs pinned for its whole life, engine start-up and every task-graph worker (and so parallel GC) included. *Rejected:* pinning each game after `Popen` (the first version, copied from the reference project): a window exists between process start and the pin call, and it needs an extra handle per run |
| `applied_mask()` | Reads the mask back with `GetProcessAffinityMask`, so the environment record states what Windows actually applied, not what was requested. It labels a mask equal to the system mask as "all logical processors" |
| `if __name__ == "__main__"` | Prints the mask, for the environment record. On this machine it prints `0xFFFF` (logical CPUs 0–15 = the 8 P-cores with hyper-threading) |

**Why pinning matters for this project in particular:** parallel GC spreads reachability over the task-graph workers (`01b` #6). If Windows put some of them, or the game thread, on E-cores in some runs and not others, GC pauses would vary for reasons unrelated to the data design. Under the pin the engine still creates workers for all 24 logical CPUs (`01b` B-6); every configuration sees the same, and the mask is recorded.

---

### D3. `csv_stats.py`

Adapted from the reference project's script (P01's rules for reading a capture are kept unchanged). New in this project:

| Part | What it does, and why |
|---|---|
| Constants `FPS`, `SPIKE_MS = 5.0`, `HITCH_MS = 1000/30` | The analysis thresholds live here, not in the game (02 §4.1), so changing them never needs a rebuild. 5 ms is 5.8.4's default incremental reachability slice (`GarbageCollection.cpp:310`); 33.3 ms is two 60 Hz frames |
| Column-name constants | The exact CSV column names the telemetry and the engine write (`GCBudget/…`, `GC/Count`, `Exclusive/GameThread/GarbageCollection`) |
| `summarize([])` → `{"n": 0}` | A configuration with no GC frames (possible in a short run) must produce an empty summary, not an exception |
| `per_frame(header, rows, column, missing)` | One value per frame. `GC/Count` is written only on cycle frames, so its empty cells mean 0 |
| `gc_metrics(...)`: the floor | Median bracket over frames where `GCFrame == 0` and the bracket opened (`BracketMs ≥ 0`) |
| GC ms per GC frame | `max(0, bracket − floor)`. Clamped at 0: a GC frame cheaper than the median non-GC frame is noise, not negative GC time |
| Cycles | A cycle-start frame plus the GC frames that follow it with no gap: the blocking frame, then purge frames, or incremental slices in U2. A cycle cut off by the **start or the end** of the capture is **partial** and left out of the per-cycle statistics (the end case was *found in review*) |
| `cycle_pause_ms` | `CyclePauseMs` on cycle-start frames (M1) |
| `cycle_total_ms`, `cycle_max_frame_ms`, `cycle_frames` | Per complete cycle: total GC work, the worst single frame, and how many frames it spread over. U2's whole point is the difference between "total" and "worst frame" |
| `engine_gc_count`, `engine_gc_time_on_gc_frames_ms` | The engine's own columns, kept as cross-checks: the cycle count must equal ours, and the engine's partial GC time must stay below our bracket |
| `spikes`, `hitches`, `minutes`, `…_per_min` | M3. A hitch is a GC frame whose **own** duration exceeds 33.3 ms, and a frame's own duration is the **next** row's `FrameTime`: the CSV profiler measures FrameTime at the start of a frame, for the frame before it (`Runtime/Core/Private/ProfilingDebugging/CsvProfiler.cpp:150–155, 4369–4390`). The last row has no next row, so its frame can't count. *Corrected in S6:* the first version read the GC frame's own row (`09` S6). Minutes = frames / 60 / 60, exact in a fixed-step run |
| `selftest()` | Eight hand-made frames, where every expected value (floor 0.20, a partial first cycle, two complete cycles, one spike, one hitch) is worked out in the comments, plus a capture that ends mid-cycle. The hitch's 40 ms sits in the row **after** its GC frame, so the test fails under the first, wrong rule |
| `events_index(header)` / `frame_events(header, row, index)` | The EVENTS column is found once per capture, not once per frame (*clean-up pass*: the reference version lowercased the whole header on every frame) |

### D4. `run_bench.py`

Adapted from the reference project's runner. Unchanged parts: the batch name, interleaving with the config order rotated each round, the priming run, deleting `GameUserSettings.ini`, never overwriting raw data, and the manifest rewritten after every run.

| Part | What it does, and why |
|---|---|
| `sys.path.insert(0, TOOLS_DIR)` then `import cpu_affinity, csv_stats` | `python -I` leaves the script's folder off the import path, so the sibling modules are added explicitly |
| `EXE = …\GCBudget\Binaries\Win64\GCBudget.exe` | The **real** game exe, not the bootstrap. The game is then a direct child, so its exit code and its kill are reliable |
| `COMMON_ARGS`, `NO_AUTO_TRACE` | The protocol's fixed settings plus `-GCBExit`. Untraced runs add `-traceautostart=0`, so an open Insights can't trace them. **Traced runs must not**: the same switch also blocks a trace requested with `-trace=`/`-tracefile=` (`Runtime/Core/Private/ProfilingDebugging/TraceAuxiliary.cpp:2017–2021`). *Found in the first S1 job:* the traced run wrote no trace file |
| `NO_VERIFY_GC`, `VERIFY_GC` | `-NoVerifyGC` on every timed run (`01b` #11); `--verify-gc` swaps it for `-VERIFYGC`, a diagnostic run (`Runtime/CoreUObject/Private/UObject/Obj.cpp:5915–5944`). The environment record says which one a batch used |
| `CONFIGS` | One command-line switch per configuration: E0, U0, U1, U2, S1, S0 |
| `SUMMARY_COLUMNS` | The CSV columns summarised per run: GameThreadTime, FrameTime, PhysicalUsedMB, the UObject count, `UpdateNsPerItem` (M6), `ProbeNsPerLookup` (M7) and `ClusterMs` |
| `environment_record(args)` | The reference record plus the GC cadence, the seed, traced or not, GC verification, any extra arguments, and **`cpu_affinity.applied_mask()`**: the mask Windows actually applied, read back |
| `launch(...)` | Builds the command (with `-tracefile=` when `--trace`), resets `GameUserSettings.ini`, `Popen`s the exe, waits with a timeout of warm-up + capture + 180 s, and **kills the process tree in `finally`**, whatever happened |
| `collect(...)` | Moves this run's CSV, run report (`Saved\GCBRuns\<name>.json`) and log into `Benchmarks\Raw`, and runs `csv_stats.analyse` on the capture |
| `is_failure(...)` | A run fails on a non-zero exit, a timeout, no or partial capture, a missing log or report, any `Error:` in the log, a probe error, or fewer cycles in the bracket than GC requests |
| `checksum_groups` / `checksum_mismatches` | Every measured run with the same items, seed and frame count must report the same checksum, whatever its configuration (SC7). A mismatch fails the batch |
| `across_runs(values)` | "Median across runs [min–max]", the protocol's statistic |
| `write_summary(...)` | One table row per (config, N): cycles, pause p95/max, GC-frame ms p95/max, spikes and hitches per minute, floor, UObjects, working set, game-thread median, update and probe cost, the **maximum** `ClusterMs`, probe errors, log errors; then the "Checksums (SC7)" table. `ClusterMs` is non-zero only on request frames (1 in 120), so any percentile over all frames would be 0 (*found reading the baselines*, `09` S6) |
| `main`: `--resummarize BATCH [--reanalyse]` | Rewrites a batch's summary from its manifest without running anything. With `--reanalyse` it first recomputes every run's statistics from its raw CSV, so a corrected rule in `csv_stats.py` reaches recorded batches (used once, for the corrected hitch rule, `09` S6) |
| `main`: `pin_self` **before anything else** | Pins the runner to the P-cores, so every game it starts inherits the mask from its first instruction. It refuses to measure if pinning fails on a hybrid CPU. `SetThreadExecutionState` keeps the display awake during the batch, so a locked desktop can't throttle a windowed game |
| `--label` check | Letters, digits, `_` and `-` only: the label becomes part of file names and of `-GCBRunTag`, which `FParse::Value` would cut at a space (*found in review*) |
| `--runs 0` → number of configs; `combinations(round_configs)` | The protocol's balanced rotation. E0 has no items, so it runs once per round at N = 0, whatever `--items` says; every other configuration needs `--items` > 0 |
| The end of a batch | Prints each checksum group, names failed runs and mismatches, and returns 1 if there are any |

### D5. `check_batch.py`

| Part | What it does, and why |
|---|---|
| Purpose | The functional checks of S1 (and later steps) over a batch that is already recorded: it reads `Benchmarks\Raw` and starts nothing, so it needs no job queue. It gives every check in `09` a committed, repeatable command |
| `check_run(csv_path)` | For one run, from its capture: the frames with a cycle start, their spacing, the director's `GCTrigger` frames, the engine's `GC/Count` column, the `CyclePauseMs` values and the UObject range. From its run report: requests and cycles inside and outside the bracket. From its log: `gc.VerifyAssumptions`, the GC timer, and the error and warning lines (timestamped `Log…: Error:` / `Warning:` lines only, so a message that merely contains the word isn't counted). It returns the list of failed checks |
| The checks | No frame with two cycle starts; starts exactly `gc_frames` apart and on the trigger frames (unless `gc_frames` is 0, the engine-timer diagnostic); the engine's count equals ours; a pause on every cycle frame and on no other; requests = cycles inside the bracket; both GC settings present in the log; no log errors. A missing report or log fails the run (*found in the self-review*: it raised a traceback) |
| `main(argv)` | Runs every capture of the batch, priming included; exit code 0 if all pass, 1 if any fails, 2 for a usage error or an unknown batch |
| Request frames *(S6)* | Per run, the median and maximum of `ClusterMs` and of GameThreadTime on the director's request frames, where U1's cluster rebuild runs: inside the director's tick, so outside the GC bracket. GameThreadTime, not FrameTime, because a row's FrameTime is the previous frame's duration (`09` S6) |
| Reuse | Column names and the CSV parser come from `csv_stats.py`, so the two tools can't disagree about what a column means |

### D6. `validate_bracket.py`

| Part | What it does, and why |
|---|---|
| Purpose | Checks that our bracket (minus its floor) measures what Insights' own `ConditionalCollectGarbage` timer measures (`LevelTick.cpp:1969`). That is the S1 acceptance check of the measurement method |
| `export_timer(...)` | Deletes any previous export of the same run, writes a one-line **response file** and runs `UnrealInsights.exe -OpenTraceFile=… -AutoQuit -NoUI -ExecOnAnalysisCompleteCmd="@=<file>"`. The command `TimingInsights.ExportTimingEvents <csv> -columns=… -threads=GameThread -timers=ConditionalCollectGarbage` (`Developer/TraceInsights/Private/Insights/TimingProfiler/TimingProfilerManager.cpp:802`) is the same command line as Epic's functional test (`…/Tests/FunctionalTests/ExportCommandsTests.cpp:148`). The `@=` form (`…/Insights/InsightsManager.cpp:1089–1100`) avoids nested quotes, which a path with a space would otherwise need. Inside the file the export path is written with **forward slashes**: the command reads its file name with `FParse::Token` and escapes on (`…/TimingProfilerManager.cpp:817–818`), so a backslash would be eaten (*found in the first validation job*, `09` S2-6). The export must be newer than the launch, so a failed export can never be mistaken for a fresh one (*found in review*). The process is killed in `finally` if it outlives the timeout |
| `compare(capture, report, durations)` | **Frame by frame, with both alignments checked.** The timer runs once per world frame, so trace event *i* is frame *i* + 1: the residue class (index mod `gc_frames`) with the largest median duration must be the one whose frames are multiples of `gc_frames`, the director's cycle frames. CSV row *j* is frame `bench_start_frame` + 1 + *j*: every cycle-start row must land on a multiple of `gc_frames`. Then, per captured cycle, bracket − floor and `CyclePauseMs` against the trace's duration for the **same frame**; for every other frame, bracket − trace, which is the non-GC work the floor is meant to remove. The differences are reported, not judged. *Replaced after the first successful validation:* the first version called every trace event over 10× the median a "cycle frame" and compared distributions. That also caught the purge frames two frames after each cycle (22 such events for 12 cycles), so it compared cycle-start frames with a mix of cycle and purge frames (`09` S2-6) |
| `--label` | Picks the newest traced, non-priming run whose **batch label** is exactly the one given (a regular expression on the batch-name prefix, so a label like `E0` can't match a config name) |
| `read_events(out_csv)`, `--reuse-export` | Reads an export's durations in start order. With `--reuse-export` the comparison runs on the export already written for that run (it must be newer than the trace), so a change to the comparison needs no Unreal process and no queue job |

### D7. `check_citations.py`

| Part | What it does, and why |
|---|---|
| Purpose | Phase 6's re-check of every `File:line` engine citation in the docs. It only reads engine files, so it needs no job queue, but it shouldn't run during another project's benchmark |
| The file map | Short names (`GarbageCollection.cpp`, `LevelTick.cpp`, …) map to their full paths; anything else is looked up under `Engine/Source`, `Engine` and `Engine/Plugins` |
| Shorthand citations | A `:lines` after a full citation refers to the last file named in the same section. If it falls outside that file, the citation is listed for a person to check, not failed |
| The content check | At least one distinctive word from the same table row or line (an identifier, a CamelCase or code word of six or more letters, not a path component or a common word) must appear in the cited lines ±3. It triages; it can't prove a citation right. Every citation it lists was checked by hand (`09`, Phase 6) |
| Exit code | 1 if any full citation doesn't resolve (file missing, lines beyond the end); the review list doesn't change it |

### D8. `make_charts.py`

Draws the README's two charts (`Media/gc_pause_vs_items.png`, `Media/u1_tradeoff.png`) with matplotlib, from recorded data only.
- `matplotlib.use("Agg")` renders without a display.
- **Chart 1** (pause against item count): the numbers are typed in from the batch summaries, with each batch named in a comment. The x axis is logarithmic for N.
- **Chart 2** (rewritten 2026-12-21): U1 at 100,000 items before and after the cluster fix, with U0 for scale. It **reads the batch manifests** in `Benchmarks\Raw` instead of typed-in numbers: `across_runs(manifest, config)` returns the median across the measured runs of each run's cycle-pause p95 and of each run's largest `ClusterMs`. The "before" bar comes from Batch A (`2026-11-21_063108_s6batchA`), the other two from the newest batch labelled `mp_u1after`; the footnote under the chart names both.
- The flawed U1 is drawn hatched and outlined, the two current designs solid, and every bar carries its value, so the chart doesn't depend on colour alone. Two panels with one y axis each, never two scales on one axis.

---

## Part N · The Showcase director (`GCBShowcaseDirector.h/.cpp`; game module, media only, Stage B 2026-12-21)

**Media only.** No benchmark, test or bench map uses this actor; it exists only in the git-ignored Showcase maps (Part S). It changes nothing the workload or the collector does: the Showcase runs `UGCBBenchmarkSubsystem` with its usual switches (Part C), and this actor only **listens** to the plugin's per-frame GC record and makes it visible.

### N1. `GCBShowcaseDirector.h`

| Line(s) | What it does, and why |
|---|---|
| `#include "GameFramework/Actor.h"`, `"GCBShowcaseDirector.generated.h"` last | An actor, because it is placed in a map and holds references to other placed actors (the beacons). The generated header must be the last include (UHT's rule) |
| `class ALight; class AStaticMeshActor; class UMaterialInstanceDynamic; struct FGCBudgetFrameStats;` | Forward declarations: the header only stores pointers and takes a reference, so it doesn't pull in four engine headers for every file that includes it |
| `UCLASS() class AGCBShowcaseDirector : public AActor` | No `GCBUDGET_API`: nothing outside the module uses the class. No Blueprint specifiers: the scene script sets its properties through reflection, and nothing in a Blueprint needs it |
| `virtual void Tick(float) override` (public), `BeginPlay`/`EndPlay` (protected) | The same access as `AActor` declares them |
| `void HandleFrameStats(const FGCBudgetFrameStats& Stats)` | The delegate's callback. By `const&`: the record is a small struct, copied once by the broadcaster, read here |
| `UPROPERTY(EditAnywhere, Category = "Showcase") TArray<TObjectPtr<ALight>> BeaconLights` | **Set by the scene script** (`ue_build_scene.py`, `set_editor_property("beacon_lights", …)`), saved in the map. `EditAnywhere` makes the property visible to the editor and to editor Python; a `UPROPERTY` reference is also what keeps the pointed-to actors known to the GC and fixed up on load. `TObjectPtr` is the engine's recommended member pointer (lazy load, access tracking in the editor). `ALight`, not `APointLight`: any light kind would do |
| `TArray<TObjectPtr<AStaticMeshActor>> BeaconLenses` | The lens meshes. Their material has a scalar parameter `Glow` (0..1), made by the scene script (`M_SC_BeaconLens`) |
| `float PulseSeconds = 0.9f`, `meta = (ClampMin = "0.05")` | How long a flash fades. 0.9 s fits inside the 2 s between GC requests, so each cycle is its own flash. The clamp stops a zero that would divide by zero in `Tick` |
| `UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> LensMaterials` | The dynamic materials made at play time. A `UPROPERTY` so the GC sees them (a plain `TArray` of raw pointers would let them be collected while still used); `Transient` because they must never be saved into the map |
| Plain members: `FullIntensities`, `FrameStatsHandle`, `ConfigName`, `Items`, `GCFrames = 120`, `bHud`, `MinGlow`, `LastCycleTime = -1.0`, `Cycles`, `LastPauseMs`, `LastUObjects` | Run state that nothing outside needs and the GC doesn't care about (no object pointers). `GCFrames` defaults to the bench subsystem's own default, so the status line is right when the switch is absent. `LastCycleTime < 0` means "no cycle yet" |

### N2. `GCBShowcaseDirector.cpp`

| Line(s) | What it does, and why |
|---|---|
| Includes: `LightComponent.h`, `StaticMeshComponent.h`, `Engine.h` (for `GEngine`), `Light.h`, `StaticMeshActor.h`, `World.h`, `GCBudgetTelemetrySubsystem.h`, `MaterialInstanceDynamic.h`, `CommandLine.h`, `Parse.h` | Only what the file calls. The telemetry header comes from the plugin, which is already a public dependency of the game module (`05` A3) |
| `#include UE_INLINE_GENERATED_CPP_BY_NAME(GCBShowcaseDirector)` | The module's existing pattern: the generated `.gen.cpp` is compiled inside this file |
| `DEFINE_LOG_CATEGORY_STATIC(LogGCBShowcase, Log, All)` | Its own log category, so the capture script can match its lines without catching the bench's |
| `namespace GCBShowcase { const FName GlowParameter(TEXT("Glow")); }` | The parameter name, made once. An `FName` is a lookup in the name table; building it every frame would repeat that lookup |
| Constructor: `PrimaryActorTick.bCanEverTick = true`, a root `USceneComponent` | It ticks to fade the flash and redraw the status lines. The GC record itself arrives by delegate, not by polling. The root component gives the actor a transform, so it can be placed |
| `BeginPlay`: `FParse::Value(FCommandLine::Get(), TEXT("GCBConfig="), ConfigName)`, `GCBItems=`, `GCBGCFrames=` | The **same switches the bench subsystem reads** (`GCBBenchmarkSubsystem.cpp`, `ReadRunSettings`), read again only for the status line. Nothing is passed between the two: the director never needs the subsystem's state |
| `GCBShowcaseGlow=` → `MinGlow`, clamped to 0..1 | The floor of the beacons' level: 0 for the video (dark until a cycle), 1 for the beacon still, where the lens must be lit whatever the GC is doing |
| `bHud = FParse::Param(…, TEXT("GCBShowcaseHud"))` | The status lines only in the real-time capture. Movie Render Queue doesn't draw on-screen debug text anyway (08) |
| Loop over `BeaconLights`: `Light->GetLightComponent()` (`Light.h:85`), `Component->Intensity` (`LightComponentBase.h:37`) | Stores each light's intensity **as placed** as its full-flash value. The scene script owns the numbers; the director only scales them |
| Loop over `BeaconLenses`: `GetStaticMeshComponent()` (`StaticMeshActor.h:71`), `CreateDynamicMaterialInstance(0)` (`PrimitiveComponent.h:1629`) | One dynamic material per lens, made from slot 0's material and assigned to the slot in the same call. A null is added for a missing lens, so the arrays keep their indices |
| `SetBeaconLevel(MinGlow)` | The first frame already shows the right level |
| `GetWorld()->GetSubsystem<UGCBudgetTelemetrySubsystem>()`, `OnFrameStats.AddUObject(this, &ThisClass::HandleFrameStats)` | Binds to the plugin's native multicast delegate. `AddUObject` checks the object is alive before each call; the handle is kept to unbind. The subsystem exists only in Game and PIE worlds, so in the editor's own world nothing is bound |
| The `UE_LOG(… "Showcase: config %s, %d items, GC every %d frames; %d beacon lights, %d lenses; telemetry %s.")` | One line that proves the setup: the render and capture logs were checked for "4 beacon lights, 4 lenses; telemetry bound" |
| `EndPlay`: `OnFrameStats.Remove(FrameStatsHandle)`, `Reset()` | Unbinds before the actor goes away. The subsystem can outlive the actor (a map change), and `AddUObject`'s liveness check is a safety net, not the cleanup |
| `HandleFrameStats`: `LastUObjects = Stats.UObjects` every frame; on `CycleStarts > 0`: `Cycles += CycleStarts`, `LastPauseMs = CyclePauseMs`, `LastCycleTime = GetWorld()->GetTimeSeconds()`, and the log line `"Showcase: GC cycle %d, pause %.2f ms, %d UObjects at %.2f s"` | A frame in which a cycle started is exactly what the plugin reports (`05` B1). **World time**, not wall time, so in a Movie Render Queue render (which steps the world per temporal sample) the flash lasts the same in the film as in real time. The log line is what `capture_gameplay.py` reads to place every cycle on the video's time line |
| `SetBeaconLevel(Level)`: `Component->SetIntensity(FullIntensities[i] * Level)` (`LightComponent.h:286`), `Material->SetScalarParameterValue(Glow, Level)` (`MaterialInstanceDynamic.h:24`) | Light and lens move together. Null checks for every entry: a beacon deleted from the map must not crash the run |
| `Tick`: `Age = now − LastCycleTime`, `Fade = clamp(1 − Age / PulseSeconds, 0, 1)`, `Level = max(MinGlow, Fade²)` | Full at the cycle's frame, then a quadratic fade: quick at first, then a soft tail, which reads as a flash rather than a ramp. Every frame, because the fade is continuous; the cost is four lights and four materials |
| `ShowStatusLines`: two `FString::Printf` lines, `FText::AsNumber` for thousands separators | Line 1: "Live (this run, illustrative): N UObjects \| GC cycle n, requested every F frames \| last GC pause x ms". Line 2: "GCBudget workload: N items, config X (design)". **"Illustrative" is in the text itself**: a frame cut from the video still says where its numbers come from |
| `GEngine->AddOnScreenDebugMessage(Key, 0.f, FColor::White, …)` with `Key = GetUniqueID() << 1` and `Key \| 1` (`Engine.h:2197`) | A key replaces the message with the same key instead of adding a new one, so the two lines are redrawn in place. 0 s = shown for this frame only; the next tick draws it again. Two keys derived from this actor's id can't clash with other on-screen messages using small fixed keys |

**What a reviewer would flag:** the status lines are built every frame (two `Printf`s and two `FText` formats): trivial at one actor, and only with `-GCBShowcaseHud`. The director reads the command line itself instead of asking the bench subsystem: it duplicates three `FParse` calls, but keeps the bench code free of anything Showcase-specific.

---

## Part S · The Showcase media pipeline (`Tools\fetch_assets.py`, `Tools\annotate.py`, `Tools\fiverr_kit.py`, `Tools\showcase\*`; Stage B, 2026-12-21)

**Media only.** Nothing here produces or changes a result. The plugin, the workload, the stores, the bench map (`/Engine/Maps/Templates/Template_Default`), the bench configs and the bench package (`Build\`) are untouched, and every number in the media is copied from a bench result in 09. The pipeline exists so the screenshots and videos can be rebuilt from git: the art is downloaded and checked against pinned hashes, and the map, materials, cameras and presets are written by scripts. The generated content (`GCBudget\Content\Showcase\`), the art (`GCBudget\ArtSource\`) and the Showcase package (`Build_Showcase\`) are git-ignored. The pipeline was copied from UE5-TestTrust's and adapted; nothing in it refers to another project's folder.

`fetch_assets.py` → `ue_import_assets.py` → `ue_build_scene.py` → `ue_build_sequences.py` → `run_mrq.py` / `render_shots.py` → `package_showcase.bat` → `capture_gameplay.py` (`--probe`, then one take per configuration) → `make_videos.py` (`cards`, `retime`, `gameplay`, `cinematic`) → `make_stills.py` (`raw`, `debug`, `compare`, `cover`, `annotated`) → `fiverr_kit.py`

**Decisions recorded here** (the "why" of the scene):
- **Theme: "Night Shift".** A steel distribution warehouse on a rainy night: five rack faces of pallet racking (300 pallet slots, about 86 % filled with boxes, crates, barrels, bags and containers), high-bay lamps over the aisles in use, a polished concrete floor with painted lines, and one dock door open to a wet yard under sodium street lamps. GCBudget is about what a hundred thousand small items cost the garbage collector, so the picture is a store holding thousands of things. A different place and light from UE5-UpdateBudget's blue-hour lake, UE5-SpawnPacer's sunset cove and UE5-TestTrust's morning timber shed.
- **The bench's own workload runs underneath.** Every render and the real-time run start `UGCBBenchmarkSubsystem` with its normal switches (`-GCBConfig`, `-GCBItems=100000`, `-GCBGCFrames`), unchanged (Part C). The director (Part N) only listens to the plugin's per-frame GC record and flashes four amber beacons on each GC cycle. The pallets in the picture are meshes; the 100,000 items are the workload's, in memory.
- **What the real-time run shows is the bench's comparison.** Three takes of the packaged Showcase build, one each for U0, U1 and S0, with `stat unit` and its graph on screen. The captions carry the bench numbers for those configurations (09); the on-screen values are labelled illustrative.
- **The bench path is not touched.** Lumen and mesh distance fields are turned on only for the Showcase (its post-process volume; `-ini:` per process; `-AdditionalCookerOptions` for its cook). The editor plugins the scripts need are switched on per process and are not in the `.uproject`. The bench package script now names its map (S7), so a future bench package can't pick up the Showcase art.

### S1. `Tools\fetch_assets.py`, `Tools\assets_manifest.json`, `Tools\assets_lock.json`, `CREDITS.md`

`fetch_assets.py` is the portfolio's shared tool, copied unchanged.

| Part | Why |
|---|---|
| `assets_manifest.json`: 45 entries: 1 HDRI (`kloppenheim_04`, the sky through the open door), 43 Poly Haven models and texture sets at 2k, 2 audio files by URL | Written by hand; one entry per asset the scene uses. **Pruned after the scene was final:** four assets fetched for early versions of the scene and no longer placed (a plastic container, a roller-shutter door, a caged lamp, an air duct) were removed from the manifest, the lock and `ArtSource`, so the credits list only what is used |
| Only CC0 sources: Poly Haven by source; a `url` entry must state `CC0 1.0` or `Public Domain` | Each `url` entry's page was read before adding it: the rain ambience (Ove Melaa's "Rain ambient", long version) and the music bed ("Factory ambiance" by yd) are CC0 on their OpenGameArt pages |
| `assets_lock.json`: size and SHA-256 of every file, pinned on first download | A later fetch that gets different bytes stops with an error instead of silently changing the art |
| `CREDITS.md`, generated from the manifest (`--credits`) | One row per asset with author, licence and link. CC0 needs no attribution; it is given anyway. Its shared sentence about Epic's mannequins says "where characters appear": none appear in GCBudget's scene |

### S2. `ue_python.bat`

Runs one editor Python file as a commandlet (`-run=pythonscript -script=…`) with `-EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities,SequencerScripting,MovieRenderPipeline` for this process only (`PluginManager.cpp:1546`), `-unattended -nosplash -nullrhi -nosound`. **The `.uproject` is unchanged:** an enabled Movie Render Queue plugin makes every cook try to cook its editor-only widgets. **CRLF line endings:** `cmd.exe` misreads a `.bat` file with LF endings when it contains labels or long lines; the copied file had LF and was converted (07, Showcase table). Python output goes to `GCBudget\Saved\Logs\GCBudget.log`, not to the queue's job log.

### S3. `ue_import_assets.py`

Copied from UE5-TestTrust; only the texture-set list changed. A copy of Epic's default glTF pipeline (`PL_ShowcaseGLTFCombined`): the parts of a model combined into one static mesh, Nanite on, no collision, every mesh forced to a static mesh (some scans are rigged). Poly Haven texture sets import as plain textures (their glTF is only a preview sphere), normal maps as `TC_NORMALMAP`, data maps linear. Writes `Saved/showcase_import_report.json` with every mesh's bounds and material slots: the scene script places every prop from its bounds.

### S4. `ue_build_scene.py`: the map `/Game/Showcase/Maps/Showcase`

Deletes and rebuilds every material and the whole map on each run, so the scene is defined by this file. Units are centimetres; the hall's inside is X −1800..1800, Y −1200..1200, floor at Z 0, roof underside at Z 950.

| Part | Why |
|---|---|
| `make_surface`, `world_uv`, `texture_set` (copied): world-space UVs at a tile size per surface; the floor material draws the painted aisle lines | Walls and floors are stretched cubes; world UVs keep a texture at one scale on every box |
| `south_wall`, `other_walls`, `roof`: a concrete plinth to 120 cm (`PLINTH`), corrugated cladding above, three dock doors (`DOORS_X`) of which the middle one stands open, trusses every 600 cm | The open door is what lets the yard, the rain light and the sodium lamps into the hall's shots |
| `rack`, `pallet`, `load`, `fill_racks`: single-depth racks along X, 10 bays of 270 cm, beam levels at 0/220/440 cm, uprights 640 cm; one north-wall row and two back-to-back doubles (`BLOCKS`, `RACKS`); a pallet per slot with probability `FILL` 0.86 from a seeded `random.Random(LOAD_SEED)`; each pallet gets one load kind from `LOADS` | **Seeded**, so every rebuild places the same goods and a re-rendered still matches the earlier one. The load kinds are weighted to boxes (three of eight) so the racks read as a distribution store, not a scrapyard |
| `rack_ends`: yellow end guards and a **beacon** on the east end of each rack block (3) and one over the open dock door: a dark base (radius 16), an amber lens cylinder (radius 13, 36 cm high, no shadow) and a movable point light 24 cm in front of it (`BEACON_LUMENS` 1800, no shadows, volumetric scattering 1.2) | The director's `BeaconLights` and `BeaconLenses` (Part N). **Found on previews:** the first lens was too small to read in a still, and a brighter, more scattering light (2,500 lm, scattering 2.5) drowned the racks in amber haze (07, Showcase table). The light sits just in front of the lens, and the lens casts no shadow, so the lens can never block its own light |
| `high_bays`: the hanging lamp scan, a glowing diffuser disc and a downward spot light (6000 lm, 4800 K, shadows on) per lamp; `LAMP_PLAN` lights only some lamps of each row | **A night shift lights the aisles in use:** pools of light with dark between them, which is what makes the warehouse look like night. The lamp mesh casts no shadow (it would shadow its own light) |
| `yard_lights`: two sodium street lamps (2100 K) and a security light over the open door outside | The warm-orange yard against the cooler hall light is the scene's colour contrast |
| Sky dome (unlit, the HDRI), sky light (real-time capture), exponential height fog with volumetric fog (`VOL_EXTINCTION` 10.0) | The fog gives every lamp a visible cone; the extinction was raised until the cones read in a still |
| Unbound post-process volume (`POST`): Lumen GI and reflections, manual exposure, bloom, vignette | Lumen for this map only |
| `AGCBShowcaseDirector` placed with `beacon_lights` and `beacon_lenses` set by reflection | The director finds its beacons through saved `UPROPERTY` references, not by searching the world at run time (Part N) |
| `PlayerStart_OutOfView` at Z −20000 | The default pawn spawns at the player start; far below the yard it never appears in a shot |
| `enable_nanite_on_imported_materials()` (copied) | Sets the Nanite usage flag on the imported material instances, so a Nanite mesh does not fall back |

### S5. `ue_build_sequences.py` and `shots.json`

Copied from UE5-TestTrust; only the docstring changed.

| Part | Why |
|---|---|
| `shots.json` → `stills` (two groups: `Full`, 11 fixed cameras run with `--config S0`; `Beacon`, one camera run with `--glow 1.0`), `shots` (6 camera moves, S1–S6, each with its own preset), `live` (the packaged run's camera path, 120 s) | All cameras in one data file: changing a shot is an edit and a re-run. **`Beacon` is its own group** because its lens must be lit in the still whatever the GC is doing: `-GCBShowcaseGlow=1` keeps the beacons at full level (Part N), while every other still and shot shows the beacons as the real GC cycles drive them |
| Stills: one sequence per group, 2 frames per camera, one camera cut each; the first frame of each cut is kept | Movie Render Queue warms up before every camera cut, so each still gets a settled Lumen and TSR history |
| Shots: keys of location + look-at point, rotation computed per key, auto tangents | Two keys give a smooth ease-in and ease-out |
| **Moved after previews:** still P12 (cross aisle), still P05 (beacon close-up) and shot S4 (the high pan) | P12 and P05 were re-framed on their 1080p previews. **S4's first preview ended with a hanging lamp filling a third of the frame**; high cameras now stay south of the first lamp row (07) |
| Presets: `CFG_Preview` (1080p, 1 sample, 64 warm-up), `CFG_ShotPreview` (1080p, 4), `CFG_FinalFast` (4K, 2 temporal samples, 24 warm-up), `CFG_Final` (4K, 4), `CFG_Final8` (4K, 8), `CFG_Still` (4K, 16, 96 warm-up), `CFG_StillPreview` | **Five shots use `CFG_FinalFast`, S5 uses `CFG_Final`.** A 4K frame at 2 samples took about 3.05 s here (09, Stage B); 4 samples for all 1,080 frames would not fit the 75-minute render budget. S5 is the close-up of the crates at 50 mm and f/2.8, where doubled motion-blur edges would show first, so it gets 4 |
| `build_live_map`: `Showcase_Live` (a copy without the render cameras), the live camera and `SEQ_Live` (keys at 0/30/60/90/120 s around the beacon end of the racks), a `LevelSequenceActor` with auto-play and loop | The packaged run needs a moving camera without Movie Render Queue; a separate map, so an auto-playing sequence never fights Movie Render Queue's sequence for the camera |

### S6. `run_mrq.py`, `render_shots.py`

| Part | Why |
|---|---|
| `run_mrq.py`: `UnrealEditor-Cmd.exe <uproject> <map> -game -LevelSequence=… -MoviePipelineConfig=…`, the distance-field `-ini`, the plugins per process, the bench switches `-GCBConfig`, `-GCBItems`, `-GCBGCFrames`, `-GCBWarmup=0`, `-GCBCapture=3600`, `-GCBRunTag=showcase_mrq`, and the director's `-GCBShowcaseGlow` | The workload runs for the whole render (a capture of an hour, which never ends during a shot); nothing it writes is used |
| `-GCBGCFrames = gc_seconds × 30 × samples` | **Movie Render Queue ticks the world once per temporal sample**, so a GC request "every 120 frames" would fire twice as often in a 2-sample render as in real time. Scaling by the preset's sample count keeps one GC cycle per 2 s of film time. **Verified** in the S3 render's log: cycles at world times 2.41, 4.41 and 6.41 s, exactly 2 s apart (09) |
| `render_shots.py stills` / `shots`, `--config`, `--only`; `SAMPLES` per preset | One Movie Render Queue run per group or shot, one queue job for all of them; the shot's own preset unless `--config` is given (previews). Old frames are deleted first; no frame written = exit 3 |

### S7. `package_showcase.bat`, `Tools\package.bat`

| Part | Why |
|---|---|
| `package_showcase.bat`: BuildCookRun with only the live map (`-map`, `-MapsToCook=/Game/Showcase/Maps/Showcase_Live`), its own staging and archive folders under `Build_Showcase\`, distance fields for this cook only (`-AdditionalCookerOptions`); CRLF | Adapted from UE5-TestTrust's. The bench's `Build\` is never written |
| `Tools\package.bat`: `-MapsToCook=/Engine/Maps/Templates/Template_Default` (one line, Stage B) | Without a named map the cooker cooks every map under `Content\`; with the git-ignored `Content\Showcase` on this machine a new bench package would also carry the Showcase art. **The existing `Build\` was not rebuilt**; its file list and hashes were checked before, during and after this stage (09, Stage B) |

### S8. `capture_gameplay.py`

| Part | Why |
|---|---|
| `--config U0\|U1\|S0`, `--items 100000`: the packaged Showcase on `Showcase_Live` in a borderless 1920×1080 window; `-GCBGCFrames=120 -GCBWarmup=0 -GCBCapture=3600 -GCBRunTag=showcase_live_<cfg> -GCBShowcaseHud`; `-ExecCmds=stat unitgraph,stat raw,t.MaxFPS 60`; `-novsync`; `-FORCELOGFLUSH` | The bench's own cadence (a GC request every 120 frames, 2 s at 60 fps). `stat raw` makes the graph plot each frame's own time, so a GC frame shows as a spike. `-FORCELOGFLUSH` writes each log line at once, so the script sees each cycle when it happens |
| `--cvars` → `-dpcvars=r.Shadow.Virtual.Enable=1,sg.GlobalIlluminationQuality=2,sg.ReflectionQuality=2,sg.ShadowQuality=2` | **Render cost for the recording only**, at device-profile priority; nothing is written to a config file. Without it the run held 60 fps on normal frames but GPU p99 was about 17–18 ms, at the edge of the frame (08, Showcase) |
| Log regex `Showcase: GC cycle (\d+), pause ([\d.]+) ms, (\d+) UObjects at ([\d.]+) s` | The director's line (Part N). The video's labels and the retime's GC list come from these, not from planned times |
| Record: waits for `--wait-cycles` logged cycles (5 for every final take: the same part of the camera path, world time about 10–31 s, in all three), then ffmpeg `gfxcapture` of the window, every presented frame with its time stamp, NVENC constant quality; writes `take_<cfg>_raw.mkv` and a `.json` of the cycles | **The same segment for every take**, so U0, U1 and S0 show the same view; the first takes waited a different number of cycles and S0 was recorded on a segment the probe never measured (07) |
| `--probe`: the same run with the CSV profiler (`--probe-frames 2400`, `--probe-skip 600`); frames split into request frames and normal frames by the bench's own CSV column `GCBWorkload/GCTrigger`; every frame over 25 ms listed | Checks the run holds 60 fps before a take. `csv.field_size_limit(1 << 30)`: the CSV profiler's metadata row is longer than Python's default field limit (07) |

### S9. `make_videos.py`, `measure_repeats.py`

| Part | Why |
|---|---|
| `cards`: title card, the bench card (a table of the bench figures, no bars), the end card (bench numbers, CC0 credits, Krish Gangani) and the caption overlays, drawn with Inter (OFL, `Tools\fonts`) | The same type as the annotated stills. Every number is the bench's (09) |
| `retime` → `take_<cfg>_60.mkv` + `.json` | The raw capture holds every frame the game presented, stamped with its arrival at the desktop (165 Hz here). Each frame goes to the 1/60 s slot `max(previous + 1, floor(arrival_slots − JITTER_SLOTS))`, `JITTER_SLOTS` 0.75. **Changed after the first run:** a version that held any frame up 25 ms or longer for its real length held over 120 frames per take, because the desktop's arrival times jitter by ±10 ms around 16.7 ms although the game made 60 frames a second. The slot rule absorbs that jitter, while a frame the game really delivered late still holds the previous one (U1's GC frames do). `STALL_MS` 80 stops the script (record again) |
| `TRIM = 1.2`, `TAKE_SECONDS = 19.5` | The first 1.2 s of a capture are dropped (Windows Graphics Capture starts with a stall); 19.5 s of each take are used |
| `gameplay`: U0 → U1 → S0, 0.5 s cross-fades; per take the phase ("Before", "Tried", "After"), the design, a title and the bench fact (`TAKE_LABELS`); "On-screen timings are illustrative." under every label; rain ambience; H.264 High, CRF 17, 60 fps, AAC | The labels state bench numbers only; the screen's own values are the illustrative ones |
| `caption(..., left=LIVE_LEFT)` | The engine draws its graph bottom-left; the captions start right of it so the graph stays as the game drew it |
| `repeats`: repeated frames of the finished file, overall and per take | The smoothness rule: under 2 % repeated frames and no run of 3; the script fails if it doesn't hold. U1's own GC hitches are real held frames and show in its share (09) |
| `cinematic`: title → S1 → S2 → S3 → bench card → three real-time clips (U0, U1, S0; 6 s each from 2.0 s of each take, scaled up from 1080p and captioned as such) → S4 → S5 → S6 → end card; 0.8 s cross-fades; rain ambience (from 5 s, volume 0.6) plus the music bed (0.4); H.264 High, yuv420p, CRF 17, `+faststart` | `CUT`: 73.5 s of parts less 11 cross-fades of 0.8 s is 64.7 s, inside the brief's 60–68 s. **The script now stops if the total is outside 60–68 s:** the first encode came out at 58.7 s because the cards and live clips were shorter than the comment above `CUT` said; it printed the length but encoded anyway (07) |
| `-map_metadata -1`, `-fflags +bitexact` | No encoder or source metadata in the files |
| `measure_repeats.py` (shared) | ffmpeg decodes to 480×270 greyscale with `-fps_mode passthrough`; a frame is a repeat when its mean absolute difference from the one before is under 0.1 |

### S10. `make_stills.py`, `annotations.json`, `Tools\annotate.py`

| Part | Why |
|---|---|
| `raw`: the first frame of each still's cut → `Portfolio\Screenshots\Raw\<nn>_<name>.png` (3840×2160) and `Media\Screenshots\Raw\<nn>_<name>_web.jpg` (1920 px) | Full-size files stay out of git; the 1920 px copies are what the README shows |
| `debug VIDEO t name` → stills 13 (U0 take at 7.2 s) and 14 (S0 take at 7.25 s) | Frames of the real-time takes (1920×1080): `stat unit` and the director's status lines can't be in a Movie Render Queue frame. Labelled as real-time frames and not counted among the 4K stills. **Numbering is per call:** a second call started at 13 again and overwrote the U0 name; the stray file was deleted and 14 written directly (07) |
| `compare 7.2 7.25` → `Annotated\08_before_after` | Each side: the whole frame at a third of its size, the director's status lines (`HUD_CROP`) and the first five lines of `stat unit` (`STAT_CROP`) enlarged. **`HUD_CROP` fixed on the first look:** it pointed at an empty strip above the lines (y 40–110 instead of 150–202). Both sides are real frames of the same camera position; nothing is drawn over them |
| `cover` | The 4:3 part of still 01, its lower half darkened towards the bottom edge, so the upload kit's title and numbers read over the floor. The raw still is not changed |
| `annotated`: `annotate.py` on `annotations.json` (six 4K stills), then `debug_annotated` for 06 and 07 | Every value in `annotations.json` is copied from 09; the script computes nothing. **04 was shortened on the first look:** its metrics ran into the body text |
| `debug_annotated`: the gameplay video's caption on the two real-time frames | The note says the live values are illustrative and gives the bench's UObject count and pause beside them, so a frame read on its own can't be mistaken for a bench result |
| Every image is re-saved by Pillow | No renderer or encoder metadata survives |

### S11. `fiverr_kit.json`, `Tools\fiverr_kit.py`

| Part | Why |
|---|---|
| `fiverr_kit.json` | Four 1024×768 images: the cover (the darkened part of still 01 with the project name, one line and three bench numbers: GC pause p95 4.46 → 1.41 ms, live UObjects 136,723 → 35,537, 0 lookup errors), the before/after card, still 02 (the high corner) and still 05 (a beacon) |
| `fiverr_kit.py images / video / doc / text / check` (shared portfolio tool) | Builds the images, encodes the cinematic to under 48 MB at 1080p, renders `Portfolio\Fiverr\Project_Explained.md` to PDF, checks the listing text's limits, and `check` verifies every limit of the kit (`KIT OK`) |

**Weaknesses of the pipeline.**
- **The real-time takes lower render cost** (S8). The cinematic's 4K frames use the project's own settings, so the gameplay video looks slightly different from the film.
- **2 temporal samples** for five of the six 4K shots is a budget decision (S5).
- **The real-time takes are single runs**, and the U1 take's hitches are partly the GPU's frame as well as the GC's: its numbers are illustrative by design, and the bench's are the ones quoted.
- **The scripts have no automated tests.** Their evidence is their output: the logs, the json files and the frames that were looked at (09, Stage B).
