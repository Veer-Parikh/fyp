"""The PDF for one system."""

from reportlab.lib.units import mm
from reportlab.platypus import Flowable, KeepTogether, Paragraph, Spacer

from .. import knowledge
from ..pdf import BOLD, CELL_HEAD, CYAN, HEAD, INK, LINE, MUTED, RED, REGULAR, SEVERITY, SMALL, TITLE, WIDTH, build, notes, p, section, style, table_of, when


class Risk(Flowable):
    """The score on a line, with where it lands after the recommended fixes."""

    def __init__(self, score, level, after):
        super().__init__()
        self.score, self.level, self.after, self.width, self.height = score, level, after, WIDTH, 22 * mm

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


def render(system: dict, summary: dict) -> bytes:
    steps = [f for f in summary['fixes'] if not f['alternative']]
    flow = [p(system['title'], SMALL), p(summary['headline'], TITLE), Spacer(1, 6), p(summary['summary']), Spacer(1, 10)]
    if system['scans']:
        flow.append(Risk(summary['risk']['score'], summary['risk']['level'], steps[-1]['after'] if steps else None))
    if steps:
        flow += [p('What to fix, in order', HEAD)]
        for n, f in enumerate(steps, 1):
            flow.append(KeepTogether([p(f'{n}. {f["title"]}', CELL_HEAD), p(f'{f["why"]} The score goes from {f["before"]:.0f} to {f["after"]:.0f}. {f["effort_words"]}.'), *(p(f'•  {s}', SMALL) for s in f['steps']), Spacer(1, 7)]))
    if summary['doors']:
        flow += section('What is open', table_of([['', 'Service', 'Version', 'Weak points'], *([d['id'], d['label'] + (f' (port {d["port"]})' if d['port'] else ''), f'{d["product"]} {d["version"]}'.strip() or 'Not known', len(d['weaknesses'])] for d in summary['doors'])], [12, 52, 82, 28]))
    if summary['weaknesses']:
        rows = [['', 'Severity', 'Weak point', 'How we know']]
        rows += [[w['id'], Paragraph(w['severity'].capitalize(), style(w['severity'], 8.5, 11.5, BOLD, SEVERITY[w['severity']])), w['title'], w['evidence']] for w in summary['weaknesses'][:60]]
        flow += section('Weak points', table_of(rows, [12, 18, 62, 82]))
    remarks = ['The level is that of the most serious weak point left. The number ranks what to do first. It does not predict an attack.',
               f'Known flaws are matched by exact version against an archive covering {knowledge.COVERAGE}. Newer ones are not included, and a system vendor may have fixed a flaw without changing the version number.']
    if summary['hidden_doors']:
        remarks.append(f'{summary["hidden_doors"]} more open doors are not listed.')
    for s in system['scans']:
        remarks.append(f'{s["name"]} on {when(s["added"])} covered {s["covered"]}.' + (' It did not finish, so something may be missing.' if s.get('incomplete') else '') + (f' It found too much to keep, so the {len(s["weaknesses"]):,} most serious are included.' if s.get('shortened') else ''))
    return build(system['title'], 'vulnerability scanner', RED, flow + section('How far to trust this', *notes(remarks)))
