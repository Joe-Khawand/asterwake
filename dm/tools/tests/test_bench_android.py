#!/usr/bin/env python3
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
from bench_android import benchmark_env, flush_cache, main, registered_game, report

TIMING = """frame	name	value
1	@t_s	5.000
1	@frame_ms	10
2	@t_s	5.050
2	@frame_ms	33.3
3	@t_s	5.080
3	@frame_ms	33.4
2	@gpu_ms	9
4	@t_s	5.147
4	@frame_ms	66.7
5	@t_s	5.271
5	@frame_ms	124
6	@t_s	5.300
6	@frame_ms	150
"""
LOG = """[dm] [vk] driver: test driver
[dm] [vk] pipeline cache /bench/vk_pipelines.bin: 128 bytes read (its stamp lists 2 shaders, 0 stale)
[dm] [vk] prewarm list /bench/vk_pipelines.keys: 3 pipeline keys (2 of earlier runs on this device, 1 more from the profile's seed list)
[dm] [mark] frame 1: 400 draws (DM_MARK_DRAWS 400, 5 frames in a row), 5.00 s from process start, wall clock 12345.000
[dm] [longframe] frame 1 (5.00 s) whole frame 10.0 ms
[dm] [longframe] frame 3 (5.08 s) whole frame 33.4 ms
[dm] [longframe] frame 5 (5.27 s) whole frame 124.0 ms
[dm] [longframe] frame 5 (5.27 s) whole frame 124.0 ms
[dm] [longframe] frame 6 (5.30 s) whole frame 150.0 ms
[dm] [RED] vk: GPU hang: fence 7 not reached
"""
LAUNCH = """[nxlaunch] build Asterwake 2.0.1 · abcdef012345 · signer abcde
[nxlaunch] device test device, Android 13 (SDK 33), arm64-v8a; game private; pack private
[nxlaunch] nxnative 2.0.1 (abcdef012345), hotfix build, host libnxhost_generic.so; Example 0100000000000001 version 0
[dm] [nvn] WindowCrop 0,0 1280x720
[dm] [nvn] WindowCrop 0,0 1280x720
[dm] [vk] NDSR upscaler replaced by SGSR 1: 960x540 -> 1280x720
[dm] [vk] image cache limit 512 MiB: images 64 MiB, MemTotal 15100 MiB, MemAvailable 6000 MiB
"""
JOB = {"format": 2, "title_id": "0100000000000001", "version": 0, "created": 1000, "updated": 9512,
       "state": "done", "code_only": True, "apk": {"version_code": 10}, "dump": "private"}


class BenchAndroid(unittest.TestCase):
    def test_imported_game_matches_registered_path_and_title(self):
        title = "0100000000000001"
        game = "/storage/emulated/0/Download/Title & Subtitle [0100000000000001].nup"
        cards = [{"title_id": title, "game": game},
                 {"title_id": title, "game": "/sdcard/Download/Another Build.nup"}]

        def prefs():
            return f'<map><string name="list">{escape(json.dumps(cards))}</string></map>'

        self.assertEqual(registered_game(prefs(), title, game.replace("/storage/emulated/0", "/sdcard")), game)
        with self.assertRaisesRegex(ValueError, "found 2"):
            registered_game(prefs(), title, None)
        with self.assertRaisesRegex(ValueError, "found 0"):
            registered_game(prefs(), title, "/sdcard/Unknown.nup")
        cards.append({"title_id": "0100000000000000", "game": game.replace("/storage/emulated/0", "/sdcard")})
        with self.assertRaisesRegex(ValueError, "another title"):
            registered_game(prefs(), title, game)

    def test_cache_flush_waits_for_new_drain_after_backgrounding(self):
        class FakeAdb:
            def __init__(self):
                self.counts = iter(("1", "1", "2"))
                self.started = None

            def remote(self, command, *, check):
                assert "graphics suspended" in command
                return next(self.counts)

            def shell(self, *args):
                self.started = args

        adb = FakeAdb()
        component = "dev.nxnative.android.test/dev.nxnative.android.MainActivity"
        with patch("bench_android.time.sleep") as sleep:
            result = flush_cache(adb, component, "/bench/test.log", lambda: "123", "123", 12)
        self.assertEqual(adb.started, ("am", "start", "-n", component))
        sleep.assert_called_once()
        self.assertEqual(result, "drained")

    def test_exact_metrics_with_aligned_boundaries(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            tsv, log = root / "frames.tsv", root / "game.log"
            tsv.write_text(TIMING)
            log.write_text(LOG)
            result = report(tsv, log, None, None, 0.05, 0.25, "scene_mark")
            self.assertEqual(result["window"]["end_s"], 5.3)
            self.assertEqual(result["metrics"], {
                "frames": 4, "host_fps": 16.0, "frame_p50_ms": 33.4, "frame_p95_ms": 124.0,
                "frame_p99_ms": 124.0, "worst_frame_ms": 124.0, "frames_over_33_3_ms": 3,
                "frames_over_66_7_ms": 1,
            })
            self.assertEqual(result["run_status"], "failure_logged")
            self.assertEqual(result["startup"], {"first_timed_frame_s": 5.0, "scene_mark_s": 5.0})
            self.assertEqual(result["cache_reads"][0]["bytes"], 128)
            self.assertEqual(result["prewarm_reads"][0]["device_keys"], 2)

    def test_sampled_and_truncated_runs_have_no_full_metrics(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            tsv, log = root / "frames.tsv", root / "game.log"
            log.write_text(LOG)
            for rows in (None, TIMING.split("6\t@t_s")[0], TIMING.replace("4\t@frame_ms\t66.7\n", ""),
                         TIMING.replace("4\t@t_s\t5.147\n", "")):
                if rows is not None:
                    tsv.write_text(rows)
                result = report(tsv if rows else None, log, None, None, 0, 0.3, "first_timed_frame")
                self.assertIsNone(result["metrics"])
                self.assertIsNone(result["pauses"])
                self.assertEqual(result["longframe_samples"], {
                    "entries": 3, "largest_logged_frame_ms": 124.0,
                    "logged_frames_over_33_3_ms": 2, "logged_frames_over_66_7_ms": 1,
                })

    def test_pause_thresholds_are_inclusive_and_end_is_excluded(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "frames.tsv"
            path.write_text(TIMING.replace("66.7", "50").replace("124", "100"))
            row = report(path, None, None, None, 5, .3, "process_start")
            self.assertEqual(row["pauses"], {"frames_ge_50_ms": 2, "frames_ge_50_ms_per_min": 400,
                                             "frames_ge_100_ms": 1, "frames_ge_100_ms_per_min": 200})
            self.assertIsNone(row["startup"]["scene_mark_s"])
            self.assertIsNone(row["memory"]["min_available_mib"])

    def test_release_evidence_is_read_offline_without_inventing_frame_one_or_ram_tier(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "game.log"
            path.write_text(LAUNCH + "[dm] [longframe] frame 3 (5.08 s) whole frame 33.4 ms\n")
            args = ["bench_android.py", "report", "--log", str(path), "--route", "idle", "--from-first-frame", "--seconds", "5"]
            with patch.object(sys, "argv", args), patch("bench_android.Adb") as adb, patch("sys.stdout", io.StringIO()) as out:
                self.assertEqual(main(), 0)
                adb.assert_not_called()
            row = json.loads(out.getvalue())
            self.assertEqual(row["game"], {
                "build_tag": "Asterwake 2.0.1 · abcdef012345", "version": "2.0.1", "commit": "abcdef012345",
                "build_kind": "hotfix", "title_id": JOB["title_id"], "game_version": 0,
                "device": "test device, Android 13 (SDK 33), arm64-v8a", "package": None,
                "window_crops": ["1280x720"], "scene_sizes": ["960x540"],
            })
            self.assertEqual(row["route"], "idle")
            self.assertIsNone(row["startup"]["first_timed_frame_s"])
            self.assertIsNone(row["window"]["start_s"])
            self.assertIsNone(row["pauses"])
            self.assertEqual(row["memory"]["mode"], "unknown")
            self.assertIsNone(row["memory"]["ram_gb"])
            self.assertIsNone(row["memory"]["smaps"])

    def test_repeated_launch_headers_cannot_mix_same_title_restarts(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "game.log"
            for restart in (LAUNCH, LAUNCH.splitlines()[0], LAUNCH.splitlines()[2],
                            LAUNCH.replace(JOB["title_id"], "0100000000000002")):
                path.write_text(LAUNCH + LOG + restart)
                with self.assertRaisesRegex(ValueError, "multiple game launches"):
                    report(None, path, None, None, 0, 5, "process_start")

    def test_simulated_memory_separates_kernel_total_smaps_and_dumpsys(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            log = root / "game.log"
            log.write_text(LAUNCH + "[dm] [mem] rss: total 1800 MiB (pss 1750, in swap 1); MemAvailable 420 of 15100 MiB\n"
                           "[dm] [mem] rss: total 1700 MiB (pss 1630, in swap 16); MemAvailable 520 of 15100 MiB\n")
            snapshots = [root / "one.txt", root / "two.txt"]
            header = "** MEMINFO in pid 123 [dev.asterwake.android:game] **\n"
            snapshots[0].write_text(header + "  TOTAL PSS:  4096   TOTAL RSS:  4608   TOTAL SWAP PSS:  1024\n")
            snapshots[1].write_text(header + "  TOTAL PSS:  3072   TOTAL RSS:  5120   TOTAL SWAP PSS:  1536\n")
            for tier in (8, 12):
                mem = report(None, log, None, None, 0, 5, "process_start", simulated_gb=tier, meminfo=snapshots)["memory"]
                self.assertEqual(mem, {
                    "mode": "simulated", "ram_gb": tier, "mem_total_mib": 15100, "min_available_mib": 420,
                    "smaps": {"samples": 2, "max_pss_mib": 1750, "max_rss_mib": 1800, "max_swap_mib": 16},
                    "dumpsys": {"samples": 2, "pid": 123, "package": "dev.asterwake.android", "log_match": "unverified",
                                "max_pss_mib": 4, "max_rss_mib": 5, "max_swap_pss_mib": 1.5},
                })
            log.write_text(LAUNCH + "[nxlaunch] env HOME=/sdcard/Android/data/dev.asterwake.android/files\n")
            row = report(None, log, None, None, 0, 5, "process_start", meminfo=snapshots)
            self.assertEqual(row["memory"]["dumpsys"]["log_match"], "package_only")
            log.write_text(LAUNCH + "[nxlaunch] env HOME=/sdcard/Android/data/dev.nxnative.android/files\n")
            with self.assertRaisesRegex(ValueError, "different packages"):
                report(None, log, None, None, 0, 5, "process_start", meminfo=snapshots)
            log.write_text(LAUNCH)
            for bad in ("No process found", snapshots[0].read_text().replace("123", "234"),
                        snapshots[0].read_text().replace(":game", ":pack"), snapshots[0].read_text() * 2):
                snapshots[1].write_text(bad)
                with self.assertRaisesRegex(ValueError, "single game process"):
                    report(None, log, None, None, 0, 5, "process_start", meminfo=snapshots)

    def test_preparation_only_reports_a_completed_snapshot_span(self):
        with tempfile.TemporaryDirectory() as temp:
            job = Path(temp) / "job.json"
            job.write_text(json.dumps(JOB))
            gpu = Path(temp) / "gpu.log"
            gpu.write_text("[dm] [vk] shader parts before play: 2 parts made in 0.1 s (50.0 ms each), "
                           "1000 bytes on disk each, 1 the driver refused, 3 left, result 1\n")
            args = ["bench_android.py", "report", "--job", str(job), "--gpu-log", str(gpu)]
            with patch.object(sys, "argv", args), patch("sys.stdout", io.StringIO()) as out:
                self.assertEqual(main(), 0)
            self.assertEqual(json.loads(out.getvalue()), {"preparation": {
                "title_id": JOB["title_id"], "game_version": 0, "state": "done", "apk_version_code": 10,
                "code_only": True, "gpu_complete": False, "created_to_updated_s": 8.512,
                "gpu_passes": [{"parts": 2, "seconds": .1, "refused": 1, "left": 3, "result": 1}],
            }})
            log = Path(temp) / "game.log"
            log.write_text(LAUNCH)
            for change in ({"state": "paused"}, {"updated": 900}, {"updated": None}):
                job.write_text(json.dumps({**JOB, **change}))
                row = report(None, log, None, None, 0, 5, "process_start", job=job, physical_gb=16)
                self.assertIsNone(row["preparation"]["created_to_updated_s"])
                self.assertEqual(row["memory"]["mode"], "physical")
            for change in ({"title_id": "0100000000000002"}, {"version": 1}, {"apk": None}, {"format": 1}):
                job.write_text(json.dumps({**JOB, **change}))
                with self.assertRaises(ValueError):
                    report(None, log, None, None, 0, 5, "process_start", job=job)

    def test_run_rejects_release_and_conflicting_ram_labels_before_adb(self):
        args = ["bench_android.py", "run", "--empty-save", "--title", JOB["title_id"],
                "--device-run", "idle", "--out", "idle", "--seconds", "5"]
        for extra in (["--package", "dev.asterwake.android"], ["--package", "dev.nxnative.android.play"],
                      ["--physical-ram-gb", "16", "--simulated-ram-gb", "8"], ["--simulated-ram-gb", "16"],
                      ["--physical-ram-gb", "0"]):
            with patch.object(sys, "argv", args + extra), patch("bench_android.Adb") as adb, patch("sys.stderr", io.StringIO()):
                with self.assertRaises(SystemExit):
                    main()
                adb.assert_not_called()

    def test_temporary_environment_restores_original_after_failure(self):
        class LocalShell:
            def remote(self, command, *, data=None):
                subprocess.run(["/bin/sh", "-c", command], input=data, check=True)

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            env, run = root / "env.txt", root / "run"
            run.mkdir()
            original = b"# comment\r\nDM_KEYS=original"
            env.write_bytes(original)
            with self.assertRaisesRegex(RuntimeError, "simulation"):
                with benchmark_env(LocalShell(), env, run, {"DM_KEYS": "f1:A", "DM_SAVE": "/trial/save"}):
                    self.assertEqual(env.read_bytes(), original + b"\nDM_KEYS=f1:A\nDM_SAVE=/trial/save\n")
                    raise RuntimeError("simulation")
            self.assertEqual(env.read_bytes(), original)
            env.unlink()
            with benchmark_env(LocalShell(), env, run, {"DM_KEYS": ""}):
                self.assertTrue(env.is_file())
            self.assertFalse(env.exists())


if __name__ == "__main__":
    unittest.main()
