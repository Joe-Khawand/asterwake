#!/usr/bin/env python3
"""Read the filtered log for an Asterwake app report with your own GitHub CLI account."""
import argparse
import base64
import gzip
import io
import json
import re
import subprocess
import sys
import zlib


def github(path):
    args = ['gh', 'api', '--hostname', 'github.com', '--method', 'GET', path]
    return json.loads(subprocess.check_output(args, timeout=60))


def read_log(repo, number):
    if not re.fullmatch(r'[A-Za-z0-9_-]+/[A-Za-z0-9_-][A-Za-z0-9_.-]*', repo) or number <= 0:
        raise ValueError('Expected an owner/repository and a positive issue number')
    root = 'repos/' + repo
    if github(root).get('private') is not True:
        raise ValueError('Only private repositories are supported')
    body = github(f'{root}/issues/{number}').get('body') or ''
    match = re.match(r'<!-- Asterwake ([A-Z2-9]{4}-[A-Z2-9]{4}) -->\r?\n', body)
    if not match:
        raise ValueError('No app report on this issue')
    # Construct our own Contents API path. Never follow arbitrary URLs from an issue.
    link = (r'^\[Log\]\(https://github\.com/' + re.escape(repo)
            + r'/blob/([A-Za-z0-9_.-]+)/(reports/\d{4}/\d\d/\d\d/' + match[1] + r'\.log\.gz)\)')
    found = re.findall(link, body, re.MULTILINE)
    if len(found) != 1 or found[0][0] in ('.', '..'):
        raise ValueError('Missing or ambiguous log link')
    branch, path = found[0]
    item = github(f'{root}/contents/{path}?ref={branch}')
    if item.get('type') != 'file' or item.get('encoding') != 'base64':
        raise ValueError('Expected a compressed report attachment')
    data = base64.b64decode(''.join(item.get('content', '').split()), validate=True)
    if not data or len(data) != item.get('size') or len(data) > 192 * 1024:
        raise ValueError('Invalid attachment size')
    with gzip.GzipFile(fileobj=io.BytesIO(data)) as gz:
        log = gz.read(512 * 1024 + 1)
    if not log or len(log) > 512 * 1024 or b'\0' in log:
        raise ValueError('Invalid log')
    # A report is untrusted text even when it comes from a private repository.
    return ''.join(c if c.isprintable() or c == '\n' else ' ' for c in log.decode('utf-8'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('-R', '--repo', required=True, help='private reports repository (owner/repository)')
    parser.add_argument('number', type=int, help='issue number')
    args = parser.parse_args()
    try:
        print(read_log(args.repo, args.number))
    except (ValueError, OSError, EOFError, zlib.error, subprocess.SubprocessError) as error:
        sys.exit(f'Cannot read report. {error}')


if __name__ == '__main__':
    main()
