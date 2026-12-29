"""Read-only private report lookup and untrusted log display."""
import base64
import gzip
import io
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'android' / 'reports'))
import reports


class ReportReader(unittest.TestCase):
    repo = 'example/reports'
    path = 'reports/2026/12/09/ABCD-EFGH.log.gz'
    body = f'<!-- Asterwake ABCD-EFGH -->\n\n[Log](https://github.com/{repo}/blob/main/{path})\n'

    @staticmethod
    def attachment(log):
        data = gzip.compress(log)
        return dict(type='file', size=len(data), encoding='base64', content=base64.encodebytes(data).decode())

    def test_read_only_known_paths_and_plain_text(self):
        with patch.object(reports, 'github', side_effect=[
            {'private': True}, {'body': self.body}, self.attachment(b'hello\n\x1b[31mfail\x07')
        ]) as get:
            self.assertEqual(reports.read_log(self.repo, 9), 'hello\n [31mfail ')
        self.assertEqual([call.args[0] for call in get.call_args_list], [
            f'repos/{self.repo}', f'repos/{self.repo}/issues/9', f'repos/{self.repo}/contents/{self.path}?ref=main'])

    def test_private_only(self):
        with patch.object(reports, 'github', return_value={'private': False}) as get:
            with self.assertRaises(ValueError):
                reports.read_log(self.repo, 9)
            self.assertEqual(get.call_count, 1)

    def test_never_follow_external_or_ambiguous_links(self):
        for invalid in ('', self.body * 2, self.body.replace('github.com', 'example.org'),
                        self.body.replace('EFGH.log', 'IJKL.log'), self.body.replace('/blob/main', '/blob/..'),
                        self.body.replace(self.repo, 'other/repo')):
            with self.subTest(body=invalid), patch.object(reports, 'github', side_effect=[
                {'private': True}, {'body': invalid}
            ]) as get:
                with self.assertRaises(ValueError):
                    reports.read_log(self.repo, 9)
                self.assertEqual(get.call_count, 2)

    def test_bound_attachments(self):
        for log in (b'', b'bad\x00file', b'x' * (512 * 1024 + 1), b'\xff'):
            with patch.object(reports, 'github', side_effect=[
                {'private': True}, {'body': self.body}, self.attachment(log)
            ]), self.assertRaises(ValueError):
                reports.read_log(self.repo, 9)

    def issue(self, number, note='', picture=False, digest=''):
        ident = f'ABCD-EFG{number}'
        body = self.body.replace('ABCD-EFGH', ident)
        facts = 'Asterwake 2.0.5   0400000000000000   Manual\nDevice    Example'
        blocks = ''.join(f'```text\n{s}\n```\n\n' for s in [note, facts] if s)
        body = body.replace('[Log]', blocks + '[Log]')
        if picture:
            body = body.rstrip() + f' · [Screenshot 1](https://github.com/{self.repo}/blob/main/{ident}-1.jpg)\n'
        body += f'\n<details><summary>Diagnostic summary</summary>\n\n```text\n{digest}\n```\n\n</details>'
        return {'number': number, 'body': body}

    def test_exact_logs_preserve_each_submission_and_ignore_display_substitutions(self):
        issues = [self.issue(5, 'a private note', True), self.issue(4), self.issue(3),
                  {'number': 2, 'body': 'unrelated'}, dict(self.issue(6), pull_request={})]
        data = [self.attachment(b'one\ttwo'), self.attachment(b'one\ttwo'), self.attachment(b'one two')]
        with patch.object(reports, 'github', side_effect=[{'private': True}, issues, *data]) as get:
            result = reports.groups(self.repo, 100)
        self.assertEqual(result, ['3 reports, 2 distinct logs', 'Identical log: #4, #5 (note, 1 picture)'])
        self.assertEqual(get.call_count, 5)
        self.assertIn('/issues?state=open', get.call_args_list[1].args[0])
        self.assertTrue(all('/contents/reports/' in call.args[0] for call in get.call_args_list[2:]))

    def test_repeated_crash_locations_require_matching_build_game_and_guest_frames(self):
        log = (b'[nxlaunch] build Asterwake 2.0.5 \xc2\xb7 123abcd \xc2\xb7 signer 56abcde\n'
               b'[nxlaunch] run version=0 main=1234567890abcdef program=0\n'
               b'[dm] CRASH sig=6 addr=0x1234 pc=abort+0xac\n')
        frames = 'Native frames: main+0x12345 libnxhost_generic.so+0x4444'
        issues = [self.issue(n, digest=frames) for n in range(2, 9)]
        issues[1] = self.issue(3, 'extra', digest=frames)
        issues[2] = self.issue(4, digest=frames.replace('4444', '5555'))
        issues[2]['body'] = issues[2]['body'].replace('\n', '\r\n')
        issues[3] = self.issue(5, digest=frames.replace('12345', '56789'))
        issues[4] = self.issue(6, note=frames)
        data = [log, log, log + b'other run', log + b'other frame', log + b'no frames',
                log.replace(b'123abcd', b'456abcd'), log.replace(b'main=1', b'main=2')]
        with patch.object(reports, 'github', side_effect=[
                {'private': True}, issues, *map(self.attachment, data)]):
            result = reports.groups(self.repo, 100)
        self.assertEqual(result, ['7 reports, 6 distinct logs', 'Identical log: #2, #3 (note)',
                                  'Matching crash frames (2 distinct logs): #2, #3 (note), #4'])
        with patch.object(reports, 'github', side_effect=[
                {'private': True}, issues[:2], *map(self.attachment, data[:2])]):
            self.assertEqual(len(reports.groups(self.repo, 100)), 2)

    def test_groups_skip_invalid_links_and_bad_gzip_but_keep_exact_log_bytes(self):
        issues = [self.issue(n) for n in range(6, 1, -1)]
        issues[1]['body'] = issues[1]['body'].replace('[Log]', '[Missing]')
        bad = dict(type='file', size=4, encoding='base64', content='dGVzdA==')
        good = self.attachment(b'sample\n')
        with patch.object(reports, 'github', side_effect=[
                {'private': True}, issues, good, bad, self.attachment(b'sample\r\n'), good
        ]), patch('sys.stderr', new_callable=io.StringIO) as warnings:
            result = reports.groups(self.repo, 100)
        self.assertEqual(result, ['3 reports, 2 distinct logs, 2 skipped', 'Identical log: #2, #6'])
        self.assertIn('#5', warnings.getvalue())
        self.assertIn('#4', warnings.getvalue())

    def test_groups_propagate_api_failures(self):
        for error in (subprocess.CalledProcessError(1, 'gh'), ValueError('bad response')):
            with patch.object(reports, 'github', side_effect=[{'private': True}, [self.issue(3)], error]):
                with self.assertRaises(type(error)):
                    reports.groups(self.repo, 100)

    def test_group_limit_counts_distinct_issues_across_pages(self):
        first = [self.issue(3)] + [{'number': n} for n in range(20, 119)]
        second = [self.issue(3), dict(self.issue(6), pull_request={}), self.issue(4), self.issue(5), self.issue(7)]
        with patch.object(reports, 'github', side_effect=[{'private': True}, first, second]) as get:
            self.assertEqual(list(reports.submissions(self.repo, 102)),
                             [(issue['number'], issue['body']) for issue in (first[0], second[2], second[3])])
            self.assertTrue(get.call_args.args[0].endswith('per_page=100&page=2'))
        with self.assertRaises(ValueError):
            list(reports.submissions(self.repo, 0))

    def test_repeated_full_page_stops_the_scan(self):
        batch = [dict(self.issue(3), pull_request={}), self.issue(4)]
        with patch.object(reports, 'github', side_effect=[{'private': True}, batch, batch]):
            with self.assertRaisesRegex(ValueError, 'repeated'):
                list(reports.submissions(self.repo, 2))


if __name__ == '__main__':
    unittest.main()
