"""The look of a PDF report, shared by both tools."""

from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import CondPageBreak, Flowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

INK, MUTED, LINE, RED, CYAN = HexColor('#191B2C'), HexColor('#5B5E7A'), HexColor('#D9DAE6'), HexColor('#D8412F'), HexColor('#0B7F90')
WIDTH = 169.5 * mm
FONTS = Path(__file__).parents[1] / 'data' / 'fonts'
REGULAR, BOLD = 'Helvetica', 'Helvetica-Bold'
if (FONTS / 'Archivo-Regular.ttf').exists():
    pdfmetrics.registerFont(TTFont('Archivo', FONTS / 'Archivo-Regular.ttf'))
    pdfmetrics.registerFont(TTFont('Archivo-Bold', FONTS / 'Archivo-Bold.ttf'))
    REGULAR, BOLD = 'Archivo', 'Archivo-Bold'
SEVERITY = {'critical': RED, 'high': RED, 'medium': HexColor('#8A5A00'), 'low': MUTED, 'info': MUTED}


def style(name, size, lead, font=REGULAR, color=INK, **extra):
    return ParagraphStyle(name, fontName=font, fontSize=size, leading=lead, textColor=color, **extra)


TITLE, HEAD = style('title', 21, 25, BOLD), style('head', 13, 17, BOLD, spaceBefore=16, spaceAfter=6)
BODY, SMALL, CELL = style('body', 9.5, 14), style('small', 8, 11.5, color=MUTED), style('cell', 8.5, 11.5)
CELL_HEAD = style('cellhead', 8.5, 11.5, BOLD)


def p(text, style=BODY):
    return Paragraph(escape(str(text)), style)


def table_of(rows, widths):
    table = Table([[p(c, CELL_HEAD) if n == 0 else c if isinstance(c, Flowable) else p(c, CELL) for c in row] for n, row in enumerate(rows)], colWidths=[w * WIDTH / sum(widths) for w in widths], repeatRows=1)
    table.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LINEBELOW', (0, 0), (-1, 0), .8, INK), ('LINEBELOW', (0, 1), (-1, -1), .4, LINE),
                               ('LEFTPADDING', (0, 0), (0, -1), 0), ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 5)]))
    return table


def section(title: str, *content) -> list:
    """A heading that moves to the next page when nothing would fit under it."""
    return [CondPageBreak(45 * mm), p(title, HEAD), *content]


def when(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime('%d %b %Y, %H:%M:%S UTC')


def notes(rows: list[str]) -> list:
    return [item for row in rows for item in (p(row), Spacer(1, 4))]


def build(title: str, tool: str, accent, flow: list) -> bytes:
    buffer, made = BytesIO(), when(datetime.now(timezone.utc).timestamp())

    def frame(c, doc):
        c.saveState()
        c.setStrokeColor(accent)
        c.setLineWidth(1.5 * mm)
        c.circle(21.6 * mm, 283 * mm, 2.4 * mm, stroke=1, fill=0)
        c.setFillColor(INK)
        c.setFont(BOLD, 10)
        c.drawString(27.5 * mm, 281.8 * mm, f'Parallax {tool}')
        c.setFillColor(MUTED)
        c.setFont(REGULAR, 8)
        c.drawString(20.1 * mm, 10 * mm, f'Made {made}')
        c.drawRightString(189.9 * mm, 10 * mm, f'Page {doc.page}')
        c.restoreState()
    SimpleDocTemplate(buffer, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=24 * mm, bottomMargin=18 * mm, title=title, author='Parallax').build(flow, onFirstPage=frame, onLaterPages=frame)
    return buffer.getvalue()
