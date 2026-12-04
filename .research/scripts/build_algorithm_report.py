"""Render the algorithm report, reusing the project's existing handout styles."""
from pathlib import Path
import html
import re
import textwrap

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.platypus import Paragraph, Preformatted, Spacer, Table, TableStyle
import build_study_pdf as style

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / 'study/algorithm-research-2026-11-11'
SOURCE = FOLDER / '算法研究报告.md'
OUTPUT = FOLDER / '算法研究报告.pdf'


def inline(value):
    value = html.escape(value)
    value = re.sub(r'\[([^\]]+)\]\((https?://[^\s)]+)\)',
                   r'<link href="\2" color="#255872"><u>\1</u></link>', value)
    value = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', value)
    value = re.sub(r'`([^`]+)`', r'<font color="#255872">\1</font>', value)
    return value


def frame(canvas, doc):
    canvas.saveState()
    canvas.setFont('Song', 8)
    canvas.setFillColor(colors.HexColor('#627483'))
    if doc.page > 1:
        canvas.drawString(52, A4[1] - 28, 'Blender 多用户协同 · 核心算法比较与创新方向')
    canvas.drawString(52, 27, '2026-11-11  |  固定源码、证据边界与候选假设见正文')
    canvas.drawRightString(A4[0] - 52, 27, str(doc.page))
    canvas.restoreState()


def build():
    lines = SOURCE.read_text(encoding='utf-8').splitlines()
    story = []
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if not line:
            i += 1
            continue
        if line.startswith('```'):
            block = []
            i += 1
            while i < len(lines) and not lines[i].startswith('```'):
                block.extend(textwrap.wrap(lines[i], 86, replace_whitespace=False,
                                           drop_whitespace=False) or [''])
                i += 1
            story.append(Preformatted('\n'.join(block), style.code_style))
        elif line.startswith('|'):
            rows = []
            while i < len(lines) and lines[i].strip().startswith('|'):
                row = [v.strip() for v in lines[i].strip().strip('|').split('|')]
                if not all(re.fullmatch(r'[-: ]+', v) for v in row):
                    rows.append(row)
                i += 1
            columns = len(rows[0])
            ratios = [0.33, 0.67] if columns == 2 else [0.19, 0.40, 0.41]
            data = [[Paragraph(inline(v), style.cell_header if n == 0 else style.cell)
                     for v in row] for n, row in enumerate(rows)]
            table = Table(data, colWidths=[style.WIDTH * r for r in ratios],
                          repeatRows=1, hAlign='LEFT')
            table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), style.ACCENT),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1),
                 [colors.HexColor('#F2F6F8'), colors.white]),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('LEFTPADDING', (0, 0), (-1, -1), 7),
                ('RIGHTPADDING', (0, 0), (-1, -1), 7),
                ('TOPPADDING', (0, 0), (-1, -1), 6),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                ('LINEBELOW', (0, -1), (-1, -1), .4, colors.HexColor('#CAD6DF')),
            ]))
            story.extend([table, Spacer(1, 9)])
            continue
        elif line.startswith('# '):
            story.append(Paragraph(inline(line[2:]), style.title))
        elif line.startswith('## '):
            story.append(Paragraph(inline(line[3:]), style.h2))
        elif line.startswith('### '):
            story.append(Paragraph(inline(line[4:]), style.h3))
        elif line.startswith('- '):
            story.append(Paragraph('· ' + inline(line[2:]), style.list_style))
        elif re.match(r'^\d+\. ', line):
            story.append(Paragraph(inline(line), style.list_style))
        else:
            story.append(Paragraph(inline(line), style.body))
        i += 1
    doc = style.Handout(str(OUTPUT), pagesize=A4, leftMargin=52, rightMargin=52,
                        topMargin=48, bottomMargin=47,
                        title='Blender 多用户协同：核心算法比较与创新方向',
                        author='Blender 协同算法研究项目',
                        subject='固定源码比较、CoMaya 理论与可验证的候选算法')
    doc.build(story, onFirstPage=frame, onLaterPages=frame)
    print(OUTPUT)


if __name__ == '__main__':
    build()
