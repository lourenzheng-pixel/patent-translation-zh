#!/usr/bin/env python3
"""Create the canonical four-section patent-translation DOCX template."""

import argparse
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Mm, Pt


LABELS = [
    "名称",
    "公开号",
    "公开日",
    "申请号",
    "申请日",
    "优先权",
    "法律状态",
    "申请人/专利权人",
    "发明人",
    "权利要求数",
    "独权数",
    "摘要",
    "首图",
]
HEADERS = ["著录项目Bib Data", "权利要求书Claims", "说明书Description", "说明书附图Drawings"]
MARKERS = ["[[CLAIMS]]", "[[DESCRIPTION]]", "[[DRAWINGS]]"]


def set_font(run, *, size=10.5, bold=False, chinese=True):
    run.font.name = "Times New Roman"
    run.font.size = Pt(size)
    run.bold = bold
    rpr = run._element.get_or_add_rPr()
    fonts = rpr.rFonts
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.append(fonts)
    fonts.set(qn("w:ascii"), "Times New Roman")
    fonts.set(qn("w:hAnsi"), "Times New Roman")
    fonts.set(qn("w:cs"), "Times New Roman")
    fonts.set(qn("w:eastAsia"), "宋体" if chinese else "Times New Roman")


def set_cell_width(cell, width_twips):
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_w = tc_pr.first_child_found_in("w:tcW")
    if tc_w is None:
        tc_w = OxmlElement("w:tcW")
        tc_pr.append(tc_w)
    tc_w.set(qn("w:w"), str(width_twips))
    tc_w.set(qn("w:type"), "dxa")


def set_table_fixed(table, widths):
    table.autofit = False
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    tbl_pr = table._tbl.tblPr
    layout = tbl_pr.first_child_found_in("w:tblLayout")
    if layout is None:
        layout = OxmlElement("w:tblLayout")
        tbl_pr.append(layout)
    layout.set(qn("w:type"), "fixed")
    grid = table._tbl.tblGrid
    for child in list(grid):
        grid.remove(child)
    for width in widths:
        col = OxmlElement("w:gridCol")
        col.set(qn("w:w"), str(width))
        grid.append(col)
    for row in table.rows:
        for index, cell in enumerate(row.cells):
            set_cell_width(cell, widths[index])
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER


def add_page_field(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    value = OxmlElement("w:t")
    value.text = "1"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for element in (begin, instr, separate, value, end):
        run._r.append(element)
    set_font(run, size=9)


def configure_section(section, header_text):
    section.page_width = Mm(210)
    section.page_height = Mm(297)
    section.top_margin = Mm(28)
    section.left_margin = Mm(28)
    section.right_margin = Mm(18)
    section.bottom_margin = Mm(18)
    section.header_distance = Mm(12.7)
    section.footer_distance = Mm(12.7)
    section.header.is_linked_to_previous = False
    section.footer.is_linked_to_previous = False
    header = section.header
    header_p = header.paragraphs[0]
    header_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    header_p.clear()
    set_font(header_p.add_run(header_text), size=9)
    footer_p = section.footer.paragraphs[0]
    footer_p.clear()
    add_page_field(footer_p)


def create_template(output):
    document = Document()
    document.core_properties.title = "Patent Translation Template"
    document.core_properties.subject = "Canonical four-section patent translation layout"
    document.core_properties.author = ""
    document.core_properties.last_modified_by = ""
    normal = document.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(10.5)
    fonts = normal.element.get_or_add_rPr().rFonts
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        normal.element.get_or_add_rPr().append(fonts)
    fonts.set(qn("w:ascii"), "Times New Roman")
    fonts.set(qn("w:hAnsi"), "Times New Roman")
    fonts.set(qn("w:eastAsia"), "宋体")

    configure_section(document.sections[0], HEADERS[0])
    table = document.add_table(rows=len(LABELS), cols=2)
    table.style = "Table Grid"
    widths = [1984, 7030]
    for index, label in enumerate(LABELS):
        left, right = table.rows[index].cells
        left.text = ""
        right.text = ""
        lp = left.paragraphs[0]
        rp = right.paragraphs[0]
        set_font(lp.add_run(label), size=10.5, bold=True)
        set_font(rp.add_run("/"), size=10.5)
    set_table_fixed(table, widths)

    for header_text, marker in zip(HEADERS[1:], MARKERS):
        section = document.add_section(WD_SECTION.NEW_PAGE)
        configure_section(section, header_text)
        paragraph = document.add_paragraph()
        set_font(paragraph.add_run(marker), size=1)

    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    document.save(output)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output")
    args = parser.parse_args()
    create_template(args.output)
    print(Path(args.output).resolve())


if __name__ == "__main__":
    main()
