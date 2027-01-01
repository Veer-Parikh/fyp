import pytest
from conftest import scan_packets

from parallax.ids import detections
from parallax.ids.behaviour import NAMES, windows
from parallax.ids.detector import detector
from parallax.ids.packets import ACK, SYN, Packet, PacketTable


def test_scan_of_100_ports_is_one_window():
    w, = windows(scan_packets(100))
    assert (w.source, w.target) == ('10.0.0.9', '10.0.0.1')
    assert w.features['ports_tried'] == 100
    assert w.features['refused'] == 1


def test_capture_starting_mid_conversation_keeps_client_and_server():
    packets = [Packet(1 + n / 10, '10.0.0.1', '10.0.0.9', 'tcp', 443, 51000, ACK, 1400, 1360) if n % 2 == 0 else
               Packet(1 + n / 10, '10.0.0.9', '10.0.0.1', 'tcp', 51000, 443, ACK, 52, 0) for n in range(20)]
    w, = windows(packets)
    assert (w.source, w.target, dict(w.ports)) == ('10.0.0.9', '10.0.0.1', {443: 10})


def test_contributions_add_up_to_the_raw_score():
    rows = [w.features for w in windows(scan_packets(300))]
    for v in detector().explain(rows):
        assert sum(v.contributions.values()) + v.base == pytest.approx(v.raw, abs=1e-6)


def test_flip_really_changes_the_verdict(demo):
    checked = 0
    for d in demo['recording']['analysis']['detections']:
        flip = d['explanation']['flip']
        if flip:
            changed = {**d['explanation']['features'], flip['feature']: flip['to']}
            assert detector().explain([changed])[0].leading == 'normal'
            checked += 1
    assert checked


def test_demo_tells_the_three_attacks_in_order(demo):
    found = demo['recording']['analysis']['detections']
    assert [d['label'] for d in found] == ['port_scan', 'password_guessing', 'web_flood']
    assert {d['source'] for d in found} == {'10.77.0.66'}
    assert [d['main_port'] for d in found] == [0, 21, 80]
    for d in found:
        assert d['explanation']['reasons'] and 'uses 1.' not in d['explanation']['reasons'][0][:12]


def test_timeline_shows_each_attack_in_its_own_time(demo):
    attacks = demo['recording']['analysis']['timeline']['attacks']
    middle = {k: sum(i * n for i, n in enumerate(v)) / sum(v) for k, v in attacks.items()}
    assert middle['port_scan'] < middle['password_guessing'] < middle['web_flood']


def test_every_port_a_scan_tried_is_counted(demo):
    scan = next(d for d in demo['recording']['analysis']['detections'] if d['label'] == 'port_scan')
    talk = next(c for c in demo['recording']['analysis']['conversations'] if (c['source'], c['target']) == (scan['source'], scan['target']))
    assert talk['port_count'] == len({p.dport for p in demo['table'] if (p.src, p.dst) == (scan['source'], scan['target'])}) >= scan['ports_tried'] == 2500


def test_ordinary_visitors_are_not_accused(demo):
    talk = demo['recording']['analysis']['conversations']
    assert all(c['verdict'] == 'normal' for c in talk if c['source'] in ('10.77.0.20', '10.77.0.216'))


def test_packet_table_round_trip(demo):
    table = demo['table']
    again = PacketTable.load(table.dump())
    assert len(again) == len(table)
    assert list(again)[:500] == list(table)[:500]


def test_crowd_becomes_one_detection():
    packets = [Packet(1000 + n / 4000, f'45.1.{n % 200}.{n % 251}', '10.0.0.1', 'tcp', 1024 + n % 60000, 80, SYN, 44, 0) for n in range(12000)]
    found = detections.detect(detections.score(windows(packets), detector()), detector())
    assert [d['label'] for d in found] == ['syn_flood']
    assert found[0]['source_count'] > 1000


def test_features_match_the_model():
    assert tuple(detector().card['features']) == NAMES


def test_a_door_keeps_its_attack_only_while_it_lasts():
    aimed = detections.doors([{'source': 'a', 'target': 'b', 'main_port': 21, 'source_count': 1, 'label': 'password_guessing', 'start': 100.0, 'end': 110.0}])
    assert detections.attack_on(aimed, 105.0, 'a', 'b', 50000, 21, 'web_flood') == 'password_guessing'
    assert detections.attack_on(aimed, 105.0, 'b', 'a', 21, 50000, 'web_flood') == 'password_guessing'
    assert detections.attack_on(aimed, 50.0, 'a', 'b', 50000, 21, 'port_scan') == 'port_scan'
    assert detections.attack_on(aimed, 105.0, 'a', 'b', 50000, 80, 'web_flood') == 'web_flood'
    assert detections.attack_on(aimed, 94.0, 'a', 'b', 50000, 21, 'web_flood') == 'password_guessing'


def test_a_recording_of_countless_machines_stays_within_limits(monkeypatch):
    from parallax.ids import behaviour
    from parallax.ids.packets import PacketTable
    table = PacketTable()
    for target in range(40):
        for p in scan_packets(100, dst=f'10.0.1.{target}'):
            table.add(p)
    monkeypatch.setattr(detections, 'MOST_WINDOWS', 30)
    monkeypatch.setattr(behaviour, 'MOST_WINDOWS', 30)
    monkeypatch.setattr(detections.describe, '__defaults__', (None, 5))
    made = detections.analyse_table(table, detector())
    assert made['windows'] == 30 and made['reading']['crowded']
    assert len(made['detections']) == 5 and made['reading']['unlisted'] == 25
