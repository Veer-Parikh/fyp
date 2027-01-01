import json
import sqlite3

import pytest

from parallax.store import Store


def old_database(folder, title='Office', origin='upload', captures=2):
    """What a database looked like when one investigation held both halves."""
    db = sqlite3.connect(folder / 'parallax.sqlite')
    db.executescript('CREATE TABLE investigation(id TEXT PRIMARY KEY, title TEXT NOT NULL, origin TEXT NOT NULL, created REAL NOT NULL, updated REAL NOT NULL, body TEXT NOT NULL);'
                     'CREATE TABLE packets(investigation TEXT NOT NULL REFERENCES investigation(id) ON DELETE CASCADE, capture TEXT NOT NULL, data BLOB NOT NULL, PRIMARY KEY(investigation, capture));')
    body = {'captures': [{'id': f'c{n}', 'name': f'{n}.pcap', 'added': 100 + n, 'analysis': {'n': n}} for n in range(captures)], 'same_system': True,
            'scans': [{'name': 'Port scan', 'target': 'server.local', 'address': '10.0.0.5', 'added': 200}, {'name': 'Web check', 'target': 'server.local', 'address': '10.0.0.5', 'added': 201}, {'name': 'Port scan', 'target': '10.0.0.9', 'address': '10.0.0.9', 'added': 202}]}
    db.execute('INSERT INTO investigation VALUES(?,?,?,?,?,?)', ('old', title, origin, 1, 2, json.dumps(body)))
    db.executemany('INSERT INTO packets VALUES(?,?,?)', [('old', f'c{n}', bytes([n])) for n in range(captures)])
    db.commit()
    db.close()


def test_old_investigations_are_split_once_and_nothing_is_lost(tmp_path):
    old_database(tmp_path)
    store = Store(tmp_path)
    recordings = sorted(store.recordings.all(), key=lambda r: r['name'])
    assert [(r['title'], r['analysis'], store.packets(r['id'])) for r in recordings] == [('Office: 0.pcap', {'n': 0}, b'\0'), ('Office: 1.pcap', {'n': 1}, b'\1')]
    systems = {s['address']: s for s in store.systems.all()}
    assert {k: (s['title'], len(s['scans'])) for k, s in systems.items()} == {'10.0.0.5': ('server.local', 2), '10.0.0.9': ('10.0.0.9', 1)}
    again = Store(tmp_path)
    assert len(again.recordings.all()) == 2 and len(again.systems.all()) == 2


def test_the_split_corrects_an_old_port_count(tmp_path):
    talk = {'source': 'a', 'target': 'b', 'port_count': 100}
    old_database(tmp_path, captures=1)
    db = sqlite3.connect(tmp_path / 'parallax.sqlite')
    body = json.loads(db.execute('SELECT body FROM investigation').fetchone()[0])
    body['captures'][0]['analysis'] = {'detections': [{'source': 'a', 'target': 'b', 'ports_tried': 2500}], 'conversations': [talk, {**talk, 'source': 'c'}]}
    db.execute('UPDATE investigation SET body=?', (json.dumps(body),))
    db.commit()
    db.close()
    assert [c['port_count'] for c in Store(tmp_path).recordings.all()[0]['analysis']['conversations']] == [2500, 100]


def test_a_failed_split_leaves_the_old_data_alone(tmp_path, monkeypatch):
    old_database(tmp_path)
    monkeypatch.setattr('parallax.store.new_id', lambda: 'same')    # the second row cannot be added
    with pytest.raises(sqlite3.IntegrityError):
        Store(tmp_path)
    db = sqlite3.connect(tmp_path / 'parallax.sqlite')
    assert db.execute('SELECT COUNT(*) FROM investigation').fetchone()[0] == 1 and db.execute('SELECT COUNT(*) FROM packets').fetchone()[0] == 2
    assert db.execute('SELECT COUNT(*) FROM recording').fetchone()[0] == 0
    db.close()


def test_packets_go_with_their_recording(tmp_path):
    store = Store(tmp_path)
    key = store.recordings.create('a', 'upload')['id']
    store.save_packets(key, b'x')
    assert store.recordings.delete(key) and store.packets(key) is None and not store.recordings.delete(key)
    assert store.recordings.change(key, lambda item: item) is None
