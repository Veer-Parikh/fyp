"""The PDF for one recording."""

from reportlab.platypus import KeepTogether, Spacer

from ..pdf import CELL_HEAD, CYAN, HEAD, SMALL, TITLE, build, notes, p, section, table_of, when
from ..wording import duration, service_name
from .incident import conversations
from .wording import ATTACKS, sure


def render(recording: dict, incident: dict, card: dict) -> bytes:
    a, found = recording['analysis'], incident['detections']
    flow = [p(recording['title'], SMALL), p(incident['headline'], TITLE), Spacer(1, 6), p(incident['summary']), Spacer(1, 4),
            p(f'{recording["name"]}. Starts {when(a["start"])}, lasts {duration(a["end"] - a["start"])}, {a["packets"]:,} packets between {a["hosts"]:,} machines.', SMALL)]
    if found:
        flow.append(p('What happened', HEAD))
        for d in found[:20]:
            t = d['technique']
            flow.append(KeepTogether([p(f'{d["id"]}  {d["title"]}', CELL_HEAD), p(f'{d["headline"]} {d["outcome"]}'), p(' '.join(d['explanation']['reasons']), SMALL),
                                      p(f'{when(d["start"])}, lasted {duration(d["end"] - d["start"])}. {sure(d["confidence"])}.' + (f' MITRE ATT&CK {t[0]}, {t[1]}.' if t else ''), SMALL), Spacer(1, 7)]))
        flow.append(p('What to do', HEAD))
        for d in sorted(found[:20], key=lambda d: d['id'] != incident['first']):
            flow.append(KeepTogether([p(f'About {d["id"]}, {d["title"][0].lower() + d["title"][1:] if d["title"][:3] not in ("SYN", "UDP") else d["title"]}', CELL_HEAD), *(p(f'{n}.  {step}') for n, step in enumerate(d['response'], 1)), Spacer(1, 7)]))
    talk = conversations(a)[:15]
    if talk:
        rows = [['From', 'To', 'Service', 'Packets', 'Verdict']] + [[c['source'], c['target'], ', '.join(service_name(x) for x in c['ports'][:3]) + (f' and {c["port_count"] - 3:,} more' if c['port_count'] > 3 else '') or ', '.join(c['protocols']).upper(),
                f'{c["packets"]:,} sent, {c["replies"]:,} back', ', '.join(ATTACKS[k]['title'] for k in c['attacks']) or 'Ordinary'] for c in talk]
        flow += section('Who talked to whom', table_of(rows, [28, 28, 46, 32, 44]))
    e, reading = card.get('evaluation') or {}, a['reading']
    remarks = [f'The detector raised {e.get("false_alarms", "an unknown number of")} false alarms in {e.get("normal_windows", "an unknown number of")} samples of real ordinary traffic. It misses slow attacks that look like a person, such as about one request or guess a second.',
               'It reads packet headers, not contents. It can show that passwords were tried, not whether one worked.']
    if reading['truncated'] or reading['limited']:
        remarks.append(f'The recording was {"cut short" if reading["truncated"] else "larger than the limit"}, so only {a["packets"]:,} packets were examined.')
    if reading.get('crowded'):
        remarks.append(f'It holds more conversations than the limit. The first {a["windows"]:,} were examined.')
    if reading.get('unlisted'):
        remarks.append(f'{reading["unlisted"]:,} smaller detections are not listed.')
    return build(recording['title'], 'intrusion detection', CYAN, flow + section('How far to trust this', *notes(remarks)))
