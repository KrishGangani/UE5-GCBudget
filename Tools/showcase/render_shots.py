"""Render the Showcase's stills groups and camera moves with Movie Render Queue (media only; one queue job).

    python -I -u Tools/showcase/render_shots.py stills [--config CFG_Still] [--only Full ...]
    python -I -u Tools/showcase/render_shots.py shots  [--config CFG_Final] [--only S2_aisle ...]
A shot's own "preset" in shots.json is used unless --config is given (previews).

Every group or shot of Tools/showcase/shots.json is its own run of run_mrq.py (one start of the game per run) with the
director options of its "args", so each one sees the workload in the state it asks for (which store configuration,
GC configuration and cadence). A failure stops at the run that failed; the frames of the runs before it stay on disk.
Output: GCBudget/Saved/MovieRenders/SEQ_Stills_<group>/ and SEQ_<shot>/.
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
# Temporal samples of each preset (ue_build_sequences.py, make_config): run_mrq.py needs them to keep the GC request
# every 2 s of sequence time, because Movie Render Queue ticks the world once per sample.
SAMPLES = {"CFG_Preview": 1, "CFG_ShotPreview": 4, "CFG_FinalFast": 2, "CFG_Final": 4, "CFG_Final8": 8, "CFG_Still": 16,
           "CFG_StillPreview": 16}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["stills", "shots"])
    ap.add_argument("--config")
    ap.add_argument("--only", nargs="*")
    args = ap.parse_args()
    data = json.load(open(os.path.join(HERE, "shots.json"), encoding="utf-8"))
    prefix = "SEQ_Stills_" if args.what == "stills" else "SEQ_"
    default = "CFG_Still" if args.what == "stills" else "CFG_Final"
    for item in data[args.what]:
        if args.only and item["name"] not in args.only:
            continue
        seq = prefix + item["name"]
        preset = args.config or item.get("preset", default)   # --config (previews) wins over a shot's own preset
        print(f"== {seq} {preset} {' '.join(item['args'])}", flush=True)
        code = subprocess.call([sys.executable, "-I", "-u", os.path.join(HERE, "run_mrq.py"), seq, preset,
                                "--samples", str(SAMPLES[preset])] + item["args"])
        if code != 0:
            print(f"{seq} failed with exit {code}", flush=True)
            return code
    return 0


if __name__ == "__main__":
    sys.exit(main())
