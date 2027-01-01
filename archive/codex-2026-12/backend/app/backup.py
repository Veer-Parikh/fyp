"""Create or validate a transactionally consistent workspace database snapshot."""

import argparse
import os
import sqlite3
from contextlib import closing
from pathlib import Path


def snapshot(source: Path, target: Path, *, immutable_source=False):
    target.touch(mode=0o600, exist_ok=False)
    try:
        parameters = '?mode=ro&immutable=1' if immutable_source else '?mode=ro'
        with closing(sqlite3.connect(source.resolve().as_uri() + parameters, uri=True)) as active:
            with closing(sqlite3.connect(target)) as archive:
                active.backup(archive)
                archive.execute('PRAGMA journal_mode=DELETE')
                assert_integrity(archive)
    except BaseException:
        target.unlink(missing_ok=True)
        raise


def assert_integrity(connection):
    if connection.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
        raise RuntimeError('Workspace backup failed its integrity check.')
    connection.execute('SELECT count(*) FROM jobs').fetchone()
    connection.execute('SELECT count(*) FROM sessions').fetchone()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['create', 'check', 'restore'])
    parser.add_argument('path', type=Path)
    args = parser.parse_args()
    if args.action == 'create':
        snapshot(Path(os.environ['IDS_DB_PATH']), args.path)
    elif args.action == 'restore':
        snapshot(args.path, Path(os.environ['IDS_DB_PATH']), immutable_source=True)
    else:
        with closing(sqlite3.connect(args.path.resolve().as_uri() + '?mode=ro&immutable=1', uri=True)) as db:
            assert_integrity(db)
    print('Workspace snapshot integrity verified.')
