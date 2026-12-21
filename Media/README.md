# P04 · Media

Charts and the Showcase screenshots. Every number in a chart or a caption comes from the bench batches ([README](../README.md) "Before / after comparison", [09](../Explanation/09_Testing_And_Benchmarks.md)); the Showcase scene measures nothing.

## Charts

Drawn by [`Tools/make_charts.py`](../Tools/make_charts.py) ([05 D](../Explanation/05_Line_By_Line_Code_Explanation.md)). To redraw them: `python -I Tools\make_charts.py`.

| File | What it shows | Batches |
|---|---|---|
| `gc_pause_vs_items.png` | GC cycle pause p95 against item count for each configuration (log x axis) | Batch B `2026-11-21_064925_s6batchB` (the curves) and the S7 check batch `2026-11-21_082841_s7check` (S0 at 100k), values copied from 09 |
| `u1_tradeoff.png` | U1 at 100,000 items before and after the cluster fix, with U0 for scale: pause p95 and the largest cluster rebuild per request frame | `2026-11-21_063108_s6batchA` (before), `2026-12-21_132856_mp_u1after` (after) |

## Showcase screenshots

Git holds 1920 px JPGs. The full-size PNGs (twelve stills at 3840×2160; two real-time frames at 1920×1080) are in the git-ignored `Portfolio/Screenshots/` and in the portfolio's shared drive folder. Made by [Tools/showcase/make_stills.py](../Tools/showcase/make_stills.py) ([05 S10](../Explanation/05_Line_By_Line_Code_Explanation.md)). The scene is **Night Shift**, a distribution warehouse on a rainy night: racks of pallets loaded with boxes, crates, barrels and bags under high-bay lamps, and four amber beacons that flash on every GC cycle of the bench's own workload (100,000 items in memory, run unchanged underneath).

**Raw** (no text added). Stills 01–12 are rendered with Movie Render Queue at 3840×2160, 16 temporal samples (2026-12-21; render times in 09, "Stage B"); the workload runs as S0 in every still. 05 is rendered with the beacons held lit. 13 and 14 are frames of the real-time takes of the packaged build and are not counted as 4K stills:

| File | Shot |
|---|---|
| [01_main_aisle_web.jpg](Screenshots/Raw/01_main_aisle_web.jpg) | Down the main aisle, 24 mm f/5.6: loaded racks on the left, the lamps and the floor lines |
| [02_high_corner_web.jpg](Screenshots/Raw/02_high_corner_web.jpg) | From high in a corner, 18 mm f/8: the rack rows, the hanging lamps and the open floor |
| [03_floor_reflect_web.jpg](Screenshots/Raw/03_floor_reflect_web.jpg) | Low in an aisle, 28 mm f/4: racks on both sides reflected in the polished floor |
| [04_dock_outside_web.jpg](Screenshots/Raw/04_dock_outside_web.jpg) | From the yard through the open dock door, 35 mm f/5.6 |
| [05_beacon_close_web.jpg](Screenshots/Raw/05_beacon_close_web.jpg) | A GC beacon on a rack end beside a hanging lamp, 35 mm f/2.8 (beacons held lit for this still) |
| [06_lamp_cones_web.jpg](Screenshots/Raw/06_lamp_cones_web.jpg) | A narrow aisle under the lamps' cones in the haze, 24 mm f/5.6 |
| [07_rack_up_web.jpg](Screenshots/Raw/07_rack_up_web.jpg) | Looking up between two racks to a lamp, 16 mm f/5.6 |
| [08_exterior_wide_web.jpg](Screenshots/Raw/08_exterior_wide_web.jpg) | The warehouse front at night from the wet yard, 24 mm f/5.6 |
| [09_dock_staging_web.jpg](Screenshots/Raw/09_dock_staging_web.jpg) | Pallets staged at the dock, 28 mm f/4 |
| [10_crates_detail_web.jpg](Screenshots/Raw/10_crates_detail_web.jpg) | Barrels and boxes close up, 50 mm f/2.8 |
| [11_top_down_web.jpg](Screenshots/Raw/11_top_down_web.jpg) | Steeply down over a rack row and the floor, 20 mm f/8 |
| [12_cross_aisle_web.jpg](Screenshots/Raw/12_cross_aisle_web.jpg) | Along the racks from the cross aisle, 24 mm f/5.6 |
| [13_debug_U0_web.jpg](Screenshots/Raw/13_debug_U0_web.jpg) | Real-time frame of the U0 take at 7.2 s: `stat unit`, `stat unitgraph` and the director's status lines. 1920×1080 |
| [14_debug_S0_web.jpg](Screenshots/Raw/14_debug_S0_web.jpg) | Real-time frame of the S0 take at 7.25 s, the same camera position. 1920×1080 |

**Annotated** (Inter captions; values copied from 09 and the README table). 01–05 and 09 are drawn by `Tools/annotate.py` from [Tools/showcase/annotations.json](../Tools/showcase/annotations.json); 06, 07 and 08 by `make_stills.py`:

| File | Caption | Numbers |
|---|---|---|
| [01_overview_annotated_web.jpg](Screenshots/Annotated/01_overview_annotated_web.jpg) | 100,000 items. How many UObjects? | GC pause p95 4.46 → 1.41 ms (U0 → S0); live UObjects 136,723 → 35,537 |
| [02_telemetry_annotated_web.jpg](Screenshots/Annotated/02_telemetry_annotated_web.jpg) | Every GC cycle, measured. | Bracket matches Insights within 0.008 ms per cycle; 0 lookup errors in every run |
| [03_clusters_annotated_web.jpg](Screenshots/Annotated/03_clusters_annotated_web.jpg) | A shorter pause. A longer frame. | U1 pause p95 2.09 vs 4.16 ms (U0, same batch); worst request frame ≈ 26 vs ≈ 7 ms |
| [04_handles_annotated_web.jpg](Screenshots/Annotated/04_handles_annotated_web.jpg) | No UObject per item. | +1 UObject over an empty level; update 2.86 vs 8.46 ns per item (S0 vs U0) |
| [05_flaw_annotated_web.jpg](Screenshots/Annotated/05_flaw_annotated_web.jpg) | One cluster held the whole store. | Worst U1 request frame 1,473.8 → 25.85 ms; hitches per minute 29 → 0 |
| [06_debug_U0_annotated_web.jpg](Screenshots/Annotated/06_debug_U0_annotated_web.jpg) | Every item is a UObject the GC must walk. (real-time frame 13) | Bench: 136,723 UObjects, pause p95 4.46 ms. The values in the picture are the run's own: illustrative |
| [07_debug_S0_annotated_web.jpg](Screenshots/Annotated/07_debug_S0_annotated_web.jpg) | The same items. One extra UObject. (real-time frame 14) | Bench: 35,537 UObjects, pause p95 1.41 ms (indicative). The values in the picture are illustrative |
| [08_before_after_web.jpg](Screenshots/Annotated/08_before_after_web.jpg) | Before/after card: frame 13 beside frame 14, each with the director's status lines and the first five lines of `stat unit` cut out below it, enlarged (1440×1080) | Under each side the bench pause (4.46 ms; 1.41 ms, indicative). On-screen timings are illustrative |
| [09_honest_annotated_web.jpg](Screenshots/Annotated/09_honest_annotated_web.jpg) | Met: SC1–SC4, SC6, SC7. | SC1 and SC2 indicative; SC5 not measured; SC8 not run |

## Videos (not in git)

In the git-ignored `Portfolio/Video/` and the portfolio's shared drive folder. Made by [Tools/showcase/make_videos.py](../Tools/showcase/make_videos.py) ([05 S9](../Explanation/05_Line_By_Line_Code_Explanation.md)); how the real-time part was recorded and checked is in [08 §7](../Explanation/08_Debugging_And_Profiling.md). Both files: H.264 High, yuv420p, `+faststart`, no metadata.

| File | Format | Contents |
|---|---|---|
| `GCBudget_Cinematic_4K.mp4` | 3840×2160, 30 fps, 64.7 s (1,941 frames), AAC 48 kHz, 158.9 MB | Title card (Krish Gangani) → the yard and the open door → down the main aisle (caption: the workload) → along the rack ends past a beacon flashing on a GC cycle (caption: the beacons) → the bench card → three real-time clips of the packaged build, U0, U1 and S0 (scaled from 1920×1080 and captioned as such) → a high pan over the racks → crates close up → a crane up an aisle (caption: the honest result) → end card with the bench numbers, the CC0 credits and Krish Gangani. 0.8 s cross-fades; CC0 rain ambience and a quiet CC0 music bed |
| `GCBudget_Gameplay_1080p60.mp4` | 1920×1080, 60 fps, 57.5 s (3,450 frames), AAC 48 kHz, 61.2 MB | Three real-time takes of the packaged Showcase build, 19.5 s each with 0.5 s cross-fades: U0 (before), U1 (tried), S0 (after), with `stat unitgraph`, `stat unit` and the director's status lines. Each take's label gives the design and its bench numbers; "On-screen timings are illustrative" under every label. Recorded with lower render settings for these runs only (08 §7). Rain ambience only |

**The cinematic, part by part** (`CUT` in `make_videos.py`; 73.5 s of parts, 11 cross-fades of 0.8 s). Every shot is a Movie Render Queue render at 3840×2160 and 30 fps, with the bench workload running as S0 and a GC request every 2 s of film time:

| Part | Seconds used | Source |
|---|---|---|
| Title card | 5.0 | Inter, drawn by `make_videos.py cards` |
| S1 yard approach | 6.0 | 28 mm f/5.6, 2 temporal samples |
| S2 main aisle | 7.0 | 24 mm f/5.6, 2 samples, captioned (the workload) |
| S3 beacon slide | 7.0 | 28 mm f/4, 2 samples, captioned (the beacons) |
| Bench card | 7.0 | "What the garbage collector pays": U0, U1 and S0 at 100,000 items (pause p95, UObjects, worst request frame) as a table with the batches named, drawn by `make_videos.py cards` |
| Real time, U0 | 6.0 | `take_U0_60.mkv` from 2.0 s, scaled to 2160, captioned |
| Real time, U1 | 6.0 | `take_U1_60.mkv` from 2.0 s, scaled to 2160, captioned |
| Real time, S0 | 6.0 | `take_S0_60.mkv` from 2.0 s, scaled to 2160, captioned |
| S4 high pan | 6.0 | 18 mm f/8, 2 samples |
| S5 crates detail | 4.0 | 50 mm f/2.8, 4 samples |
| S6 aisle crane | 6.0 | 24 mm f/5.6, 2 samples, captioned (the honest result) |
| End card | 7.5 | Bench numbers, CC0 credits, Krish Gangani |

**Smoothness of the gameplay recording** (measured by `make_videos.py gameplay` with [Tools/showcase/measure_repeats.py](../Tools/showcase/measure_repeats.py), 2026-12-21; a frame is a repeat when it differs from the one before by less than 0.1 at 480×270 greyscale; the first and last second, the fades, are left out): **36 repeated frames of 3,329 (1.08 %), longest run 2.** Per take: U0 0.72 %, U1 2.07 %, S0 0.45 %; U1's are mostly its GC request frames, which really take about 40 ms in this build (08 §7). The limit is under 2 % and no run of 3 or more.

## Upload kit (not in git)

In `Portfolio/Fiverr/` and the shared drive folder. Built and checked by [Tools/fiverr_kit.py](../Tools/fiverr_kit.py) from [Tools/showcase/fiverr_kit.json](../Tools/showcase/fiverr_kit.json) ([05 S11](../Explanation/05_Line_By_Line_Code_Explanation.md)). `fiverr_kit.py check` prints `KIT OK`.

| File | What it is |
|---|---|
| `01_cover_1024x768.png` | The cover: a 4:3 part of still 01, darkened towards the bottom for the text, with the project name, one line and three bench numbers (GC pause p95 4.46 → 1.41 ms; live UObjects 136,723 → 35,537; 0 lookup errors) |
| `02_before_after_1024x768.png` | The before/after card (annotated 08) |
| `03_warehouse_1024x768.png` | Still 02, the high corner, captioned "100,000 items, one UObject each or one struct array" |
| `04_beacons_1024x768.png` | Still 05, a beacon, captioned with what the beacons show and the art's source (Poly Haven, CC0) |
| `GCBudget_Fiverr.mp4` | The cinematic at 1920×1080, 30 fps, 64.7 s, H.264, 47.6 MB |
| `GCBudget_Project_Explained.pdf` | 7 pages in plain English: problem, investigation, solution and architecture, tests, measured results with their limits, the Showcase. Built from `Project_Explained.md` in the same folder |
| `Fiverr_Portfolio.txt` | Listing title (41 characters) and description (1,133 characters) |
