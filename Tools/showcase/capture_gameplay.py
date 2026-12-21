"""Real-time capture of the packaged Showcase build for the gameplay video (media only; run it through the queue).

    python -I -u Tools/showcase/capture_gameplay.py --config U0 [--wait-cycles 4] [--seconds 21]
    python -I -u Tools/showcase/capture_gameplay.py --config U1 --probe

Record (default): one take of one store design.
  1. Starts Build_Showcase/Windows/GCBudget.exe on the live map (a slow camera path along the rack ends, where the GC
     beacons stand) in a borderless 1920x1080 window at the top-left of the display, capped at 60 frames per second
     (t.MaxFPS 60, no VSync). The benchmark's own workload runs in it, unchanged (UGCBBenchmarkSubsystem): --config's
     store with --items items, a GC request every 120 frames (2 s at 60 fps, the bench's cadence), the GC timer parked.
     The Showcase director (GCBShowcaseDirector.cpp) flashes the beacons on every GC cycle and, with -GCBShowcaseHud,
     prints the live UObject count and the last cycle's pause. "stat unitgraph" (frame-time lines and graph; it switches
     "stat unit" on, UnrealEngine.cpp:19886-19893) and "stat raw" (each frame's own time on the graph, UnrealClient.cpp:
     455-464) are switched on. Render settings are the Showcase's own plus --cvars.
  2. Waits until the director has logged --wait-cycles GC cycles (warm-up: shaders, Lumen and the window settle; a later
     wait also moves the take further along the camera path) and records --seconds of the window with ffmpeg's
     gfxcapture source (Windows Graphics Capture: it follows the window, not the desktop). Every frame the game presents
     is written once, with the time it reached the desktop (-fps_mode passthrough; max_framerate = the display's refresh
     rate). No frame-rate conversion happens here: make_videos.py "retime" turns the frames into a 60 fps file. NVENC, CQ 14.
  3. Stops the game and writes <out>.json: the capture start time (UTC) and every GC cycle the director logged, in
     capture time, with its pause and UObject count.
Probe (--probe): no recording. The same run with the CSV profiler from the first frame (-csvCaptureFrames=,
  CsvProfiler.cpp:5177); the game exits when the capture is complete (-ExitAfterCsvProfiling, :4309). Prints the frame,
  game-thread, render-thread and GPU times after the first --probe-skip frames, the GC request frames apart (the
  bench's own CSV column GCBWorkload/GCTrigger), and every frame over 25 ms.
Render cost (--cvars): console variables set for this process only, with device-profile priority (-dpcvars=,
  DeviceProfileManager.cpp:737-768). Never written to a config file.
The headline numbers of this project come from the benchmark batches (Benchmarks/), never from this capture.
"""
import argparse
import csv
import ctypes
import datetime as dt
import glob
import json
import os
import re
import statistics
import subprocess
import sys
import time

# Per-monitor-v2 DPI awareness for this script, so window rectangles are physical pixels.
ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
GAME_DIR = os.path.join(ROOT, "Build_Showcase", "Windows")
EXE = os.path.join(GAME_DIR, "GCBudget.exe")
SAVED = os.path.join(GAME_DIR, "GCBudget", "Saved")
GAME_LOG = os.path.join(SAVED, "Logs", "GCBudget.log")
CSV_DIR = os.path.join(SAVED, "Profiling", "CSV")
CAPTURES = os.path.join(ROOT, "Portfolio", "Video", "_capture")
MAP = "/Game/Showcase/Maps/Showcase_Live"
W, H = 1920, 1080
CYCLE = re.compile(r"^\[(\d{4})\.(\d\d)\.(\d\d)-(\d\d)\.(\d\d)\.(\d\d):(\d{3})\].*Showcase: GC cycle (\d+), pause ([\d.]+) ms, "
                   r"(\d+) UObjects at ([\d.]+) s")
TIMES = ("FrameTime", "GameThreadTime", "RenderThreadTime", "GPUTime")


def find_window(timeout_s):
    """The game's top-level window (class UnrealWindow) once its client area covers W x H at the top-left of the screen
    and has kept the same size for three polls in a row; returns (hwnd, client rect in screen pixels)."""
    user32 = ctypes.windll.user32
    end = time.time() + timeout_s
    hwnd, client, same = None, None, 0
    while time.time() < end:
        hwnd = user32.FindWindowW("UnrealWindow", None)
        if hwnd:
            rect = (ctypes.c_long * 4)()
            user32.GetClientRect(hwnd, rect)
            pt = (ctypes.c_long * 2)(0, 0)
            user32.ClientToScreen(hwnd, pt)
            now = (pt[0], pt[1], rect[2], rect[3])
            same = same + 1 if now == client else 0
            client = now
            if same >= 2 and client[:2] == (0, 0) and client[2] >= W and client[3] >= H:
                break
        time.sleep(0.5)
    return hwnd, client


def display_refresh_hz():
    """The primary display's refresh rate (GetDeviceCaps VREFRESH = 116)."""
    hdc = ctypes.windll.user32.GetDC(0)
    hz = ctypes.windll.gdi32.GetDeviceCaps(hdc, 116)
    ctypes.windll.user32.ReleaseDC(0, hdc)
    return hz if hz > 1 else 60


def logged_cycles():
    """Every GC cycle the director has logged so far: [{"cycle", "pause_ms", "uobjects", "world_seconds", "utc"}]."""
    out = []
    if os.path.exists(GAME_LOG):
        for line in open(GAME_LOG, encoding="utf-8", errors="replace"):
            m = CYCLE.match(line.rstrip())
            if m:
                y, mo, d, h, mi, s, ms = (int(g) for g in m.groups()[:7])
                out.append({"cycle": int(m.group(8)), "pause_ms": float(m.group(9)), "uobjects": int(m.group(10)),
                            "world_seconds": float(m.group(11)),
                            "utc": dt.datetime(y, mo, d, h, mi, s, ms * 1000, tzinfo=dt.timezone.utc)})
    return out


def game_command(args, csv_frames):
    # A packaged game is not DPI aware by default ([/Script/Engine.UserInterfaceSettings] bAllowHighDPIInGameMode=False,
    # BaseEngine.ini, read by FSlateApplication::InitHighDPI), so on a scaled display Windows would stretch the back
    # buffer. Turning it on for this run makes -ResX/-ResY physical pixels; -ForceRes stops the engine shrinking the window
    # to fit the work area (GameEngine.cpp:413-414). -FORCELOGFLUSH (OutputDeviceFile.cpp:575) writes every log line at
    # once, so this script sees a GC cycle when it happens. -novsync: UnrealEngine.cpp:2559.
    # The -GCB* switches are the benchmark's own (GCBBenchmarkSubsystem.h); the capture is an hour, so the workload runs
    # for the whole take and no run report is written.
    return [EXE, MAP, "-windowed", f"-ResX={W}", f"-ResY={H}", "-ForceRes", "-WinX=0", "-WinY=0",
            "-ini:Engine:[/Script/Engine.UserInterfaceSettings]:bAllowHighDPIInGameMode=True",
            "-ini:Game:[/Script/EngineSettings.GeneralProjectSettings]:bUseBorderlessWindow=True",
            "-ini:Engine:[/Script/Engine.RendererSettings]:r.GenerateMeshDistanceFields=True",
            f"-GCBConfig={args.config}", f"-GCBItems={args.items}", "-GCBGCFrames=120", "-GCBWarmup=0",
            "-GCBCapture=3600", f"-GCBRunTag=showcase_live_{args.config}", "-GCBShowcaseHud",
            f"-ExecCmds=stat unitgraph,stat raw,t.MaxFPS {args.max_fps}",
            "-novsync", "-FORCELOGFLUSH", "-nosound", "-nosplash", "-log"] + \
        ([f"-dpcvars={args.cvars}"] if args.cvars else []) + ([f"-csvCaptureFrames={csv_frames}"] if csv_frames else [])


def kill(game):
    subprocess.call(["taskkill", "/T", "/F", "/PID", str(game.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def summarize(values):
    v = sorted(values)
    if not v:
        return {}
    return {"median": round(statistics.median(v), 2), "p99": round(v[min(len(v) - 1, int(0.99 * len(v)))], 2),
            "max": round(v[-1], 2)}


def probe(args):
    before = set(glob.glob(os.path.join(CSV_DIR, "*.csv")))
    cmd = game_command(args, args.probe_frames) + ["-ExitAfterCsvProfiling"]
    print("GAME", " ".join(cmd), flush=True)
    game = subprocess.Popen(cmd)
    try:
        game.wait(timeout=600)
    except subprocess.TimeoutExpired:
        kill(game)
        print("probe: the game did not exit by itself", flush=True)
        return 3
    cycles = logged_cycles()
    print(f"CYCLES {len(cycles)}; pauses (ms) of the last 10: {[c['pause_ms'] for c in cycles[-10:]]}", flush=True)
    new = sorted(set(glob.glob(os.path.join(CSV_DIR, "*.csv"))) - before, key=os.path.getmtime)
    if not new:
        print("probe: no CSV written", flush=True)
        return 3
    csv.field_size_limit(1 << 30)            # the CSV's last row holds the run's metadata in one long field
    with open(new[-1], newline="", encoding="utf-8", errors="replace") as f:
        rows = list(csv.reader(f))
    header = rows[0]
    col = {name: header.index(name) for name in TIMES}
    trig = header.index("GCBWorkload/GCTrigger")
    normal, request, slow, t = {k: [] for k in TIMES}, {k: [] for k in TIMES}, [], 0.0
    for n, row in enumerate(rows[1:]):
        try:
            f = {k: float(row[i]) for k, i in col.items()}
            g = float(row[trig])
        except (ValueError, IndexError):
            continue                          # the metadata rows at the end
        t += f["FrameTime"] / 1000.0
        if n < args.probe_skip:
            continue
        for k in TIMES:
            (request if g > 0 else normal)[k].append(f[k])
        if f["FrameTime"] > 25.0:
            slow.append((round(t, 2), "request" if g > 0 else "normal", round(f["FrameTime"], 1)))
    out = {"config": args.config, "frames": len(normal["FrameTime"]) + len(request["FrameTime"]),
           "request_frames": len(request["FrameTime"]),
           "frames_over_16_7_ms": sum(1 for v in normal["FrameTime"] + request["FrameTime"] if v > 16.7),
           "frames_over_25_ms": len(slow),
           "normal": {k: summarize(v) for k, v in normal.items()}, "request": {k: summarize(v) for k, v in request.items()}}
    print("PROBE", json.dumps(out), flush=True)
    for item in slow:
        print("SLOW (s since the first profiled frame, kind, frame ms)", item, flush=True)
    return 0


def record(args):
    out = args.out or os.path.join(CAPTURES, f"take_{args.config}_raw.mkv")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    cmd = game_command(args, 0)
    print("GAME", " ".join(cmd), flush=True)
    game = subprocess.Popen(cmd)
    try:
        hwnd, client = find_window(120)
        if not hwnd:
            print("no game window", flush=True)
            return 2
        print(f"window {hwnd:#x}, client area (x, y, w, h) = {client}", flush=True)
        if not (client[:2] == (0, 0) and client[2] >= W and client[3] >= H):
            print(f"client area does not cover {W}x{H} at 0,0; refusing to record a scaled or clipped capture", flush=True)
            return 4
        end = time.time() + 2.0 * args.wait_cycles + 180.0
        while len(logged_cycles()) < args.wait_cycles:
            if time.time() > end:
                print(f"the director never logged {args.wait_cycles} GC cycles", flush=True)
                return 5
            time.sleep(0.05)

        hz = display_refresh_hz()
        ff = ["ffmpeg", "-hide_banner", "-y", "-f", "lavfi",
              "-i", f"gfxcapture=hwnd={hwnd}:capture_cursor=0:max_framerate={hz}"
                    f":crop_right={client[2] - W}:crop_bottom={client[3] - H},hwdownload,format=bgra",
              "-t", str(args.seconds), "-fps_mode", "passthrough", "-c:v", "h264_nvenc", "-preset", "p5", "-tune", "hq",
              "-rc", "vbr", "-cq", "14", "-b:v", "0", "-pix_fmt", "yuv420p", "-map_metadata", "-1", out]
        print("FFMPEG", " ".join(ff), flush=True)
        start_utc = dt.datetime.now(dt.timezone.utc)
        code = subprocess.call(ff)
    finally:
        kill(game)

    time.sleep(1.0)
    events = [{"cycle": e["cycle"], "pause_ms": e["pause_ms"], "uobjects": e["uobjects"], "world_seconds": e["world_seconds"],
               "capture_seconds": round((e["utc"] - start_utc).total_seconds(), 3)} for e in logged_cycles()]
    meta = {"config": args.config, "items": args.items, "capture_start_utc": start_utc.isoformat(), "seconds": args.seconds,
            "wait_cycles": args.wait_cycles, "max_fps": args.max_fps, "cvars": args.cvars, "capture_hz": hz,
            "events": events, "ffmpeg_exit": code}
    json.dump(meta, open(os.path.splitext(out)[0] + ".json", "w", encoding="utf-8"), indent=1)
    print("META", json.dumps({k: v for k, v in meta.items() if k != "events"}), f"{len(events)} cycles logged", flush=True)
    return code


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True, choices=["U0", "U1", "S0"], help="-GCBConfig: the store design of this take")
    ap.add_argument("--items", type=int, default=100000, help="-GCBItems (the bench's headline size)")
    ap.add_argument("--seconds", type=float, default=21.0)
    ap.add_argument("--wait-cycles", type=int, default=4, help="GC cycles logged before the recording starts")
    ap.add_argument("--max-fps", type=int, default=60, help="t.MaxFPS (UnrealEngine.cpp:12137); 0 = uncapped")
    ap.add_argument("--cvars", default="", help="-dpcvars= for this process only")
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--probe-frames", type=int, default=2400)
    ap.add_argument("--probe-skip", type=int, default=600, help="first frames of the probe left out (warm-up)")
    ap.add_argument("--out")
    args = ap.parse_args()
    if os.path.exists(GAME_LOG):
        os.remove(GAME_LOG)
    return probe(args) if args.probe else record(args)


if __name__ == "__main__":
    sys.exit(main())
