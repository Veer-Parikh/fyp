"""Offline flow extraction and transparent baseline scoring for uploaded captures."""

import ipaddress
import struct

BYTE_ORDER = {
    bytes.fromhex('d4c3b2a1'): '<', bytes.fromhex('a1b2c3d4'): '>',
    bytes.fromhex('4d3cb2a1'): '<', bytes.fromhex('a1b23c4d'): '>',
}
MAX_PACKETS = 100_000
MAX_FLOWS = 20_000
FEATURE_SCHEMA = 'ethernet-ipv4-ipv6-tcp/v2'


def packets(data):
    order = BYTE_ORDER.get(data[:4])
    if not order or len(data) < 24:
        raise ValueError('Expected a classic PCAP file.')
    major, minor, _, _, snaplen, link = struct.unpack_from(order + 'HHIIII', data, 4)
    if (major, minor) != (2, 4) or link & 0xffff != 1 or not snaplen:
        raise ValueError('Unsupported PCAP version or link type.')
    offset = 24
    count = 0
    while offset < len(data):
        if offset + 16 > len(data) or count >= MAX_PACKETS:
            raise ValueError('Invalid or excessive packet records.')
        _, _, captured, original = struct.unpack_from(order + 'IIII', data, offset)
        start = offset + 16
        offset = start + captured
        if captured > min(snaplen, original) or offset > len(data):
            raise ValueError('Truncated packet.')
        count += 1
        yield memoryview(data)[start:offset]


def tcp_packet(packet):
    if len(packet) < 14:
        return None
    offset = 14
    ethertype = struct.unpack_from('!H', packet, 12)[0]
    for _ in range(2):
        if ethertype not in (0x8100, 0x88a8):
            break
        if len(packet) < offset + 4:
            return None
        ethertype = struct.unpack_from('!H', packet, offset + 2)[0]
        offset += 4
    if ethertype == 0x0800 and len(packet) >= offset + 20 and packet[offset] >> 4 == 4:
        header = (packet[offset] & 15) * 4
        end = offset + struct.unpack_from('!H', packet, offset + 2)[0]
        if header < 20 or packet[offset + 9] != 6 or struct.unpack_from('!H', packet, offset + 6)[0] & 0x3fff:
            return None
        start = offset + header
        source_ip = bytes(packet[offset + 12:offset + 16])
        destination_ip = bytes(packet[offset + 16:offset + 20])
    elif ethertype == 0x86dd and len(packet) >= offset + 40 and packet[offset] >> 4 == 6:
        start = offset + 40
        end = start + struct.unpack_from('!H', packet, offset + 4)[0]
        next_header = packet[offset + 6]
        for _ in range(8):
            if next_header not in (0, 43, 60):
                break
            if start + 2 > min(end, len(packet)):
                return None
            next_header, length = packet[start:start + 2]
            start += (length + 1) * 8
        if next_header != 6:
            return None
        source_ip = bytes(packet[offset + 8:offset + 24])
        destination_ip = bytes(packet[offset + 24:offset + 40])
    else:
        return None
    if start + 20 > min(len(packet), end):
        return None
    tcp_length = (packet[start + 12] >> 4) * 4
    if tcp_length < 20 or start + tcp_length > min(len(packet), end):
        return None
    source, destination = struct.unpack_from('!HH', packet, start)
    return (source_ip, source), (destination_ip, destination), packet[start + 13]


def assess(packet_count, syn_only):
    ratio = syn_only / packet_count
    flagged = syn_only >= 5 and ratio >= 0.8
    return {
        'label': 'review' if flagged else 'no_signal',
        'explanation': 'At least five SYN-only packets account for 80% or more of this flow.'
        if flagged else 'The SYN-only count and ratio did not both cross the review threshold.',
        'features': {'packets': packet_count, 'syn_only': syn_only, 'syn_only_ratio': round(ratio, 4)},
    }


def analyze_capture(data):
    flows = {}
    count = 0
    supported = 0
    for packet in packets(data):
        count += 1
        parsed = tcp_packet(packet)
        if parsed is None:
            continue
        supported += 1
        source, destination, flags = parsed
        pair = tuple(sorted((source, destination)))
        if pair not in flows and len(flows) >= MAX_FLOWS:
            raise ValueError('Too many unique flows.')
        totals = flows.setdefault(pair, [0, 0])
        totals[0] += 1
        totals[1] += flags & 0x17 == 2
    rows = []
    for endpoints, totals in flows.items():
        result = assess(*totals)
        result['endpoints'] = [{'address': str(ipaddress.ip_address(ip)), 'port': port} for ip, port in endpoints]
        rows.append(result)
    rows.sort(key=lambda row: (row['label'] != 'review', -row['features']['packets']))
    return {
        'feature_schema': FEATURE_SCHEMA, 'scoring_version': 'syn-ratio/v1',
        'packets': count, 'packets_analyzed': supported, 'flows_processed': len(rows),
        'flagged_flows': sum(row['label'] == 'review' for row in rows), 'predictions': rows[:200],
        'result_limit': 200,
    }
