#!/usr/bin/env python3
"""Acquire a complete PR diff from pinned Git objects; reject inconsistent evidence."""
import argparse
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

spec = importlib.util.spec_from_file_location('reader', Path(__file__).with_name('super-board-github-read.py'))
reader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reader)

def run(*args):
    return subprocess.check_output(args, stderr=subprocess.PIPE)

def build(repo_path, repo, pr, meta):
    reader.validate(json.dumps(meta), 'metadata')
    head, base = meta['headRefOid'], meta['baseRefOid']
    def snapshot():
        data = json.loads(run('gh', 'pr', 'view', str(pr), '--repo', repo, '--json', 'headRefOid,baseRefOid'))
        if data != {'headRefOid': head, 'baseRefOid': base}:
            raise ValueError('PR head or base changed')
    snapshot()
    run('git', '-C', repo_path, 'fetch', '--no-tags', 'origin', head, base)
    for oid in (head, base):
        if run('git', '-C', repo_path, 'rev-parse', oid + '^{commit}').decode().strip() != oid:
            raise ValueError('fetched object mismatch')
    common = run('git', '-C', repo_path, 'merge-base', base, head).decode().strip()
    opts = ('--no-ext-diff', '--no-textconv', '--find-renames', '--no-color')
    paths = run('git', '-C', repo_path, 'diff', *opts, '--name-only', '-z', common, head).split(b'\0')
    paths = [p.decode('utf-8') for p in paths if p]
    if len(paths) != len(set(paths)) or set(paths) != {f['path'] for f in meta['files']}:
        raise ValueError('diff paths disagree with complete PR metadata')
    diff = run('git', '-C', repo_path, 'diff', *opts, '--full-index', common, head).decode('utf-8')
    # GitHub and Git both count binary changes as zero lines; renamed files count
    # once, under their destination path. Divergent rename detection fails closed.
    reader.validate(diff, 'diff', meta)
    snapshot()
    return diff

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--repo-path', required=True); p.add_argument('--repo', required=True)
    p.add_argument('--pr', required=True); p.add_argument('--meta', required=True)
    a = p.parse_args()
    try:
        print(build(a.repo_path, a.repo, a.pr, json.load(open(a.meta))), end='')
    except (ValueError, OSError, UnicodeError, subprocess.SubprocessError) as e:
        print('local diff evidence failed: ' + str(e), file=sys.stderr)
        return 79
    return 0
if __name__ == '__main__':
    sys.exit(main())
