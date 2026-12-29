#!/usr/bin/env python3
"""Compare cold and warm Android runs or inspect saved game and preparation evidence."""

import argparse
from contextlib import contextmanager
import json
import math
import os
from pathlib import Path
import posixpath
import re
import shlex
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

from bench import frame_rows, pct, routes

TEST_PACKAGE = "dev.nxnative.android"
TITLE = re.compile(r"[0-9A-F]{16}")
MARK = re.compile(r"\[mark\] frame (\d+):.*?, (\d+(?:\.\d+)?) s from process start")
LONG = re.compile(r"\[longframe\] frame (\d+) \((\d+(?:\.\d+)?) s\) whole frame (\d+(?:\.\d+)?) ms")
LAUNCH = re.compile(r"\[nxlaunch\] nxnative (\S+) \(([^)]+)\)(?:, (\w+) build)?, host \S+; .*? ([0-9A-F]{16}) version (\d+)")
SCENE = re.compile(r"(?:replaced by SGSR 1: |DLSS stand-in: GSR2 depth VkFormat \d+ )(\d+x\d+)")
RSS = re.compile(r"\[mem\] rss: total (\d+) MiB \(pss (\d+), in swap (\d+)\)")
MEMINFO = re.compile(r"TOTAL PSS:\s+(\d+)\s+TOTAL RSS:\s+(\d+)\s+TOTAL SWAP PSS:\s+(\d+)")
GPU_PASS = re.compile(r"shader parts before play: (\d+) parts made in (\d+(?:\.\d+)?) s .*?, "
                      r"(\d+) the driver refused, (\d+) left, result (-?\d+)")
FAILURE = re.compile(r"\[dm\] (?:\[RED\] )?(?:CRASH sig=|FATAL\b)|Fatal signal \d+|fence .* not reached|VK_ERROR_DEVICE_LOST")
GRAPHICS = re.compile(r"\[vk\] driver:|\[RED\].*(?:shader|pipeline|GPU hang)|(?:draws|dispatches) [^;]*skipped|skipped (?:draws|dispatches)", re.I)
CACHE = re.compile(r"\[vk\] pipeline cache (.+?): (\d+) bytes read")
RECIPES = re.compile(r"\[vk\] prewarm list (.+?): \d+ pipeline keys \((\d+) of earlier runs on this device, (\d+) more")
PNG = b"\x89PNG\r\n\x1a\n"
DRAINED = "[nvn] graphics suspended: in-flight GPU work drained"


def game_info(log):
    # A restart can repeat even the same build, title and frame numbers.
    if any(log.count(f"[nxlaunch] {field} ") > 1 for field in ("build", "nxnative", "device")):
        raise ValueError("multiple game launches in one log, report each launch separately")
    tag = re.search(r"\[nxlaunch\] build (.+)", log)
    device = re.search(r"\[nxlaunch\] device ([^;\n]+)", log)
    home = re.search(r"\[nxlaunch\] env HOME=[^\n]+/Android/data/([\w.]+)/files\b", log)
    launch = LAUNCH.search(log)
    return {
        "build_tag": tag[1].partition(" · signer ")[0] if tag else None,
        "version": launch[1] if launch else None,
        "commit": launch[2] if launch else None,
        "build_kind": launch[3] if launch else None,
        "title_id": launch[4] if launch else None,
        "game_version": int(launch[5]) if launch else None,
        "device": device[1] if device else None,
        "package": home[1] if home else None,
        "window_crops": list(dict.fromkeys(re.findall(r"\[nvn\] WindowCrop \d+,\d+ (\d+x\d+)", log))),
        "scene_sizes": list(dict.fromkeys(SCENE.findall(log))),
    }


def preparation(path, game, gpu_log):
    job = json.loads(path.read_text())
    if not isinstance(job, dict) or job.get("format") != 2:
        raise ValueError("expected an on-device job.json in format 2")
    title, version, state = job.get("title_id"), job.get("version"), job.get("state")
    if not (isinstance(title, str) and TITLE.fullmatch(title) and type(version) is int and version >= 0
            and state in ("pending", "running", "paused", "failed", "done")):
        raise ValueError("invalid job title, version or state")
    apk = job.get("apk", {})
    if not (isinstance(apk, dict) and type(apk.get("version_code", 0)) is int
            and all(isinstance(job.get(key, False), bool) for key in ("code_only", "gpu_complete"))):
        raise ValueError("invalid job build or preparation flags")
    if game.get("title_id") and (title, version) != (game["title_id"], game["game_version"]):
        raise ValueError("preparation and game log refer to different titles or versions")
    # Job.save updates this wall clock again on resume or recheck. A step's 'started'
    # uses elapsedRealtime, so it cannot be subtracted from either timestamp.
    start, end = job.get("created"), job.get("updated")
    complete = state == "done" and type(start) is int and type(end) is int and 0 < start <= end
    passes = []
    if gpu_log:
        for made, seconds, refused, left, status in GPU_PASS.findall(gpu_log.read_text(errors="replace")):
            passes.append({"parts": int(made), "seconds": float(seconds), "refused": int(refused),
                           "left": int(left), "result": int(status)})
    return {
        "title_id": title, "game_version": version, "state": state,
        "apk_version_code": apk.get("version_code"),
        "code_only": job.get("code_only", False), "gpu_complete": job.get("gpu_complete", False),
        "created_to_updated_s": (end - start) / 1000 if complete else None,
        "gpu_passes": passes,
    }


def peaks(rows, fields):
    return {"samples": len(rows), **{key: max(column) for key, column in zip(fields, zip(*rows))}}


def dumpsys_memory(snapshots, package):
    if not snapshots:
        return None
    dumps = []
    process = None
    for path in snapshots:
        text = path.read_text(errors="replace")
        processes = re.findall(r"MEMINFO in pid (\d+) \[([^\]]+)\]", text)
        totals = MEMINFO.findall(text)
        if (len(processes) != 1 or len(totals) != 1 or (process and process != processes[0])
                or not re.fullmatch(r"[\w.]+:game", processes[0][1])):
            raise ValueError(f"expected snapshots of a single game process: {path}")
        process = processes[0]
        dumps.append([int(value) / 1024 for value in totals[0]])
    pid, name = process
    app = name.partition(":")[0]
    if package and app != package:
        raise ValueError("memory snapshot and game log refer to different packages")
    return {
        "package": app, "pid": int(pid), "log_match": "package_only" if package else "unverified",
        **peaks(dumps, ("max_pss_mib", "max_rss_mib", "max_swap_pss_mib")),
    }


def memory(log, package, physical_gb, simulated_gb, snapshots):
    # Android's TOTAL PSS can include swap. Keep dumpsys and smaps peaks separate.
    samples = [list(map(int, row)) for row in RSS.findall(log)]
    total = re.search(r"MemTotal (\d+) MiB", log) or re.search(r"MemAvailable \d+ of (\d+) MiB", log)
    return {
        "mode": "simulated" if simulated_gb else "physical" if physical_gb else "unknown",
        "ram_gb": simulated_gb or physical_gb,
        "mem_total_mib": int(total[1]) if total else None,
        "min_available_mib": min(map(int, re.findall(r"MemAvailable (\d+)(?: of \d+)? MiB", log)), default=None),
        "smaps": peaks(samples, ("max_rss_mib", "max_pss_mib", "max_swap_mib")) if samples else None,
        "dumpsys": dumpsys_memory(snapshots, package),
    }


def timing(rows, start, end):
    stamps = [(frame, row["@t_s"]) for frame, row in sorted(rows.items())
              if "@t_s" in row and math.isfinite(row["@t_s"])]
    before = next(((frame, stamp) for frame, stamp in reversed(stamps) if stamp < start), None)
    inside = [(frame, stamp) for frame, stamp in stamps if start <= stamp < end]
    after = next(((frame, stamp) for frame, stamp in stamps if stamp >= end), None)
    values = [rows[frame].get("@frame_ms", 0) for frame, _ in inside]
    covered = bool(
        (before or (inside and inside[0][1] == start)) and after
        and all(math.isfinite(value) and value > 0 for value in values)
    )
    if covered:
        window = ([before] if before else []) + inside + [after]
        covered = all(b == a + 1 and sa <= sb for (a, sa), (b, sb) in zip(window, window[1:]))
    metrics = pauses = None
    if covered:
        metrics = {
            "frames": len(inside),
            "host_fps": round(len(inside) / (end - start), 2),
            "frame_p50_ms": pct(values, 50),
            "frame_p95_ms": pct(values, 95),
            "frame_p99_ms": pct(values, 99),
            "worst_frame_ms": max(values, default=None),
            "frames_over_33_3_ms": sum(value > 33.3 for value in values),
            "frames_over_66_7_ms": sum(value > 66.7 for value in values),
        }
        pauses = {}
        for threshold in (50, 100):
            count = sum(value >= threshold for value in values)
            pauses[f"frames_ge_{threshold}_ms"] = count
            pauses[f"frames_ge_{threshold}_ms_per_min"] = round(count * 60 / (end - start), 2)
    return {
        "metrics": metrics,
        "pauses": pauses,
        "timed_frames_seen": len(inside),
        "first_timing_s": stamps[0][1] if stamps else None,
        "last_timing_s": stamps[-1][1] if stamps else None,
    }


def report(tsv, log_file, shot, exit_file, offset, duration, anchor, observed=None, *,
           route=None, physical_gb=None, simulated_gb=None, meminfo=(), job=None, gpu_log=None):
    log = log_file.read_text(errors="replace") if log_file else ""
    game = game_info(log)
    lines = log.splitlines()
    rows = frame_rows(tsv) if tsv else {}
    mark = MARK.search(log)
    longframes = LONG.findall(log)

    def frame_time(frame, fallback):
        value = rows.get(frame, {}).get("@t_s", fallback)
        return value if value is not None and math.isfinite(value) and value >= 0 else None

    first = frame_time(1, next((float(t) for frame, t, _ in longframes if frame == "1"), None))
    scene = frame_time(int(mark[1]), float(mark[2])) if mark else None
    origin = {"first_timed_frame": first, "scene_mark": scene, "process_start": 0}[anchor]
    start = round(origin + offset, 9) if origin is not None else None
    end = round(start + duration, 9) if start is not None else None
    result = timing(rows, start, end) if start is not None else {"metrics": None, "pauses": None}
    observed_frames = {}
    for frame, stamp, ms in longframes:
        if start is not None and start <= float(stamp) < end:
            observed_frames[int(frame)] = float(ms)
    samples = list(observed_frames.values())
    failures = [line for line in lines if FAILURE.search(line)]
    return {
        "game": game, "route": route,
        "startup": {"first_timed_frame_s": first, "scene_mark_s": scene},
        "memory": memory(log, game["package"], physical_gb, simulated_gb, meminfo),
        "preparation": preparation(job, game, gpu_log) if job else None,
        "window": {"anchor": anchor,
                   "offset_s": offset, "duration_s": duration, "start_s": start, "end_s": end},
        "source": "per-frame TSV" if tsv else "sampled log" if log_file else None,
        "tsv": str(tsv) if tsv else None,
        "log": str(log_file) if log_file else None,
        "application_exit_info": str(exit_file) if exit_file else None,
        "run_status": "failure_logged" if failures else observed or "unobserved",
        "failure_evidence": failures[:8],
        **result,
        "longframe_samples": {
            "entries": len(samples),
            "largest_logged_frame_ms": max(samples, default=None),
            "logged_frames_over_33_3_ms": sum(value > 33.3 for value in samples),
            "logged_frames_over_66_7_ms": sum(value > 66.7 for value in samples),
        } if log_file and start is not None else None,
        "cache_reads": [{"path": path, "bytes": int(size)} for path, size in CACHE.findall(log)],
        "prewarm_reads": [{"path": path, "device_keys": int(device), "profile_keys": int(profile)}
                          for path, device, profile in RECIPES.findall(log)],
        "driver": next((line.partition("[vk] driver: ")[2] for line in lines if "[vk] driver: " in line), None),
        "screenshot": str(shot) if shot else None,
        "graphics_log_evidence": [line for line in lines if GRAPHICS.search(line)][:8],
    }


class Adb:
    def __init__(self, executable, serial):
        self.prefix = [executable] + (["-s", serial] if serial else [])

    def call(self, *args, **kwargs):
        return subprocess.run(self.prefix + list(args), capture_output=True, timeout=30, **kwargs)

    def remote(self, script, *, check=True, data=None):
        return self.call("shell", script, check=check, input=data).stdout.decode(errors="replace").strip()

    def shell(self, *args, check=True):
        return self.remote(shlex.join(args), check=check)

    def pull(self, remote, local):
        if self.remote(f"test -f {shlex.quote(remote)} && echo yes", check=False) != "yes":
            return None
        self.call("pull", remote, str(local), check=True)
        return local


def device_path(path):
    return re.sub(r"^/(?:sdcard|mnt/sdcard|storage/self/primary|mnt/user/0/primary|storage/emulated/legacy)(?=/|$)",
                  "/storage/emulated/0", posixpath.normpath(path))


def registered_game(games_xml, title, requested):
    text = ET.fromstring(games_xml).findtext("./string[@name='list']", "[]")
    games = json.loads(text)
    matches = [card for card in games if card["title_id"].upper() == title
               and (requested is None or device_path(card["game"]) == device_path(requested))]
    if len(matches) != 1:
        raise ValueError(f"expected one registered card for {title}, found {len(matches)}; use --game to select its path")
    game = matches[0]["game"]
    if any(other["title_id"].upper() != title and device_path(other["game"]) == device_path(game)
           for other in games):
        raise ValueError(f"the game's path is also registered to another title: {game}")
    return game


def flush_cache(adb, activity, log, pid, game_pid, timeout):
    count = f"grep -acF {shlex.quote(DRAINED)} {shlex.quote(log)}"
    before = int(adb.remote(count, check=False) or "0")
    # MainActivity is singleTask. Bring it to the front so GameActivity's onStop drains graphics.
    adb.shell("am", "start", "-n", activity)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if int(adb.remote(count, check=False) or "0") > before:
            return "drained"
        if pid() != game_pid:
            return "process_exited"
        time.sleep(0.5)
    return "timed_out"


@contextmanager
def benchmark_env(adb, env_file, run_dir, env):
    # Keep the backup and the exact staged copy for recovery after an interrupted client.
    backup, staged = f"{run_dir}/original.env", f"{run_dir}/staged.env"
    adb.remote(
        f"set -e; if test -f {env_file}; then cp -p {env_file} {backup}; cat {backup}; fi"
        f" > {staged}; cat >> {staged}",
        data=("\n" + "".join(f"{key}={value}\n" for key, value in env.items())).encode(),
    )
    adb.remote(f"set -e; cp {staged} {env_file}.bench; chmod 666 {env_file}.bench; mv {env_file}.bench {env_file}")
    try:
        yield
    finally:
        adb.remote(
            f"set -e; cmp -s {staged} {env_file}; "
            f"if test -f {backup}; then mv {backup} {env_file}; else rm {env_file}; fi"
        )


def run_once(adb, a, game, files, root, side, route, out):
    remote = f"{root}/{side}"
    out.mkdir()
    adb.shell("mkdir", remote)
    save = f"{remote}/save"
    if a.seed:
        adb.shell("cp", "-RL", a.seed, save)
        seed_device = shlex.quote(a.seed + "_device")
        adb.remote(f"if test -d {seed_device}; then cp -RL {seed_device} {save}_device; fi")
    else:
        adb.shell("mkdir", save)

    cache = f"{root}/vk_pipelines.bin"
    tsv = f"{remote}/frames.tsv"
    env = {
        "DM_SAVE": save,
        "DM_SAVE_SYNC": "0",
        "DM_VK_PCACHE": cache,
        "DM_VK_PREWARM_FILE": f"{root}/vk_pipelines.keys",
        "DM_NVN_TSV": tsv,
        "DM_NVN_TSV_CALLS": "0",
        "DM_CTL": f"{remote}/ctl.txt",
        "DM_UNATTENDED": "1",
        "DM_FASTBOOT": "0",
        "DM_KEYS": route["keys"],
        "DM_MARK_DRAWS": a.mark_draws,
        "DM_MARK_KEYS_STOP": "1" if a.stop_keys_at_mark else "0",
    }
    if a.driver is not None:
        env["DM_VK_DRIVER"] = "" if a.driver == "system" else a.driver
    anchor = "scene_mark" if a.mark_draws else "first_timed_frame" if a.from_first_frame else "process_start"

    def pid():
        return adb.shell("pidof", f"{a.package}:game", check=False)

    def logs():
        return set(adb.remote(f"ls -1 {files}/logs/{a.title}-*.log 2>/dev/null", check=False).splitlines())

    if pid():
        raise ValueError(f"{a.package}:game is running; stop the test game before benchmarking")
    activity = f"{a.package}/dev.nxnative.android.MainActivity"
    before = logs()
    env_file = f"{files}/env-{a.title}.txt"
    log_path = None
    result = "start_timeout"
    shot = None
    flush = None
    process = ""
    log_file = None
    exit_file = out / "exit-info.txt"
    try:
        with benchmark_env(adb, env_file, remote, env):
            adb.shell("run-as", a.package, "sh", "-c", f"cmp -s {remote}/staged.env {env_file} && test -w {remote} && test -w {save}")
            processes = [f"{a.package}:{name}" for name in ("game", "readiness", "selftest")]
            services = adb.shell("dumpsys", "activity", "services", a.package)
            jobs = any("ServiceRecord{" in line and re.search(r"(?:GpuPrepare|Layer|Pack)Service\b", line)
                       for line in services.splitlines())
            if jobs or adb.shell("pidof", *processes, check=False):
                raise ValueError(f"{a.package} has an active test, pack, or GPU preparation job")
            try:
                launch = adb.shell("am", "start", "-n", activity, "--es", "frontend_game", game)
                (out / "launch.txt").write_text(launch + "\n")
                if "Error:" in launch or "Exception" in launch:
                    raise ValueError(launch)
                deadline = time.monotonic() + a.start_timeout
                finish = None
                while time.monotonic() < (finish or deadline):
                    current = pid()
                    if not log_path:
                        log_path = next(iter(sorted(logs() - before, reverse=True)), None)
                    if process and current != process:
                        result = "process_exited"
                        break
                    process = current or process
                    if log_path and finish is None:
                        ready = True
                        if a.mark_draws:
                            ready = MARK.search(adb.remote(f"grep -am1 '\\[mark\\]' {shlex.quote(log_path)}", check=False))
                        elif a.from_first_frame:
                            ready = adb.remote(f"grep -m1 '^1[[:space:]]@t_s[[:space:]]' {tsv} 2>/dev/null", check=False)
                        if ready:
                            finish = time.monotonic() + route["from"] + route["secs"] + a.tail
                        else:
                            result = "scene_not_reached" if a.mark_draws else "no_timed_frame"
                    time.sleep(0.5)
                else:
                    if finish is not None:
                        result = "window_elapsed" if process and pid() == process else "process_exited"
            finally:
                try:
                    # Take the display capture after measurement and before stopping the test app.
                    if result == "window_elapsed":
                        activities = adb.shell("dumpsys", "activity", "activities")
                        if any("topResumedActivity" in line and f"{a.package}/dev.nxnative.android.GameActivity" in line
                               for line in activities.splitlines()):
                            png = adb.call("exec-out", "screencap", "-p", check=False).stdout
                            if png.startswith(PNG) and png.endswith(b"IEND\xaeB`\x82"):
                                shot = out / "screen.png"
                                shot.write_bytes(png)
                            flush = flush_cache(adb, activity, log_path, pid, process, a.flush_timeout)
                        else:
                            result = "game_not_foreground"
                    history = adb.shell("dumpsys", "activity", "exit-info", a.package)
                    exit_file.write_text(f"Observed game process PID: {process or 'unknown'}\n\n{history}\n")
                finally:
                    # A launch waiting on Android can still start after our deadline. Stop it before
                    # restoring the env so it cannot open the normal save after the override is gone.
                    adb.shell("am", "force-stop", a.package)
    finally:
        if log_path:
            log_file = adb.pull(log_path, out / "game.log")
        tsv_file = adb.pull(tsv, out / "frames.tsv")

    row = report(tsv_file, log_file, shot, exit_file, route["from"], route["secs"], anchor, result,
                 route=a.route, physical_gb=a.physical_ram_gb, simulated_gb=a.simulated_ram_gb)
    reads = [entry["bytes"] for entry in row["cache_reads"] if entry["path"] == cache]
    row["game_pid"] = int(process) if process.isdigit() else None
    row["cache_flush"] = flush
    row["cache_verified"] = bool(reads and ((reads[0] > 0) == (side == "warm")))
    save_lines = log_file.read_text(errors="replace").splitlines() if log_file else []
    row["save_verified"] = any(
        device_path(line.split("DM_SAVE=", 1)[1].strip()) == device_path(save)
        for line in save_lines if "[nxlaunch] env DM_SAVE=" in line
    )
    row["completed"] = row["run_status"] == "window_elapsed" and row["metrics"] is not None and row["save_verified"]
    print(f"{side}: {row['run_status']}, full timing window {row['metrics'] is not None}, "
          f"isolated save {row['save_verified']}, cache verified {row['cache_verified']}, cache flush {flush}", flush=True)
    return row


def window_args(parser):
    parser.add_argument("--from", dest="offset", type=float, help="seconds from the selected anchor")
    parser.add_argument("--seconds", type=float, help="measurement window duration")
    ram = parser.add_mutually_exclusive_group()
    ram.add_argument("--physical-ram-gb", type=int, help="label an unmodified run with the device capacity")
    ram.add_argument("--simulated-ram-gb", type=int, choices=(8, 12), help="label an externally simulated capacity")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    run = modes.add_parser("run", help="capture a cold/warm pair on an Android test app")
    run.add_argument("--title", type=str.upper, required=True, help="title ID of a ready-to-play card")
    run.add_argument("--game", help="exact registered game path, to select from multiple cards for this title")
    run.add_argument("--package", default=TEST_PACKAGE, help="test package (including a -PnxApp suffix)")
    run.add_argument("--adb", default="adb", help="ADB executable")
    run.add_argument("--serial", default=os.environ.get("NX_SERIAL"))
    run.add_argument("--device-run", required=True, help="new directory name under the test app's files/benchmarks")
    run.add_argument("--out", type=Path, required=True, help="new local output folder")
    seed = run.add_mutually_exclusive_group(required=True)
    seed.add_argument("--seed", help="Android path to a committed benchmark save fixture")
    seed.add_argument("--empty-save", action="store_true")
    replay = run.add_mutually_exclusive_group()
    replay.add_argument("--route", help="route name from the title's bench.tsv")
    replay.add_argument("--keys", default="", help="DM_KEYS sequence, or omit for an idle route")
    anchors = run.add_mutually_exclusive_group()
    anchors.add_argument("--mark-draws", type=int, default=0, help="anchor the window on the first DM_MARK_DRAWS scene")
    anchors.add_argument("--from-first-frame", action="store_true", help="anchor the window on frame 1")
    run.add_argument("--stop-keys-at-mark", action="store_true")
    run.add_argument("--driver", help="system or a custom driver directory on the device (default: launcher setting)")
    run.add_argument("--start-timeout", type=float, default=150, help="seconds to wait for the game log or scene mark")
    run.add_argument("--tail", type=float, default=4, help="seconds after the window before collecting evidence")
    run.add_argument("--flush-timeout", type=float, default=12, help="seconds to wait for the cold/warm cache flush after capture")
    window_args(run)
    ingest = modes.add_parser("report", help="summarize a saved run without connecting to Android")
    ingest.add_argument("--tsv", type=Path)
    ingest.add_argument("--log", type=Path)
    ingest.add_argument("--screenshot", type=Path)
    ingest.add_argument("--exit-info", type=Path)
    ingest.add_argument("--route", help="name of the recorded route")
    ingest.add_argument("--meminfo", type=Path, action="append", default=[], help="saved dumpsys meminfo for the game PID (repeatable)")
    ingest.add_argument("--job", type=Path, help="saved preparation job.json, also accepted on its own")
    ingest.add_argument("--gpu-log", type=Path, help="GPU preparation log from the same job")
    anchors = ingest.add_mutually_exclusive_group()
    anchors.add_argument("--from-mark", action="store_true")
    anchors.add_argument("--from-first-frame", action="store_true")
    window_args(ingest)
    a = parser.parse_args()
    try:
        if a.physical_ram_gb is not None and a.physical_ram_gb <= 0:
            parser.error("--physical-ram-gb must be positive")
        if a.mode == "report":
            if a.gpu_log and not a.job:
                parser.error("--gpu-log requires --job")
            if not (a.tsv or a.log):
                if not a.job or any((a.route, a.screenshot, a.exit_info, a.meminfo, a.from_mark, a.from_first_frame,
                                     a.offset is not None, a.seconds is not None, a.physical_ram_gb, a.simulated_ram_gb)):
                    parser.error("report needs --tsv or --log, or --job for preparation only")
                print(json.dumps({"preparation": preparation(a.job, {}, a.gpu_log)}, indent=2))
                return 0
            route = {}
        else:
            if not (TITLE.fullmatch(a.title) and re.fullmatch(r"dev\.nxnative\.android(?:\.[a-z][a-z0-9]*)?", a.package)
                    and a.package != TEST_PACKAGE + ".play"):
                parser.error("run needs a 16-digit title ID and an Android test app package")
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", a.device_run):
                parser.error("--device-run must be a fresh directory name")
            route = routes(a.title).get(a.route) if a.route else {"keys": a.keys}
            if route is None:
                parser.error(f"unknown route {a.route!r} for {a.title}")

        route["from"] = a.offset if a.offset is not None else route.get("from", 0)
        route["secs"] = a.seconds if a.seconds is not None else route.get("secs", 0)
        if not (math.isfinite(route["from"] + route["secs"]) and route["from"] >= 0 and route["secs"] >= 0.001):
            parser.error("a finite positive window duration and a nonnegative offset are required")
        if a.mode == "report":
            for evidence in (a.screenshot, a.exit_info):
                if evidence and not evidence.is_file():
                    parser.error(f"no such evidence file: {evidence}")
            anchor = "scene_mark" if a.from_mark else "first_timed_frame" if a.from_first_frame else "process_start"
            result = report(a.tsv, a.log, a.screenshot, a.exit_info, route["from"], route["secs"], anchor,
                            route=a.route, physical_gb=a.physical_ram_gb, simulated_gb=a.simulated_ram_gb,
                            meminfo=a.meminfo, job=a.job, gpu_log=a.gpu_log)
            print(json.dumps(result, indent=2))
            return 0

        if a.mark_draws < 0 or (a.stop_keys_at_mark and not a.mark_draws):
            parser.error("--stop-keys-at-mark requires a positive --mark-draws")
        if not (math.isfinite(a.start_timeout) and a.start_timeout > 0 and math.isfinite(a.tail) and a.tail >= 1
                and math.isfinite(a.flush_timeout) and a.flush_timeout > 0):
            parser.error("--start-timeout and --flush-timeout must be positive and --tail at least one second")
        if a.seed:
            a.seed = a.seed.rstrip("/")
            if not a.seed.startswith(("/sdcard/", "/storage/emulated/0/")) or re.search(r"(?:^|/)\.\.?(?:/|$)", a.seed):
                parser.error("--seed must be a shared-storage directory")
        if any("\n" in value or "\r" in value for value in (a.seed or "", a.driver or "", route["keys"])):
            parser.error("save paths, driver paths and key sequences must fit on one line")

        files = f"/sdcard/Android/data/{a.package}/files"
        root = f"{files}/benchmarks/{a.device_run}"
        adb = Adb(a.adb, a.serial)
        # Only a debuggable test app. Resolve the existing card before staging any environment changes.
        games_xml = adb.shell("run-as", a.package, "cat", "shared_prefs/games.xml")
        game = registered_game(games_xml, a.title, a.game)
        if not game.endswith(".nup"):
            prefs = adb.shell("run-as", a.package, "sh", "-c", "if test -f shared_prefs/launcher.xml; then cat shared_prefs/launcher.xml; fi")
            edition = ET.fromstring(prefs).find(f"./boolean[@name='edition_program1@{a.title}']") if prefs else None
            if edition is not None and edition.get("value") == "true":
                raise ValueError("this card's edition switch could launch a different title ID; use a card registered to the edition directly")
        a.out.mkdir()
        adb.shell("mkdir", "-p", f"{files}/benchmarks")
        lock = f"{files}/benchmarks/.lock"
        adb.shell("mkdir", lock)
        try:
            adb.shell("mkdir", root)
            results = {side: run_once(adb, a, game, files, root, side, route, a.out / side) for side in ("cold", "warm")}
        finally:
            adb.shell("rmdir", lock)
        same_driver = bool(results["cold"]["driver"] and results["cold"]["driver"] == results["warm"]["driver"])
        (a.out / "results.json").write_text(json.dumps({
            "title": a.title, "route": route, "device_dir": root, "same_driver": same_driver, "runs": results,
        }, indent=2) + "\n")
        verified = same_driver and results["cold"]["cache_flush"] == "drained"
        return 0 if verified and all(row["completed"] and row["cache_verified"] for row in results.values()) else 1
    except (OSError, ValueError, ET.ParseError, subprocess.SubprocessError) as error:
        detail = error.stderr.decode(errors="replace").strip() if isinstance(error, subprocess.CalledProcessError) and error.stderr else ""
        print(f"error: {error}" + (f"\n{detail}" if detail else ""), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
