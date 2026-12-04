"""Render this project's study handout; the Markdown remains the editable source."""
from pathlib import Path
import html
import re
import textwrap

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Preformatted,
)


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'study' / '学习报告与复现指南.md'
OUTPUT = ROOT / 'study' / '学习报告与复现指南.pdf'
pdfmetrics.registerFont(TTFont('Song', r'C:\Windows\Fonts\simsun.ttc', subfontIndex=0))
pdfmetrics.registerFont(TTFont('Hei', r'C:\Windows\Fonts\simhei.ttf'))
pdfmetrics.registerFontFamily('Song', normal='Song', bold='Hei', italic='Song', boldItalic='Hei')

INK = colors.HexColor('#182635')
ACCENT = colors.HexColor('#255872')
WIDTH = A4[0] - 104
body = ParagraphStyle('Body', fontName='Song', fontSize=10.5, leading=17,
                      textColor=INK, spaceAfter=7, wordWrap='CJK', alignment=TA_LEFT)
title = ParagraphStyle('Title', parent=body, fontName='Hei', fontSize=22, leading=31,
                       spaceAfter=15, textColor=colors.black)
h2 = ParagraphStyle('H2', parent=body, fontName='Hei', fontSize=15, leading=22,
                    spaceBefore=15, spaceAfter=9, keepWithNext=True, textColor=ACCENT)
h3 = ParagraphStyle('H3', parent=body, fontName='Hei', fontSize=11.8, leading=19,
                    spaceBefore=10, spaceAfter=6, keepWithNext=True)
cell = ParagraphStyle('Cell', parent=body, fontSize=9.1, leading=14.5, spaceAfter=0)
cell_header = ParagraphStyle('HeaderCell', parent=cell, fontName='Hei',
                             textColor=colors.white)
list_style = ParagraphStyle('List', parent=body, leftIndent=12, firstLineIndent=-9,
                            spaceAfter=5)
code_style = ParagraphStyle('Code', fontName='Courier', fontSize=8.2, leading=12,
                            leftIndent=8, rightIndent=8, spaceBefore=3, spaceAfter=8)


def inline(text):
    text = html.escape(text)
    text = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', text)
    text = re.sub(r'(?<!\*)\*([^*]+)\*(?!\*)', r'<i>\1</i>', text)
    text = re.sub(r'`([^`]+)`', r'<font color="#255872">\1</font>', text)
    return text


class Handout(SimpleDocTemplate):
    def afterFlowable(self, flowable):
        if isinstance(flowable, Paragraph) and flowable.style.name == 'H2':
            label = flowable.getPlainText()
            key = 'chapter-' + label.split(' ')[0]
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(label, key, level=0, closed=False)


def page_frame(canvas, doc):
    canvas.saveState()
    canvas.setFont('Song', 8)
    canvas.setFillColor(colors.HexColor('#627483'))
    if doc.page > 1:
        canvas.drawString(52, A4[1] - 28, '协作三维设计论文学习报告与复现指南')
    canvas.drawString(52, 27, '2026 年 10 月 27 日  |  来源页码见正文')
    canvas.drawRightString(A4[0] - 52, 27, str(doc.page))
    canvas.restoreState()


def build():
    lines = SOURCE.read_text(encoding='utf-8').replace('\u2013', '-').splitlines()
    story = []
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if not line:
            i += 1
            continue
        if line.startswith('```'):
            i += 1
            block = []
            while i < len(lines) and not lines[i].startswith('```'):
                block.extend(textwrap.wrap(lines[i], width=92, replace_whitespace=False,
                                           drop_whitespace=False) or [''])
                i += 1
            style = ParagraphStyle('CodeBlock', parent=code_style)
            if any(ord(c) > 127 for c in '\n'.join(block)):
                style.fontName = 'Song'
                style.fontSize = 9
                style.leading = 14
            story.append(Preformatted('\n'.join(block), style))
            i += 1
            continue
        if line.startswith('|'):
            rows = []
            while i < len(lines) and lines[i].strip().startswith('|'):
                items = [x.strip() for x in lines[i].strip().strip('|').split('|')]
                if not all(re.fullmatch(r'[-: ]+', x) for x in items):
                    rows.append(items)
                i += 1
            columns = len(rows[0])
            ratios = {2: [0.30, 0.70], 3: [0.22, 0.38, 0.40],
                      4: [0.16, 0.40, 0.24, 0.20]}.get(columns)
            widths = [WIDTH * x for x in ratios] if ratios else [WIDTH / columns] * columns
            data = [[Paragraph(inline(value), cell_header if r == 0 else cell)
                     for value in row] for r, row in enumerate(rows)]
            table = Table(data, colWidths=widths, repeatRows=1, hAlign='LEFT')
            table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), ACCENT),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.HexColor('#F2F6F8'), colors.white]),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('LEFTPADDING', (0, 0), (-1, -1), 7),
                ('RIGHTPADDING', (0, 0), (-1, -1), 7),
                ('TOPPADDING', (0, 0), (-1, -1), 6),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                ('LINEBELOW', (0, -1), (-1, -1), 0.4, colors.HexColor('#CAD6DF')),
            ]))
            story.extend([table, Spacer(1, 9)])
            continue
        if line.startswith('# '):
            story.append(Paragraph(inline(line[2:]), title))
        elif line.startswith('## '):
            if line.startswith('## 11 '):
                story.append(PageBreak())
            story.append(Paragraph(inline(line[3:]), h2))
        elif line.startswith('### '):
            story.append(Paragraph(inline(line[4:]), h3))
        elif line.startswith('- '):
            story.append(Paragraph('· ' + inline(line[2:]), list_style))
        elif re.match(r'^\d+\. ', line):
            story.append(Paragraph(inline(line), list_style))
        else:
            story.append(Paragraph(inline(line), body))
        i += 1
    doc = Handout(str(OUTPUT), pagesize=A4, leftMargin=52, rightMargin=52,
                  topMargin=48, bottomMargin=47, title='协作三维设计论文学习报告与复现指南',
                  author='研究学习材料', subject='CoMaya 2008 与依赖冲突检测 2013')
    doc.build(story, onFirstPage=page_frame, onLaterPages=page_frame)
    print(OUTPUT)


if __name__ == '__main__':
    build()
