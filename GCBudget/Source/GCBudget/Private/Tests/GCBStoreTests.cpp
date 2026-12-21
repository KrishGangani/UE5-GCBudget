// P04 GCBudget (tests) - store-level automation tests: stale references after removal, repopulating to a smaller and a
// larger N, equal checksums across stores, the two smallest stores (N = 0 and 1), U1's one-cluster-per-page claim, and
// a mass expiry followed by a real GC cycle. Run: Tools\run_tests.bat (editor, headless), filter "GCBudget.Stores".

#include "GCBItemDef.h"
#include "GCBObjectItemStore.h"
#include "GCBStructItemStores.h"
#include "GCBWorkload.h"
#include "Misc/AutomationTest.h"
#include "UObject/GarbageCollection.h"
#include "UObject/Package.h"
#include "UObject/UObjectGlobals.h"
#include "UObject/UObjectHash.h"

#if WITH_DEV_AUTOMATION_TESTS

namespace GCBStoreTests
{
	constexpr EAutomationTestFlags Flags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter;
	constexpr uint32 Seed = 7;

	/** The 16 shared definitions, made the way the director makes them. */
	TArray<TObjectPtr<UGCBItemDef>> MakeDefinitions()
	{
		TArray<TObjectPtr<UGCBItemDef>> Defs;
		for (int32 Index = 0; Index < GCBWorkload::NumDefinitions; ++Index)
		{
			UGCBItemDef* Def = NewObject<UGCBItemDef>(GetTransientPackage());
			Def->Index = Index;
			GCBWorkload::MakeDefinition(Seed, Index, Def->DecayQ16, Def->BaseMagnitude);
			Defs.Add(Def);
		}
		return Defs;
	}

	/** A fresh store of each kind that differs in layout: U0 (objects), S1 (structs with a reference), S0 (structs by
	 *  index). U1 is U0 with clustered pages (MakeClusteredStore); U2 differs only in engine GC settings. */
	TArray<TPair<const TCHAR*, UGCBItemStore*>> MakeStores()
	{
		return {
			{ TEXT("U0"), NewObject<UGCBObjectItemStore>(GetTransientPackage()) },
			{ TEXT("S1"), NewObject<UGCBStructRefItemStore>(GetTransientPackage()) },
			{ TEXT("S0"), NewObject<UGCBStructItemStore>(GetTransientPackage()) },
		};
	}

	/** A U1 store: the object store with every page a GC cluster (the editor builds clusters like a packaged game). */
	UGCBObjectItemStore* MakeClusteredStore()
	{
		UGCBObjectItemStore* Store = NewObject<UGCBObjectItemStore>(GetTransientPackage());
		Store->bClusterPages = true;
		return Store;
	}

	/** Advances a store Frames fixed-step frames, as the director does (one tick per frame, then the probe refresh). */
	void Run(UGCBItemStore* Store, int32 Frames)
	{
		for (int32 Frame = 1; Frame <= Frames; ++Frame)
		{
			Store->Update(1);
			Store->RefreshProbe(Frame);
		}
	}
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FGCBStoreStaleAfterExpiryTest, "GCBudget.Stores.StaleAfterExpiry", GCBStoreTests::Flags)
bool FGCBStoreStaleAfterExpiryTest::RunTest(const FString& Parameters)
{
	// Every reference the probe holds must stop resolving once its item is removed, and resolve again once it is
	// re-pointed at the replacement: through weak pointers (U0) and through generational handles (S1, S0).
	const TArray<TObjectPtr<UGCBItemDef>> Defs = GCBStoreTests::MakeDefinitions();
	constexpr int32 Items = 1000;   // the probe pool is min(4096, N) = 1000 references
	for (const TPair<const TCHAR*, UGCBItemStore*>& Entry : GCBStoreTests::MakeStores())
	{
		UGCBItemStore* Store = Entry.Value;
		Store->Populate(Items, GCBStoreTests::Seed, Defs);

		const FGCBProbeResult Fresh = Store->RunProbe(Items);
		TestEqual(*FString::Printf(TEXT("%s: every fresh reference resolves"), Entry.Key), Fresh.Resolved, Items);
		TestEqual(*FString::Printf(TEXT("%s: no errors before removal"), Entry.Key), Fresh.Errors, 0);

		// One update longer than the longest lifetime: every item expires exactly once and is replaced.
		const int32 Expired = Store->Update(GCBWorkload::MaxLifetimeTicks + 1);
		TestEqual(*FString::Printf(TEXT("%s: every item expired once"), Entry.Key), Expired, Items);

		const FGCBProbeResult AfterRemoval = Store->RunProbe(Items);
		TestEqual(*FString::Printf(TEXT("%s: every reference to a removed item is rejected"), Entry.Key), AfterRemoval.Stale, Items);
		TestEqual(*FString::Printf(TEXT("%s: none resolves to the replacement"), Entry.Key), AfterRemoval.Resolved, 0);
		TestEqual(*FString::Printf(TEXT("%s: no errors after removal"), Entry.Key), AfterRemoval.Errors, 0);

		// Re-point the whole pool (8 references per frame) at the current items: they resolve again.
		for (int32 Frame = 1; Frame <= Items / UGCBItemStore::ProbeRefreshPerFrame; ++Frame)
		{
			Store->RefreshProbe(Frame);
		}
		const FGCBProbeResult Refreshed = Store->RunProbe(Items);
		TestEqual(*FString::Printf(TEXT("%s: re-pointed references resolve"), Entry.Key), Refreshed.Resolved, Items);
		TestEqual(*FString::Printf(TEXT("%s: no errors after re-pointing"), Entry.Key), Refreshed.Errors, 0);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FGCBStoreRepopulateTest, "GCBudget.Stores.RepopulateShrinkGrow", GCBStoreTests::Flags)
bool FGCBStoreRepopulateTest::RunTest(const FString& Parameters)
{
	// A store populated again with fewer, then more items must behave exactly like a fresh store of that size: the
	// reset paths the S3-S5 review fixed (09 S4, S5).
	const TArray<TObjectPtr<UGCBItemDef>> Defs = GCBStoreTests::MakeDefinitions();
	const TArray<TPair<const TCHAR*, UGCBItemStore*>> Reused = GCBStoreTests::MakeStores();
	const TArray<TPair<const TCHAR*, UGCBItemStore*>> Fresh = GCBStoreTests::MakeStores();
	for (int32 Kind = 0; Kind < Reused.Num(); ++Kind)
	{
		const TCHAR* Name = Reused[Kind].Key;
		UGCBItemStore* Store = Reused[Kind].Value;

		Store->Populate(3000, GCBStoreTests::Seed, Defs);
		GCBStoreTests::Run(Store, 300);
		Store->Populate(500, GCBStoreTests::Seed, Defs);                 // shrink
		UGCBItemStore* Small = GCBStoreTests::MakeStores()[Kind].Value;
		Small->Populate(500, GCBStoreTests::Seed, Defs);
		TestEqual(*FString::Printf(TEXT("%s: Num after shrinking"), Name), Store->Num(), 500);
		TestEqual(*FString::Printf(TEXT("%s: shrunk = fresh, checksum"), Name), static_cast<int64>(Store->Checksum()), static_cast<int64>(Small->Checksum()));
		TestEqual(*FString::Printf(TEXT("%s: no probe errors after shrinking"), Name), Store->RunProbe(1000).Errors, 0);

		Store->Populate(2500, GCBStoreTests::Seed, Defs);                // grow
		UGCBItemStore* Large = Fresh[Kind].Value;
		Large->Populate(2500, GCBStoreTests::Seed, Defs);
		GCBStoreTests::Run(Store, 600);
		GCBStoreTests::Run(Large, 600);
		TestEqual(*FString::Printf(TEXT("%s: Num after growing"), Name), Store->Num(), 2500);
		TestEqual(*FString::Printf(TEXT("%s: grown = fresh, checksum after 600 frames"), Name), static_cast<int64>(Store->Checksum()), static_cast<int64>(Large->Checksum()));
		TestEqual(*FString::Printf(TEXT("%s: no probe errors after growing"), Name), Store->RunProbe(1000).Errors, 0);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FGCBStoreChecksumsAgreeTest, "GCBudget.Stores.ChecksumsAgree", GCBStoreTests::Flags)
bool FGCBStoreChecksumsAgreeTest::RunTest(const FString& Parameters)
{
	// SC7 at unit level: the same seed and frames give the same checksum in every store, whatever its layout.
	const TArray<TObjectPtr<UGCBItemDef>> Defs = GCBStoreTests::MakeDefinitions();
	TArray<int64> Checksums;   // TestEqual has no uint32 overload (AutomationTest.h:1985-1987)
	for (const TPair<const TCHAR*, UGCBItemStore*>& Entry : GCBStoreTests::MakeStores())
	{
		Entry.Value->Populate(4000, GCBStoreTests::Seed, Defs);
		GCBStoreTests::Run(Entry.Value, 1200);
		Checksums.Add(static_cast<int64>(Entry.Value->Checksum()));
	}
	TestEqual(TEXT("U0 = S1"), Checksums[0], Checksums[1]);
	TestEqual(TEXT("U0 = S0"), Checksums[0], Checksums[2]);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FGCBStoreEmptyAndSingleTest, "GCBudget.Stores.EmptyAndSingle", GCBStoreTests::Flags)
bool FGCBStoreEmptyAndSingleTest::RunTest(const FString& Parameters)
{
	// The two smallest stores: N = 0 (every call must be a harmless no-op) and N = 1 (one lane, one probe reference,
	// and for U1 a page below gc.MinGCClusterSize, which gets no cluster).
	const TArray<TObjectPtr<UGCBItemDef>> Defs = GCBStoreTests::MakeDefinitions();
	TArray<TPair<const TCHAR*, UGCBItemStore*>> Stores = GCBStoreTests::MakeStores();
	Stores.Emplace(TEXT("U1"), GCBStoreTests::MakeClusteredStore());
	TArray<int64> SingleChecksums;
	for (const TPair<const TCHAR*, UGCBItemStore*>& Entry : Stores)
	{
		UGCBItemStore* Store = Entry.Value;

		Store->Populate(0, GCBStoreTests::Seed, Defs);
		TestEqual(*FString::Printf(TEXT("%s: an empty store has no items"), Entry.Key), Store->Num(), 0);
		TestEqual(*FString::Printf(TEXT("%s: nothing expires in an empty store"), Entry.Key), Store->Update(GCBWorkload::MaxLifetimeTicks + 1), 0);
		Store->RefreshProbe(1);
		Store->PrepareForGC();
		const FGCBProbeResult Empty = Store->RunProbe(1000);
		TestEqual(*FString::Printf(TEXT("%s: an empty store resolves nothing"), Entry.Key), Empty.Resolved + Empty.Stale + Empty.Errors, 0);
		TestEqual(*FString::Printf(TEXT("%s: an empty store's checksum is 0"), Entry.Key), static_cast<int64>(Store->Checksum()), static_cast<int64>(0));

		Store->Populate(1, GCBStoreTests::Seed, Defs);
		TestEqual(*FString::Printf(TEXT("%s: one item"), Entry.Key), Store->Num(), 1);
		TestEqual(*FString::Printf(TEXT("%s: the one fresh reference resolves"), Entry.Key), Store->RunProbe(10).Resolved, 10);
		TestEqual(*FString::Printf(TEXT("%s: the one item expires"), Entry.Key), Store->Update(GCBWorkload::MaxLifetimeTicks + 1), 1);
		Store->PrepareForGC();
		const FGCBProbeResult AfterExpiry = Store->RunProbe(10);
		TestEqual(*FString::Printf(TEXT("%s: the reference to the expired item is rejected"), Entry.Key), AfterExpiry.Stale, 10);
		TestEqual(*FString::Printf(TEXT("%s: no errors with one item"), Entry.Key), AfterExpiry.Errors, 0);
		Store->RefreshProbe(1);
		TestEqual(*FString::Printf(TEXT("%s: the re-pointed reference resolves"), Entry.Key), Store->RunProbe(10).Resolved, 10);
		SingleChecksums.Add(static_cast<int64>(Store->Checksum()));
	}
	for (int32 Kind = 1; Kind < SingleChecksums.Num(); ++Kind)
	{
		TestEqual(*FString::Printf(TEXT("%s = U0 with one item"), Stores[Kind].Key), SingleChecksums[Kind], SingleChecksums[0]);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FGCBStoreClusterPerPageTest, "GCBudget.Stores.ClusterPerPage", GCBStoreTests::Flags)
bool FGCBStoreClusterPerPageTest::RunTest(const FString& Parameters)
{
	// U1's design claim: one cluster per page, holding that page's items and nothing else. The store is deliberately
	// NOT rooted here: a rooted object is never absorbed into a cluster (UObjectClusters.cpp:741), which would hide
	// a cluster that swallows the store and, through it, every other page.
	const TArray<TObjectPtr<UGCBItemDef>> Defs = GCBStoreTests::MakeDefinitions();
	UGCBObjectItemStore* Store = GCBStoreTests::MakeClusteredStore();
	constexpr int32 Items = 3000;   // three pages: 1,024 + 1,024 + 952 items
	Store->Populate(Items, GCBStoreTests::Seed, Defs);

	Store->PrepareForGC();
	TestEqual(TEXT("one cluster per page after the first build"), Store->GetClustersRebuilt(), 3);
	TestEqual(TEXT("the largest cluster holds one page's items"), Store->GetLargestClusterObjects(), UGCBItemPage::Capacity);

	// Replace every item (each replacement joins its page's cluster at once), then rebuild as before a GC cycle.
	TestEqual(TEXT("every item expired once"), Store->Update(GCBWorkload::MaxLifetimeTicks + 1), Items);
	Store->PrepareForGC();
	TestEqual(TEXT("one cluster per page after the rebuild"), Store->GetClustersRebuilt(), 3);
	TestEqual(TEXT("the rebuilt clusters hold the current items only"), Store->GetLargestClusterObjects(), UGCBItemPage::Capacity);

	// A page that did not change is not rebuilt.
	Store->PrepareForGC();
	TestEqual(TEXT("unchanged pages are left alone"), Store->GetClustersRebuilt(), 0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FGCBStoreMassExpiryThenGCTest, "GCBudget.Stores.MassExpiryThenGC", GCBStoreTests::Flags)
bool FGCBStoreMassExpiryThenGCTest::RunTest(const FString& Parameters)
{
	// Every item expires in one frame, then a real GC cycle runs: the expired UObjects must be purged (clustered or
	// not), the replacements must survive, and every store must still agree on the simulated state.
	const TArray<TObjectPtr<UGCBItemDef>> Defs = GCBStoreTests::MakeDefinitions();
	TArray<TPair<const TCHAR*, UGCBItemStore*>> Stores = GCBStoreTests::MakeStores();
	Stores.Emplace(TEXT("U1"), GCBStoreTests::MakeClusteredStore());
	constexpr int32 Items = 3000;
	constexpr int32 Pages = 3;

	// The test holds only raw pointers, and each pass below runs a real GC: without a root, the first pass would
	// collect the definitions and the stores of the later passes.
	for (UGCBItemDef* Def : Defs)
	{
		Def->AddToRoot();
	}
	for (const TPair<const TCHAR*, UGCBItemStore*>& Entry : Stores)
	{
		Entry.Value->AddToRoot();
	}

	TArray<int64> Checksums;
	for (const TPair<const TCHAR*, UGCBItemStore*>& Entry : Stores)
	{
		UGCBItemStore* Store = Entry.Value;
		const bool bObjectStore = Store->IsA<UGCBObjectItemStore>();
		Store->Populate(Items, GCBStoreTests::Seed, Defs);
		Store->PrepareForGC();

		TestEqual(*FString::Printf(TEXT("%s: every item expired in one update"), Entry.Key), Store->Update(GCBWorkload::MaxLifetimeTicks + 1), Items);
		TArray<UObject*> Inner;
		GetObjectsWithOuter(Store, Inner);
		TestEqual(*FString::Printf(TEXT("%s: objects inside the store before the GC (pages, live and expired items)"), Entry.Key),
			Inner.Num(), bObjectStore ? Pages + 2 * Items : 0);

		Store->PrepareForGC();
		CollectGarbage(GARBAGE_COLLECTION_KEEPFLAGS, true);

		Inner.Reset();
		GetObjectsWithOuter(Store, Inner);
		TestEqual(*FString::Printf(TEXT("%s: objects inside the store after the GC (pages and live items)"), Entry.Key),
			Inner.Num(), bObjectStore ? Pages + Items : 0);

		for (int32 Frame = 1; Frame <= Items / UGCBItemStore::ProbeRefreshPerFrame; ++Frame)
		{
			Store->RefreshProbe(Frame);
		}
		const FGCBProbeResult Probe = Store->RunProbe(Items);
		TestEqual(*FString::Printf(TEXT("%s: every re-pointed reference resolves after the GC"), Entry.Key), Probe.Resolved, Items);
		TestEqual(*FString::Printf(TEXT("%s: no probe errors after the GC"), Entry.Key), Probe.Errors, 0);
		Checksums.Add(static_cast<int64>(Store->Checksum()));
	}
	for (int32 Kind = 1; Kind < Checksums.Num(); ++Kind)
	{
		TestEqual(*FString::Printf(TEXT("%s = U0 after the mass expiry and the GC"), Stores[Kind].Key), Checksums[Kind], Checksums[0]);
	}

	for (const TPair<const TCHAR*, UGCBItemStore*>& Entry : Stores)
	{
		Entry.Value->RemoveFromRoot();
	}
	for (UGCBItemDef* Def : Defs)
	{
		Def->RemoveFromRoot();
	}
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
