"""Capstone Report markdown → PDF（H57：Report PDF 含双语标题 + Prompt Log）
用法：python Python_Scripts/build_report_pdf.py
依赖：pip install reportlab；字体用本机微软雅黑（msyh.ttc / msyhbd.ttc）
"""
import re
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.fonts import addMapping
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Preformatted

BASE = Path(__file__).resolve().parent.parent
SRC = BASE / "Documentation" / "capstone_report.md"
OUT = BASE / "Documentation" / "capstone_report.pdf"

pdfmetrics.registerFont(TTFont("MSYH", r"C:\Windows\Fonts\msyh.ttc", subfontIndex=0))
pdfmetrics.registerFont(TTFont("MSYHBD", r"C:\Windows\Fonts\msyhbd.ttc", subfontIndex=0))
addMapping("MSYH", 0, 0, "MSYH")
addMapping("MSYH", 1, 0, "MSYHBD")
addMapping("MSYH", 0, 1, "MSYH")
addMapping("MSYH", 1, 1, "MSYHBD")

BLUE = colors.HexColor("#1D4E89")
H1 = ParagraphStyle("h1", fontName="MSYHBD", fontSize=17, leading=24, spaceAfter=4, textColor=BLUE)
H2 = ParagraphStyle("h2", fontName="MSYHBD", fontSize=13, leading=18, spaceBefore=12, spaceAfter=6, textColor=BLUE)
BODY = ParagraphStyle("body", fontName="MSYH", fontSize=10.5, leading=16, spaceAfter=6)
BULLET = ParagraphStyle("bullet", parent=BODY, leftIndent=14, bulletIndent=4)
CODE = ParagraphStyle("code", fontName="MSYH", fontSize=8.5, leading=12, backColor=colors.HexColor("#F4F6F8"))
CELL = ParagraphStyle("cell", fontName="MSYH", fontSize=8.5, leading=12)


def inline(text):
    t = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    return t


def main():
    lines = SRC.read_text(encoding="utf-8").splitlines()
    flow = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            block = []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                block.append(lines[i])
                i += 1
            flow.append(Preformatted("\n".join(block), CODE))
            flow.append(Spacer(1, 6))
        elif line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            data = [[Paragraph(inline(c), CELL) for c in r] for r in rows]
            tbl = Table(data, repeatRows=1)
            tbl.setStyle(TableStyle([
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#9AA7B4")),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DBE7F3")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]))
            flow.append(tbl)
            flow.append(Spacer(1, 6))
        elif line.startswith("## "):
            flow.append(Paragraph(inline(line[3:]), H2))
        elif line.startswith("# "):
            flow.append(Paragraph(inline(line[2:]), H1))
        elif line.startswith("- "):
            flow.append(Paragraph(inline(line[2:]), BULLET, bulletText="•"))
        elif line.strip():
            flow.append(Paragraph(inline(line), BODY))
        i += 1

    doc = SimpleDocTemplate(str(OUT), pagesize=A4,
                            leftMargin=2 * cm, rightMargin=2 * cm,
                            topMargin=1.8 * cm, bottomMargin=1.8 * cm,
                            title="Capstone Report - Digital Twin Workshop Path-Planning System")
    doc.build(flow)
    print(f"已生成 {OUT.name}：{OUT.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()