"""Read-only private report lookup and untrusted log display."""
import base64
import gzip
from pathlib import Path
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


if __name__ == '__main__':
    unittest.main()
