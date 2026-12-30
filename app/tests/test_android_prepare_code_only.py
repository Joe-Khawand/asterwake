"""Prepare without shaders (a game the shader layer covers, platform/android/SHADERS.md "Prepare without shaders"): prepare/pack/pack_android.py --optional-shaders packs a current
library when the cache has one and otherwise packs without, with no error and nothing built; the phone's pack step of a code-only job (Job.codeOnly) passes it; its shaders step
(a later job the player starts) lets the delta take entries of the library the run-time layer built (<pack>/shaders/layer/lib); a pack zip without a library imports."""
import argparse
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path
import launcher_src

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO), str(REPO / 'app/tests')]; import prepare  # noqa: E702 (its folders)
import pack_android   # noqa: E402
import game           # noqa: E402

OD = launcher_src.APP / 'ondevice/java/dev/nxnative/android'
MAIN = launcher_src.APP / 'main/java/dev/nxnative/android'


class OptionalShaders(unittest.TestCase):
    def args(self, d, **kw):
        return argparse.Namespace(shader_cache=Path(d), shader_pkg=None, no_shaders=False, optional_shaders=True, in_process=True, **kw)

    def test_no_library_is_no_error(self):
        g = game.load('040074A01BF12000')
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            self.assertIsNone(pack_android.pack_shaders(self.args(d), g, d, d / 'out', d))
            self.assertFalse((d / 'out/shaders').exists(), 'nothing is made in the pack')

    def test_without_the_option_a_missing_library_still_stops_the_in_process_packer(self):
        g = game.load('040074A01BF12000')
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            a = self.args(d); a.optional_shaders = False
            with self.assertRaises(pack_android.Error): pack_android.pack_shaders(a, g, d, d / 'out', d)

    def test_a_finished_search_that_found_no_shader_packs_without_a_library(self):   # split_android.py publish: the shader layer builds what the game asks for
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); p = d / '0100ACED00001000'; p.mkdir()
            (p / 'game.tsv').write_text('title_id\t0100ACED00001000\nprovisional\t1\ngraphics\tnvn\n')
            (p / 'shader_map.tsv').write_text('package\tindex\tstage\tdm_ctl_sha16\tsource\n')
            g = game.Game(p); a = self.args(d)
            with self.assertRaises(pack_android.Error): pack_android.pack_shaders(a, g, d, d / 'out', d, generated=True)   # not searched yet
            (p / 'split.tsv').write_text('game\t0100ACED00001000\ncount\t0\nunreadable\t1\n')
            self.assertIsNone(pack_android.pack_shaders(a, g, d, d / 'out', d, generated=True))
            a.optional_shaders = False
            with self.assertRaises(pack_android.Error): pack_android.pack_shaders(a, g, d, d / 'out', d, generated=True)

    def test_pack_carries_programs_from_split_through_a_cached_repack(self):
        g = game.load('040074A01BF12000')
        with tempfile.TemporaryDirectory() as d, mock.patch.object(pack_android, 'library_current', return_value=True):
            d = Path(d)
            args = self.args(d)
            args.shader_pkg = d / 'pkg'
            args.shader_pkg.mkdir()
            source = args.shader_pkg / 'source-programs.tsv'
            source.write_text('0123456789abcdef\t123456789abcdef0\t2\n')
            lib = d / (pack_android.VK_PREFIX + pack_android.versions.SHADERS)
            lib.mkdir()
            (lib / pack_android.VK_LIB).write_bytes(b'fixture')
            (lib / pack_android.dmsh_chain.STAMP).write_text('stamp')
            output = pack_android.pack_shaders(args, g, d, d / 'out', d).parent / source.name
            self.assertEqual(output.read_bytes(), source.read_bytes())
            packed = output.with_name(pack_android.VK_LIB)
            original = packed.stat()
            rule = output.with_name('source-programs.rule')   # a pack from before the rule had a number: only the search is repeated, the library stays
            self.assertFalse(rule.exists())
            (args.shader_pkg / rule.name).write_text('3\n')
            stages = args.shader_pkg / 'stage-programs.tsv'
            stages.write_text('0123456789abcdef\t23456789abcdef01\t0\t0\t123456789abcdef0\t2\n')
            pack_android.pack_shaders(args, g, d, d / 'out', d)
            self.assertEqual(rule.read_text(), '3\n')
            self.assertEqual(output.with_name(stages.name).read_bytes(), stages.read_bytes())
            self.assertEqual((packed.stat().st_ino, packed.stat().st_mtime_ns), (original.st_ino, original.st_mtime_ns))
            self.assertEqual(packed.read_bytes(), b'fixture')
            stages.unlink()
            source.unlink()
            lost = output.with_name('failed.tsv')   # the shaders the library was made without go with it, and with it only
            (lib / lost.name).write_text('0123456789abcdef\tps\ttranslation failed\tbad code\n')
            pack_android.pack_shaders(args, g, d, d / 'out', d)
            self.assertEqual(lost.read_text(), (lib / lost.name).read_text())
            (lib / lost.name).unlink()
            pack_android.pack_shaders(args, g, d, d / 'out', d)
            self.assertFalse(lost.exists())
            self.assertTrue(output.is_file())
            self.assertTrue(output.with_name(stages.name).is_file())
            (lib / pack_android.VK_LIB).write_bytes(b'new library fixture')
            pack_android.pack_shaders(args, g, d, d / 'out', d)
            self.assertFalse(output.exists())
            self.assertFalse(output.with_name(stages.name).exists())

    def test_option_exists(self):
        text = (REPO / 'prepare/pack/pack_android.py').read_text(encoding='utf-8')
        self.assertIn("'--optional-shaders'", text)
        self.assertIn("'--no-shaders'", text)


class Wiring(unittest.TestCase):
    def test_pack_step_of_a_code_only_job_passes_the_option(self):
        s = (OD / 'PackService.java').read_text(encoding='utf-8')
        self.assertIn('if (j.codeOnly())', s)
        self.assertIn('"--optional-shaders"', s)

    def test_delta_takes_the_layer_library_too(self):
        s = (OD / 'PackService.java').read_text(encoding='utf-8')
        line = next(l for l in s.splitlines() if 'DMSH_VK_DELTA_FROM' in l and 'setenv' in l)
        self.assertIn('File.pathSeparator', line)
        self.assertIn('shaders/layer/lib', line)

    def test_a_code_only_job_without_a_finished_search_makes_the_whole_preparation(self):
        """Such a job stopped at every start with "prepare the game again": there are no tables to pack. It goes on as a whole preparation, before its steps start"""
        s = (OD / 'PackService.java').read_text(encoding='utf-8')
        lost = s[s.index('if (p == null || p.shaderInputs.isEmpty()) {'):s.index('j.stepState("shaders", "pending");')]
        self.assertIn('if (j.codeOnly()) {', lost)
        self.assertIn('j.needsSearch();', lost)
        self.assertLess(s.index('j.needsSearch();'), s.index('while ((i = j.next()) >= 0)'))
        job = (OD / 'Job.java').read_text(encoding='utf-8').split('synchronized void needsSearch() {', 1)[1].split('\n    }', 1)[0]
        self.assertIn('o.remove("code_only");', job)
        self.assertIn('o.remove("shader_cache");', job)   # the pack step takes the library this job builds

    def test_a_file_with_both_versions_prepares_the_switch_2_one_first(self):
        o = (OD / 'Ondevice.java').read_text(encoding='utf-8')
        self.assertIn('packOverride == null ? Edition.preparesFirst(a, dump) : card && Edition.isPack(dump, packOverride)', o)
        self.assertIn('f.r = DumpCheck.check(dump, f.existing == null, any, program);', o)
        edition = (MAIN / 'Edition.java').read_text(encoding='utf-8')
        body = lambda name: edition.split(f'static boolean {name}(', 1)[1].split('\n    }', 1)[0]
        self.assertIn('if (!chosen(c, app)) set(c, app, true)', body('preparesFirst'), "the player's own choice stands")
        self.assertIn('return !chosen(c, app) || on(c, app)', body('wouldPrepareFirst'))
        self.assertNotIn(' set(', body('wouldPrepareFirst'), 'a look at Home makes no choice')
        for name in ('MainActivity', 'GameChecks', 'StartGame', 'GameGrid', 'AddGames', 'SettingsPage', 'GameFilesPage', 'HomeDock', 'NxConvertUi'):
            self.assertNotIn('preparesFirst(', (MAIN / f'{name}.java').read_text(encoding='utf-8'))
        self.assertIn('Folders.repack(a, Edition.shown(a, card))', (MAIN / 'GameChecks.java').read_text(encoding='utf-8'))   # the card's state is of what Play starts

    def test_an_app_update_leaves_what_was_prepared_and_chosen(self):
        read = lambda d, n: (d / n).read_text(encoding='utf-8')
        own = read(MAIN, 'AppStorage.java').split('static boolean ownPack(', 1)[1].split('\n    }', 1)[0]
        self.assertIn('Profile.ownJob(id, jobs, f -> Job.unfinished(f) || !f.isFile() && away(c, f))', own, 'an unfinished preparation keeps the host it began with')
        self.assertIn('jobs.addAll(Job.receipts(c));', own, 'also before Home has put it back into the list')
        self.assertIn('if (g.titleId.equals(id)) jobs.add(', own, 'an absent card says nothing about other games')
        self.assertIn('id + "-work/android-pack")', own, "an Edition's pack beside the game on a card that is out")
        repack = read(MAIN, 'Folders.java').split('static Game repack(', 1)[1].split('\n    }', 1)[0]
        self.assertIn('!new File(picked).exists() && !AppStorage.away(a, new File(picked))) pickedPack(', repack, 'a picked folder on a card that is out is not forgotten')
        self.assertLess(repack.index('if (!own && AppStorage.away(a, pd)) return n;'), repack.index('Game.save('), 'nor is the place in the list')
        dump = read(OD, 'DumpCheck.java')
        self.assertLess(dump.index('space(r, needFree || f.turn)'), dump.index('Profile.general(f.titleId, anyBuild)'), 'room first, then the change of the host')
        ondevice = read(OD, 'Ondevice.java')
        self.assertIn('if (!"done".equals(j.stepState("identify")) && !Profile.anywayHolds(j.titleId()))', ondevice, 'Try anyway after a failed shader search goes on with it')
        done = ondevice.split('void collectCompleted() {', 1)[1].split('\n        }', 1)[0]
        self.assertLess(done.index('Job.completedAway(a, receipt)) continue;'), done.index('deleteIfExists(receipt'), 'a finished game on a card that is out gets its card later')
        self.assertIn('(ready(done) || playable(done))', done, 'and one that plays on its older shaders gets it now')
        show = ondevice.split('void show() {', 1)[1].split('boolean was =', 1)[0]
        self.assertIn('&& (ready || playable(job))) addGame(job);', show, 'the last preparation has no receipt: its card comes from the remembered job')
        self.assertIn('SaveStore.recoverAll(dir)', read(MAIN, 'SaveChoice.java'))
        self.assertIn('if (card && packOverride != null && standsIn(r.dump, packOverride)) return;', ondevice, 'no update by itself of a pack that stands in for one on a card that is out')

    def test_a_preparation_stopped_in_the_drivers_pass_leaves_no_working_files(self):
        s = (OD / 'PackService.java').read_text(encoding='utf-8')
        again = s.split('if (j.needsPublishedGpuPass(this)) {\n                // A completed import', 1)[1].split('return;', 1)[0]
        self.assertLess(again.index('if (finishGpu(j)) {'), again.index('dropWork(j);'))
        alone = s.split('private void runGpuRecheck(Job j)', 1)[1].split('\n    }', 1)[0]
        self.assertLess(alone.index('if (!finishGpu(j)) { save(j, true); return; }'), alone.index('dropWork(j);'), 'taken up from Home: only once it is complete')
        self.assertEqual(s.count('dropWork(j);'), 4, 'every end of a preparation, and before the driver\'s pass')
        run = s.split('private boolean finishGpu(Job j)', 1)[1].split('\n    }', 1)[0]
        self.assertLess(run.index('if (j.publishedPack()) dropWork(j);'), run.index('GpuPrepareService.run('), 'the pass has the room they took')

    def test_a_stopped_search_is_not_lost_to_the_next_game_in_the_line(self):
        s = (OD / 'PackService.java').read_text(encoding='utf-8').split('private void dropOtherSplitScans(Job j) {', 1)[1].split('\n    }', 1)[0]
        self.assertIn('System.currentTimeMillis() - g.lastModified() > (new File(g, SPLIT_UNREAD).isFile() ? SPLIT_UNREAD_KEEP_MS : SPLIT_SCAN_KEEP_MS)', s)   # (a search that left files out stays longer)

    def test_the_apps_own_crash_is_not_called_a_lack_of_memory(self):
        s = (OD / 'PackService.java').read_text(encoding='utf-8')
        stop = s[s.index('if (starts > MAX_STARTS) {'):s.index('failure = null;', s.index('if (starts > MAX_STARTS) {'))]
        self.assertIn('crash.isEmpty() ? PrepareText.killed(', stop)
        self.assertIn(': PrepareText.crashed(Job.stepText(i), crash)', stop)
        self.assertLess(stop.index('j.crash(s)'), stop.index('j.ended(s)'), 'read before ended forgets it')
        self.assertIn('j.crash(Job.STEPS[j.next()], own ? ended : "")', s)
        self.assertIn('if (j.starts(s) > 1) requestedSplitWorkers = 1;', s)

    def test_a_code_only_job_has_no_shader_chain_and_needs_no_library(self):
        s = (OD / 'Job.java').read_text(encoding='utf-8')
        self.assertIn('if (codeOnly()) return false;', s)   # apkChanged
        self.assertIn('codeOnly() || Outputs.libraryComplete', s)   # dropMissing

    def test_pack_zip_does_not_need_a_library(self):
        s = (MAIN / 'PackZip.java').read_text(encoding='utf-8')
        self.assertNotIn('has no shader library', s)

    def test_dialog_texts(self):
        s = (MAIN / 'PrepareText.java').read_text(encoding='utf-8')
        self.assertIn('Also build all shaders now', s)
        self.assertIn('Recommended: build all shaders now for smoother play', s)
        self.assertIn('You can play now; missing shaders are built as you play.', s)


if __name__ == '__main__':
    unittest.main()
