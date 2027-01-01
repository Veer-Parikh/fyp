"""A PDF a person can hand to someone who was not there."""

from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Flowable, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .wording import duration, sure

INK, MUTED, LINE, RED, CYAN = HexColor('#191B2C'), HexColor('#5B5E7A'), HexColor('#D9DAE6'), HexColor('#D8412F'), HexColor('#0B7F90')
FONTS = Path(__file__).parents[1] / 'data' / 'fonts'
REGULAR, BOLD = 'Helvetica', 'Helvetica-Bold'
if (FONTS / 'Archivo-Regular.ttf').exists():
    pdfmetrics.registerFont(TTFont('Archivo', FONTS / 'Archivo-Regular.ttf'))
    pdfmetrics.registerFont(TTFont('Archivo-Bold', FONTS / 'Archivo-Bold.ttf'))
    REGULAR, BOLD = 'Archivo', 'Archivo-Bold'
SEVERITY = {'critical': RED, 'high': RED, 'medium': HexColor('#8A5A00'), 'low': MUTED, 'info': MUTED}


def _style(name, size, lead, font=REGULAR, color=INK, **extra):
    return ParagraphStyle(name, fontName=font, fontSize=size, leading=lead, textColor=color, **extra)


TITLE, HEAD = _style('title', 21, 25, BOLD), _style('head', 13, 17, BOLD, spaceBefore=16, spaceAfter=6)
BODY, SMALL, CELL = _style('body', 9.5, 14), _style('small', 8, 11.5, color=MUTED), _style('cell', 8.5, 11.5)
CELL_HEAD = _style('cellhead', 8.5, 11.5, BOLD)


def _p(text, style=BODY):
    return Paragraph(escape(str(text)), style)


class Risk(Flowable):
    """The score on a line, with where it lands after the recommended fixes."""

    def __init__(self, score, level, after):
        super().__init__()
        self.score, self.level, self.after, self.width, self.height = score, level, after, 174 * mm, 22 * mm

    def draw(self):
        c, w = self.canv, self.width
        c.setFont(BOLD, 24)
        c.setFillColor(INK)
        c.drawString(0, 12 * mm, f'{self.score:.0f}')
        c.setFont(REGULAR, 9.5)
        c.drawString(c.stringWidth(f'{self.score:.0f}', BOLD, 24) + 6, 12 * mm, f'out of 100, {self.level}')
        c.setFillColor(LINE)
        c.rect(0, 6 * mm, w, 2.4 * mm, stroke=0, fill=1)
        c.setFillColor(RED)
        c.rect(0, 6 * mm, w * self.score / 100, 2.4 * mm, stroke=0, fill=1)
        if self.after is not None and self.after < self.score:
            if self.after >= 1:
                c.setFillColor(CYAN)
                c.rect(0, 6 * mm, w * self.after / 100, 2.4 * mm, stroke=0, fill=1)
            c.setFont(REGULAR, 8)
            c.setFillColor(MUTED)
            c.drawString(0, 1.5 * mm, f'Blue shows the {self.after:.0f} that is left after every recommended fix.' if self.after >= 1 else 'The recommended fixes together remove everything Parallax knows about. Unknown weaknesses may remain.')


def _table(rows, widths):
    table = Table([[_p(c, CELL_HEAD) if n == 0 else c if isinstance(c, Flowable) else _p(c, CELL) for c in row] for n, row in enumerate(rows)], colWidths=[w * mm * 169.5 / sum(widths) for w in widths], repeatRows=1)
    table.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LINEBELOW', (0, 0), (-1, 0), .8, INK), ('LINEBELOW', (0, 1), (-1, -1), .4, LINE),
                               ('LEFTPADDING', (0, 0), (0, -1), 0), ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 5)]))
    return table


def _when(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime('%d %b %Y, %H:%M:%S UTC')


def render(investigation: dict, story: dict, card: dict) -> bytes:
    steps = [f for f in story['fixes'] if not f['alternative']]
    after = steps[-1]['after'] if steps else None
    flow = [_p(investigation['title'], SMALL), _p(story['headline'], TITLE), Spacer(1, 6), _p(story['summary']), Spacer(1, 10)]
    if story['host']:
        flow.append(Risk(story['risk']['score'], story['risk']['level'], after))
    if story['detections']:
        flow.append(_p('What happened', HEAD))
        for d in story['detections'][:20]:
            t = d['technique']
            flow.append(KeepTogether([_p(f'{d["id"]}  {d["title"]}', CELL_HEAD), _p(d['headline']), _p(' '.join(d['explanation']['reasons']), SMALL),
                                      _p(f'{_when(d["start"])}, lasted {duration(d["end"] - d["start"])}. {sure(d["confidence"])}.' + (f' MITRE ATT&CK {t[0]}, {t[1]}.' if t else ''), SMALL), Spacer(1, 7)]))
    if steps:
        flow += [_p('What to fix, in order', HEAD)]
        for n, f in enumerate(steps, 1):
            flow.append(KeepTogether([_p(f'{n}. {f["title"]}', CELL_HEAD), _p(f'{f["why"]} Risk goes from {f["before"]:.0f} to {f["after"]:.0f}. {f["effort_words"]}.'), *(_p(f'•  {s}', SMALL) for s in f['steps']), Spacer(1, 7)]))
    if story['doors']:
        flow += [_p(f'What is open on {story["host"]}', HEAD), _table([['', 'Service', 'Version', 'Activity', 'Weak points'], *([d['id'], f'{d["label"]}' + (f' (port {d["port"]})' if d['port'] > 0 else ''), f'{d["product"]} {d["version"]}'.strip() or 'Not known', d['pressure_words'], len(d['weaknesses'])] for d in story['doors'])], [12, 42, 50, 48, 22])]
    if story['weaknesses']:
        rows = [['', 'Severity', 'Weakness', 'How we know']]
        rows += [[w['id'], Paragraph(w['severity'].capitalize(), _style(w['severity'], 8.5, 11.5, BOLD, SEVERITY[w['severity']])), w['title'], w['evidence']] for w in story['weaknesses'][:60]]
        flow += [_p('Weak points', HEAD), _table(rows, [12, 18, 62, 82])]
    flow.append(_p('How far to trust this', HEAD))
    e = card.get('evaluation') or {}
    notes = ['The risk number ranks what to do first. It combines how much pressure is on each door with how serious the weakness behind it is. It does not predict what will happen.',
             f'Vulnerabilities are matched by exact version against an archive covering 2020 to 2025. Newer ones are not included, and a system vendor may have fixed a flaw without changing the version number.']
    if story['detections']:
        notes.append(f'The detector raised {e.get("false_alarms", "an unknown number of")} false alarms in {e.get("normal_windows", "an unknown number of")} samples of real ordinary traffic. It misses slow attacks that look like a person, such as about one request or guess a second.')
    if story['gaps']['no_scan']:
        notes.append('No system was scanned, so weaknesses may be missing.')
    if story['gaps']['no_capture']:
        notes.append('No traffic was examined, so attacks may be missing.')
    for c in investigation['captures']:
        reading = c['analysis']['reading']
        if reading['truncated'] or reading['limited']:
            notes.append(f'{c["name"]} was {"cut short" if reading["truncated"] else "larger than the limit"}, so only {c["analysis"]["packets"]:,} packets were examined.')
        if reading.get('crowded'):
            notes.append(f'{c["name"]} holds more conversations than the limit. The first {c["analysis"]["windows"]:,} were examined.')
        if reading.get('unlisted'):
            notes.append(f'{c["name"]} has {reading["unlisted"]:,} smaller detections that are not listed.')
    for s in investigation['scans']:
        if s.get('shortened'):
            notes.append(f'{s["name"]} had too many findings to keep. The {len(s["weaknesses"]):,} most serious are included.')
    flow += [item for n in notes for item in (_p(n, BODY), Spacer(1, 4))]
    buffer, made = BytesIO(), _when(datetime.now(timezone.utc).timestamp())

    def frame(c, doc):
        c.saveState()
        c.setFillColor(RED)
        c.circle(22.7 * mm, 283 * mm, 2.6 * mm, stroke=0, fill=1)
        c.setFillColor(CYAN)
        c.circle(25.5 * mm, 283 * mm, 2.6 * mm, stroke=0, fill=1)
        c.setFillColor(INK)
        c.setFont(BOLD, 10)
        c.drawString(30.2 * mm, 281.8 * mm, 'Parallax')
        c.setFillColor(MUTED)
        c.setFont(REGULAR, 8)
        c.drawString(20.1 * mm, 10 * mm, f'Made {made}')
        c.drawRightString(189.9 * mm, 10 * mm, f'Page {doc.page}')
        c.restoreState()
    SimpleDocTemplate(buffer, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=24 * mm, bottomMargin=18 * mm, title=investigation['title'], author='Parallax').build(flow, onFirstPage=frame, onLaterPages=frame)
    return buffer.getvalue()
