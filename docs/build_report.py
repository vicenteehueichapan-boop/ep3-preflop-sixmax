"""Convierte un Markdown de docs/ (subconjunto: títulos, párrafos, listas, tablas, citas, imágenes,
**negrita** y `código`) a DOCX con estilo de informe.

Uso: python docs/build_report.py docs/ARC42_EFT.md salida.docx
El PDF se genera después con Word (ver scripts/docx_to_pdf.ps1).
"""
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

NAVY, TEAL, GREY = RGBColor(0x10, 0x23, 0x2D), RGBColor(0x08, 0x7F, 0x79), RGBColor(0x55, 0x55, 0x55)
INLINE = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)")


def shade(cell, fill):
    props = cell._tc.get_or_add_tcPr()
    element = OxmlElement("w:shd")
    element.set(qn("w:val"), "clear"); element.set(qn("w:color"), "auto"); element.set(qn("w:fill"), fill)
    props.append(element)


def borders(table):
    element = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        b = OxmlElement("w:" + edge)
        b.set(qn("w:val"), "single"); b.set(qn("w:sz"), "4"); b.set(qn("w:color"), "C9D3D6")
        element.append(b)
    table._tbl.tblPr.append(element)


def add_inline(paragraph, text, size=None, color=None):
    for part in INLINE.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            run = paragraph.add_run(part[2:-2]); run.bold = True
        elif part.startswith("`") and part.endswith("`"):
            run = paragraph.add_run(part[1:-1]); run.font.name = "Consolas"; run.font.color.rgb = RGBColor(0x8A, 0x2B, 0x2B)
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            run = paragraph.add_run(part[1:-1]); run.italic = True
        else:
            run = paragraph.add_run(part)
        if size:
            run.font.size = Pt(size)
        if color is not None and not run.bold:
            run.font.color.rgb = color


def table(doc, rows):
    cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows if not re.match(r"^\|?\s*:?-{3,}", r.strip())]
    t = doc.add_table(rows=0, cols=len(cells[0])); borders(t); t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, values in enumerate(cells):
        row = t.add_row().cells
        for j, value in enumerate(values[:len(row)]):
            p = row[j].paragraphs[0]; p.paragraph_format.space_after = Pt(1)
            add_inline(p, value, size=8.5, color=RGBColor(255, 255, 255) if i == 0 else None)
            if i == 0:
                shade(row[j], "10232D")
                for run in p.runs:
                    run.bold = True
            elif i % 2 == 0:
                shade(row[j], "F2F6F7")
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def build(source, target):
    lines = Path(source).read_text(encoding="utf-8").splitlines()
    base = Path(source).parent
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.left_margin = section.right_margin = Cm(2)
    section.top_margin, section.bottom_margin = Cm(1.8), Cm(1.6)
    normal = doc.styles["Normal"]; normal.font.name = "Calibri"; normal.font.size = Pt(10)
    normal.paragraph_format.space_after = Pt(4)
    for name, size, color in (("Title", 24, NAVY), ("Heading 1", 15, NAVY), ("Heading 2", 12, TEAL), ("Heading 3", 11, TEAL)):
        style = doc.styles[name]; style.font.name = "Calibri"; style.font.size = Pt(size); style.font.color.rgb = color; style.font.bold = True
    footer = section.footer.paragraphs[0]; footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = footer.add_run("Preflop Six Max · EFT ITY1102 · arc42 · pág. "); run.font.size = Pt(8); run.font.color.rgb = GREY
    field = OxmlElement("w:fldSimple"); field.set(qn("w:instr"), "PAGE"); footer._p.append(field)

    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if line.startswith("|"):
            block = []
            while i < len(lines) and lines[i].startswith("|"):
                block.append(lines[i]); i += 1
            table(doc, block)
            continue
        image = re.match(r"!\[(.*?)\]\((.*?)\)", line.strip())
        if image:
            path = (base / image.group(2)).resolve()
            doc.add_picture(str(path), width=Cm(17))
            doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
            caption = doc.add_paragraph(); caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
            add_inline(caption, "Figura: " + image.group(1), size=8.5, color=GREY)
        elif line.startswith("# "):
            doc.add_paragraph(line[2:], style="Title")
        elif line.startswith("## "):
            heading = doc.add_heading(line[3:], level=1)
            heading.paragraph_format.keep_with_next = True
        elif line.startswith("### "):
            doc.add_heading(line[4:], level=2)
        elif line.startswith("> "):
            p = doc.add_paragraph(); p.paragraph_format.left_indent = Cm(0.6)
            add_inline(p, line[2:], size=9.5, color=GREY)
        elif re.match(r"^(\d+\.|-) ", line):
            style = "List Number" if line[0].isdigit() else "List Bullet"
            p = doc.add_paragraph(style=style)
            add_inline(p, re.sub(r"^(\d+\.|-) ", "", line))
        else:
            p = doc.add_paragraph()
            if line.startswith(("Amazon Web Services.", "Brown,", "Broadcom.", "Duoc UC.", "OWASP", "Prometheus Authors", "Richardson", "Starke")):
                p.paragraph_format.left_indent = Cm(1); p.paragraph_format.first_line_indent = Cm(-1)
            add_inline(p, line)
        i += 1
    doc.core_properties.author = "Vicente Hueichapan"
    doc.core_properties.title = "Preflop Six Max · arc42 · EFT ITY1102"
    doc.save(target)
    print(target)


if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2])
