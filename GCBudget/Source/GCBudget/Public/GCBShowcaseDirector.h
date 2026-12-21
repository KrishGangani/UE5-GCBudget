// P04 GCBudget (showcase) - makes the garbage collector's work visible in the Showcase map: warning beacons that flash
// on every GC cycle, and an on-screen status line read from the project's own telemetry. Media only: no benchmark or
// test uses it, and it changes nothing the workload or the collector does.

#pragma once

#include "GameFramework/Actor.h"
#include "GCBShowcaseDirector.generated.h"

class ALight;
class AStaticMeshActor;
class UMaterialInstanceDynamic;
struct FGCBudgetFrameStats;

/**
 * The Showcase runs the benchmark's own workload: UGCBBenchmarkSubsystem with the usual switches (-GCBConfig=U0|U1|S0,
 * -GCBItems=100000, a GC request every -GCBGCFrames frames), unchanged. This actor only listens. It binds to
 * UGCBudgetTelemetrySubsystem::OnFrameStats, the plugin's per-frame GC record, and on every frame in which a GC cycle
 * started it:
 *  - flashes the beacons placed by the scene script (each light's intensity and each lens's "Glow" material parameter
 *    jump to full and fade out over PulseSeconds of world time);
 *  - logs "Showcase: GC cycle N, pause X ms, Y UObjects at T s" (the capture script reads these lines).
 * With -GCBShowcaseHud it also shows two status lines: the configuration it was started with and the live counts
 * (UObjects, GC cycles, the last cycle's pause). Those numbers are this run's own and illustrative; every result of the
 * project comes from the bench batches.
 *
 * Command line (optional, for the render and capture scripts):
 *   -GCBShowcaseHud          the on-screen status lines (the real-time capture only; Movie Render Queue does not draw them)
 *   -GCBShowcaseGlow=X       keep the beacons at least at X (0..1) all the time, for a still that shows them lit
 */
UCLASS()
class AGCBShowcaseDirector : public AActor
{
	GENERATED_BODY()

public:
	AGCBShowcaseDirector();

	//~ Begin AActor
	virtual void Tick(float DeltaSeconds) override;
	//~ End AActor

protected:
	//~ Begin AActor
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	//~ End AActor

private:
	/** Called by the telemetry subsystem once per frame, at the end of the world tick. */
	void HandleFrameStats(const FGCBudgetFrameStats& Stats);

	/** Sets every beacon light and lens to Level (0 = dark, 1 = full flash). */
	void SetBeaconLevel(float Level);

	void ShowStatusLines() const;

	// --- Set by the scene script -----------------------------------------------------------------------------------------

	/** The beacons' lights. Their intensity in the map is the full-flash intensity. */
	UPROPERTY(EditAnywhere, Category = "Showcase")
	TArray<TObjectPtr<ALight>> BeaconLights;

	/** The beacons' lenses: their material has a scalar parameter "Glow" (0..1). */
	UPROPERTY(EditAnywhere, Category = "Showcase")
	TArray<TObjectPtr<AStaticMeshActor>> BeaconLenses;

	/** How long a flash takes to fade out, in seconds of world time. */
	UPROPERTY(EditAnywhere, Category = "Showcase", meta = (ClampMin = "0.05"))
	float PulseSeconds = 0.9f;

	// --- Run state -------------------------------------------------------------------------------------------------------

	/** One dynamic material per lens, made at BeginPlay. */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> LensMaterials;

	/** Each light's intensity in the map (the full flash), read at BeginPlay. */
	TArray<float> FullIntensities;

	FDelegateHandle FrameStatsHandle;
	FString ConfigName;          // -GCBConfig, as the benchmark subsystem reads it
	int32 Items = 0;             // -GCBItems
	int32 GCFrames = 120;        // -GCBGCFrames (the subsystem's default)
	bool bHud = false;
	float MinGlow = 0.f;         // -GCBShowcaseGlow
	double LastCycleTime = -1.0; // world seconds of the last cycle start; negative = none yet
	int32 Cycles = 0;
	double LastPauseMs = 0.0;
	int32 LastUObjects = 0;
};
