// P04 GCBudget (showcase) - AGCBShowcaseDirector.

#include "GCBShowcaseDirector.h"

#include "Components/LightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/Light.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "GCBudgetTelemetrySubsystem.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

#include UE_INLINE_GENERATED_CPP_BY_NAME(GCBShowcaseDirector)

DEFINE_LOG_CATEGORY_STATIC(LogGCBShowcase, Log, All);

namespace GCBShowcase
{
	/** The lens material's scalar parameter (written by the scene script's beacon material). */
	const FName GlowParameter(TEXT("Glow"));
}

AGCBShowcaseDirector::AGCBShowcaseDirector()
{
	// Ticks only to fade the beacons out and to redraw the status lines; the GC record arrives through the delegate.
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void AGCBShowcaseDirector::BeginPlay()
{
	Super::BeginPlay();

	// The same switches the benchmark subsystem reads (GCBBenchmarkSubsystem.cpp, ReadRunSettings), for the status line.
	const TCHAR* CommandLine = FCommandLine::Get();
	FParse::Value(CommandLine, TEXT("GCBConfig="), ConfigName);
	FParse::Value(CommandLine, TEXT("GCBItems="), Items);
	FParse::Value(CommandLine, TEXT("GCBGCFrames="), GCFrames);
	FParse::Value(CommandLine, TEXT("GCBShowcaseGlow="), MinGlow);
	MinGlow = FMath::Clamp(MinGlow, 0.f, 1.f);
	bHud = FParse::Param(CommandLine, TEXT("GCBShowcaseHud"));

	for (const ALight* Light : BeaconLights)
	{
		const ULightComponent* Component = Light ? Light->GetLightComponent() : nullptr;
		FullIntensities.Add(Component ? Component->Intensity : 0.f);
	}
	for (const AStaticMeshActor* Lens : BeaconLenses)
	{
		UStaticMeshComponent* Mesh = Lens ? Lens->GetStaticMeshComponent() : nullptr;
		LensMaterials.Add(Mesh ? Mesh->CreateDynamicMaterialInstance(0) : nullptr);
	}
	SetBeaconLevel(MinGlow);

	if (UGCBudgetTelemetrySubsystem* Telemetry = GetWorld()->GetSubsystem<UGCBudgetTelemetrySubsystem>())
	{
		FrameStatsHandle = Telemetry->OnFrameStats.AddUObject(this, &ThisClass::HandleFrameStats);
	}
	UE_LOG(LogGCBShowcase, Display, TEXT("Showcase: config %s, %d items, GC every %d frames; %d beacon lights, %d lenses; telemetry %s."),
		ConfigName.IsEmpty() ? TEXT("none") : *ConfigName.ToUpper(), Items, GCFrames, BeaconLights.Num(), BeaconLenses.Num(),
		FrameStatsHandle.IsValid() ? TEXT("bound") : TEXT("missing"));
}

void AGCBShowcaseDirector::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (UGCBudgetTelemetrySubsystem* Telemetry = GetWorld()->GetSubsystem<UGCBudgetTelemetrySubsystem>())
	{
		Telemetry->OnFrameStats.Remove(FrameStatsHandle);
	}
	FrameStatsHandle.Reset();
	Super::EndPlay(EndPlayReason);
}

void AGCBShowcaseDirector::HandleFrameStats(const FGCBudgetFrameStats& Stats)
{
	LastUObjects = Stats.UObjects;
	if (Stats.CycleStarts <= 0)
	{
		return;
	}
	Cycles += Stats.CycleStarts;
	LastPauseMs = Stats.CyclePauseMs;
	LastCycleTime = GetWorld()->GetTimeSeconds();
	UE_LOG(LogGCBShowcase, Display, TEXT("Showcase: GC cycle %d, pause %.2f ms, %d UObjects at %.2f s"),
		Cycles, LastPauseMs, LastUObjects, LastCycleTime);
}

void AGCBShowcaseDirector::SetBeaconLevel(float Level)
{
	for (int32 Index = 0; Index < BeaconLights.Num(); ++Index)
	{
		ULightComponent* Component = BeaconLights[Index] ? BeaconLights[Index]->GetLightComponent() : nullptr;
		if (Component)
		{
			Component->SetIntensity(FullIntensities[Index] * Level);
		}
	}
	for (UMaterialInstanceDynamic* Material : LensMaterials)
	{
		if (Material)
		{
			Material->SetScalarParameterValue(GCBShowcase::GlowParameter, Level);
		}
	}
}

void AGCBShowcaseDirector::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	// A flash: full at the cycle's frame, then a smooth fade (quadratic) to MinGlow over PulseSeconds of world time.
	float Level = MinGlow;
	if (LastCycleTime >= 0.0)
	{
		const float Age = static_cast<float>(GetWorld()->GetTimeSeconds() - LastCycleTime);
		const float Fade = FMath::Clamp(1.f - Age / PulseSeconds, 0.f, 1.f);
		Level = FMath::Max(MinGlow, Fade * Fade);
	}
	SetBeaconLevel(Level);

	if (bHud)
	{
		ShowStatusLines();
	}
}

void AGCBShowcaseDirector::ShowStatusLines() const
{
	if (!GEngine)
	{
		return;
	}
	const FString Config = ConfigName.IsEmpty() ? TEXT("none") : ConfigName.ToUpper();
	const TCHAR* Design = Config == TEXT("U0") ? TEXT("one UObject per item")
		: Config == TEXT("U1") ? TEXT("one UObject per item, a GC cluster per page of 1,024")
		: Config == TEXT("S0") ? TEXT("structs in one array, generational handles")
		: TEXT("see the benchmark docs");
	const FString Live = FString::Printf(
		TEXT("Live (this run, illustrative): %s UObjects  |  GC cycle %d, requested every %d frames  |  last GC pause %.2f ms"),
		*FText::AsNumber(LastUObjects).ToString(), Cycles, GCFrames, LastPauseMs);
	const FString Setup = FString::Printf(TEXT("GCBudget workload: %s items, config %s (%s)"),
		*FText::AsNumber(Items).ToString(), *Config, Design);
	// Two keys derived from this actor: two lines, replaced every frame rather than stacked. 0 s = this frame only.
	const uint64 Key = static_cast<uint64>(GetUniqueID()) << 1;
	GEngine->AddOnScreenDebugMessage(Key, 0.f, FColor::White, Live);
	GEngine->AddOnScreenDebugMessage(Key | 1, 0.f, FColor::White, Setup);
}
