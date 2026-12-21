# Benchmark batch 2026-12-21_130650_mp_u1before

## Environment

```json
{
  "date": "2026-12-21T13:06:50",
  "engine": "5.8.4 (CL 58902052)",
  "build_config": "Development (packaged)",
  "compiler": "MSVC 14.44.35229, Windows SDK 10.0.22621.0",
  "cpu": "Intel(R) Core(TM) i7-14650HX",
  "gpus": "Intel(R) UHD Graphics (driver 32.0.101.7088); NVIDIA GeForce RTX 5070 Laptop GPU (driver 32.0.16.2147)",
  "ram_gb": "31.6",
  "os": "Microsoft Windows 11 Home Single Language build 26300",
  "power_plan": "Power Scheme GUID: 6fecc5ae-f350-48a5-b669-b472cb895ccf  (Turbo)",
  "on_ac_power": true,
  "resolution": "1280x720 windowed, default scalability",
  "common_args": "-windowed -ResX=1280 -ResY=720 -nosound -unattended -deterministic -FPS=60 -novsync -GCBExit -csvStartOnEvent=BenchStart -csvStopOnEvent=BenchEnd -NoVerifyGC -traceautostart=0",
  "traced": false,
  "gc_verification": false,
  "seed": 1,
  "gc_cadence_frames": 120,
  "extra_args": "",
  "cpu_affinity": "0xFFFF (performance cores only; hybrid CPU)"
}
```

## Results

Each cell: median across runs of each run's statistic, then [min-max across runs]. GC metrics as defined in `Tools/csv_stats.py` (01b_Research_Findings.md section 4).

| Config | N | Runs | Cycles | Cycle pause p95 / max (ms) | GC frame ms p95 / max | Spikes /min | Hitches /min | Floor (ms) | UObjects | PhysicalUsedMB | GameThreadTime median (ms) | Update ns/item | Probe ns/lookup | Cluster ms max | Probe errors | Log errors |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| U1 | 10000 | 1 | 10 [10-10] | 1.519 [1.519-1.519] / 1.529 [1.529-1.529] | 1.544 [1.544-1.544] / 1.546 [1.546-1.546] | 0.00 [0.00-0.00] | 0.00 [0.00-0.00] | 0.048 [0.048-0.048] | 45657 [45657-45657] | 1695.7 [1695.7-1695.7] | 1.889 [1.889-1.889] | 16.27 [16.27-16.27] | 50.90 [50.90-50.90] | 21.170 [21.170-21.170] | 0 | 0 |
| U1 | 100000 | 1 | 10 [10-10] | 3.104 [3.104-3.104] / 3.242 [3.242-3.242] | 2.870 [2.870-2.870] / 3.282 [3.282-3.282] | 0.00 [0.00-0.00] | 30.00 [30.00-30.00] | 0.029 [0.029-0.029] | 136755 [136755-136755] | 1422.8 [1422.8-1422.8] | 2.232 [2.232-2.232] | 9.35 [9.35-9.35] | 43.65 [43.65-43.65] | 1252.229 [1252.229-1252.229] | 0 | 0 |

## Checksums (SC7)

Every measured run with the same items, seed and frame count, per configuration:

| N | Seed | Frames | Checksums per configuration | Equal |
|---|---|---|---|---|
| 10000 | 1 | 1501 | U1: 0x83C178D5 | yes |
| 100000 | 1 | 1501 | U1: 0xBD626A07 | yes |

Raw files: `Benchmarks/Raw/2026-12-21_130650_mp_u1before_*` (CSV, run report and log per run) and `2026-12-21_130650_mp_u1before_manifest.json`.
