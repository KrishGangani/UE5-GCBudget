"""Render one Showcase Level Sequence with Movie Render Queue from the command line (media only; run it through the queue).

    python -I -u Tools/showcase/run_mrq.py SEQ_Stills_Full CFG_StillPreview [--config S0 --gc-seconds 2 --samples 16]
                                           [--glow 0.0] [-- extra engine args]

The editor binary runs the map in -game mode and Movie Render Queue renders the sequence with the preset, then quits
(-LevelSequence= / -MoviePipelineConfig=: MovieRenderPipelineCommandLine.cpp:148,153; usage example at :203-209).

The world runs the benchmark's own workload (UGCBBenchmarkSubsystem, unchanged) with the bench switches: --config items
of one store design, a GC request every N frames, so the beacons of AGCBShowcaseDirector flash on real GC cycles.
Movie Render Queue ticks the world once per temporal sample, so "every 2 s" is 2 x 30 fps x samples frames here
(--gc-seconds, --samples); the bench itself runs at a fixed 60 Hz with -GCBGCFrames=120. The capture of the bench run
(-GCBCapture) is set to an hour so the workload runs for the whole render; nothing is measured and the run report the
subsystem writes at the end is never reached.
Mesh distance fields (needed by Lumen's software tracing) are switched on for this process only; the project's own
config, which the benchmark uses, keeps the engine default (off).
"""
import argparse
import glob
import os
import subprocess
import sys

UE = r"C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe"
HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.normpath(os.path.join(HERE, "..", "..", "GCBudget"))
UPROJECT = os.path.join(PROJECT_DIR, "GCBudget.uproject")
MAP = "/Game/Showcase/Maps/Showcase"
SHOWCASE_INI = "-ini:Engine:[/Script/Engine.RendererSettings]:r.GenerateMeshDistanceFields=True"
# Movie Render Queue (and the sequence tools) for this process only (-EnablePlugins=, PluginManager.cpp:1546): the .uproject
# doesn't list them, because an enabled Movie Render Queue plugin makes every cook try to cook its editor-only widgets.
PLUGINS = "-EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities,SequencerScripting,MovieRenderPipeline"
FPS = 30


def workload_args(args) -> list:
    """The bench subsystem's switches (GCBBenchmarkSubsystem.h) and the director's (GCBShowcaseDirector.h)."""
    out = []
    if args.config:
        frames = max(1, int(round(args.gc_seconds * FPS * args.samples)))
        out += [f"-GCBConfig={args.config}", f"-GCBItems={args.items}", f"-GCBGCFrames={frames}",
                "-GCBWarmup=0", "-GCBCapture=3600", "-GCBRunTag=showcase_mrq"]
    if args.glow > 0.0:
        out.append(f"-GCBShowcaseGlow={args.glow}")
    return out


def add_workload_options(ap) -> None:
    ap.add_argument("--config", default="S0", help="-GCBConfig (U0, U1, S0; empty = no workload)")
    ap.add_argument("--items", type=int, default=100000, help="-GCBItems")
    ap.add_argument("--gc-seconds", type=float, default=2.0, help="seconds of sequence time between GC requests")
    ap.add_argument("--samples", type=int, default=2, help="the preset's temporal samples (world ticks per frame)")
    ap.add_argument("--glow", type=float, default=0.0, help="-GCBShowcaseGlow: keep the beacons lit at least this much")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("sequence")
    ap.add_argument("preset")
    add_workload_options(ap)
    ap.add_argument("extra", nargs="*", help="extra engine arguments, passed through unchanged")
    args = ap.parse_args()

    out_dir = os.path.join(PROJECT_DIR, "Saved", "MovieRenders", args.sequence)
    for old in glob.glob(os.path.join(out_dir, "*.png")):
        os.remove(old)

    cmd = [UE, UPROJECT, MAP, "-game",
           f"-LevelSequence={'/Game/Showcase/Cinematics/' + args.sequence}.{args.sequence}",
           f"-MoviePipelineConfig={'/Game/Showcase/Cinematics/' + args.preset}.{args.preset}",
           "-windowed", "-resx=1280", "-resy=720", "-unattended", "-nosplash", "-nosound", "-log", "-stdout",
           SHOWCASE_INI, PLUGINS] + workload_args(args) + args.extra
    print("RUN", " ".join(cmd), flush=True)
    code = subprocess.call(cmd)
    frames = sorted(glob.glob(os.path.join(out_dir, "*.png")))
    print(f"MRQ exit {code}; {len(frames)} frames in {out_dir}", flush=True)
    return code if code != 0 else (0 if frames else 3)


if __name__ == "__main__":
    sys.exit(main())
