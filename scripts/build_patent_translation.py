#!/usr/bin/env python3
"""Build a patent-translation DOCX from the canonical template and JSON inputs."""

import argparse
import json
import re
import sys
from pathlib import Path

from PIL import Image
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt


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
ALLOWED_ROW_TYPES = {"claim", "description", "heading"}
MARKERS = {"claims": "[[CLAIMS]]", "description": "[[DESCRIPTION]]", "drawings": "[[DRAWINGS]]"}
FORBIDDEN_DELIVERY_TEXT = ("译文底稿", "Google Patents:", "Google Patents：", "TODO", "TBD", "XXX")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def set_font(run, *, chinese=True, size=10.5, bold=False):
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
    # Always keep SimSun as eastAsia fallback so JP/KR/TW source runs render CJK cleanly in Word & WPS
    fonts.set(qn("w:eastAsia"), "宋体")


def clear_paragraph(paragraph):
    for child in list(paragraph._p):
        if child.tag != qn("w:pPr"):
            paragraph._p.remove(child)


def clear_cell(cell):
    for paragraph in cell.paragraphs:
        clear_paragraph(paragraph)
    if not cell.paragraphs:
        cell.add_paragraph()


def remove_paragraph(paragraph):
    parent = paragraph._element.getparent()
    parent.remove(paragraph._element)


def find_marker(document, marker):
    for paragraph in document.paragraphs:
        if paragraph.text.strip() == marker:
            return paragraph
    raise ValueError(f"Template marker not found: {marker}")


def resolve_output_mode(source_language, requested):
    if requested != "auto":
        return requested
    language = (source_language or "").strip().lower().replace("_", "-")
    return "zh_only" if language.startswith("zh") else "bilingual"


def normalize_rows(payload):
    rows = payload.get("rows", []) if isinstance(payload, dict) else payload
    if not isinstance(rows, list):
        raise ValueError("translations JSON must contain a rows array")
    normalized = []
    for index, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            raise ValueError(f"translation row {index} is not an object")
        row_id = str(row.get("id", f"p{index:04d}"))
        row_type = str(row.get("type", "description")).strip().lower()
        if row_type not in ALLOWED_ROW_TYPES:
            raise ValueError(
                f"translation row {row_id} has unsupported type '{row_type}'; "
                f"allowed types are {sorted(ALLOWED_ROW_TYPES)} (put title/abstract in bibliography JSON)"
            )
        normalized.append(
            {
                "id": row_id,
                "type": row_type,
                "source": str(row.get("source", row.get("en", ""))).strip(),
                "zh": str(row.get("zh", "")).strip(),
            }
        )
    return normalized


def normalize_bibliography(payload):
    if not isinstance(payload, dict):
        raise ValueError("bibliography JSON must be an object")
    fields = dict(payload.get("fields", payload))
    fields.update(payload.get("bibliographic_overrides", {}))
    user_supplied = set(payload.get("user_supplied_fields", []))
    provenance = payload.get("provenance", {})
    status = str(fields.get("法律状态", "/") or "/").strip()
    status_provenance = provenance.get("法律状态", {}) if isinstance(provenance, dict) else {}
    status_verified = isinstance(status_provenance, dict) and status_provenance.get("verified") is True
    if status != "/" and "法律状态" not in user_supplied and not status_verified:
        raise ValueError("法律状态必须由用户提供或具有 verified=true 的可靠来源记录")

    result = {label: str(fields.get(label, "/") or "/").strip() for label in LABELS if label != "首图"}
    result["发明人"] = re.sub(r"\s*[（(][^）)]*Google Patents[^）)]*[）)]\s*$", "", result["发明人"]).strip() or "/"
    for label, value in result.items():
        if any(token in value for token in FORBIDDEN_DELIVERY_TEXT):
            raise ValueError(f"著录字段 {label} 含内部过程文字")
    return result


def normalize_drawings(payload):
    if payload is None:
        return []
    drawings = payload.get("drawings", []) if isinstance(payload, dict) else payload
    if not isinstance(drawings, list):
        raise ValueError("drawings JSON must be an array or contain a drawings array")
    result = []
    for index, item in enumerate(drawings, start=1):
        if isinstance(item, str):
            item = {"path": item}
        path = Path(item.get("path", "")).expanduser().resolve()
        if not path.is_file():
            raise ValueError(f"drawing file not found: {path}")
        result.append({"path": path, "caption": str(item.get("caption", f"图 {index}"))})
    return result


def add_text_before(marker, text, *, chinese, bold=False, center=False, size=10.5):
    paragraph = marker.insert_paragraph_before()
    if center:
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run(text)
    set_font(run, chinese=chinese, size=size, bold=bold)
    return paragraph


def add_row_before(marker, row, output_mode):
    is_heading = row["type"] == "heading"
    if output_mode == "zh_only":
        if not row["zh"]:
            raise ValueError(f"Missing Chinese text for {row['id']}")
        add_text_before(marker, row["zh"], chinese=True, bold=is_heading)
        return
    if not row["source"] or not row["zh"]:
        raise ValueError(f"Bilingual output requires source and zh text for {row['id']}")
    add_text_before(marker, row["source"], chinese=False, bold=is_heading)
    add_text_before(marker, row["zh"], chinese=True, bold=is_heading)


def fitted_dimensions(path, max_width, max_height):
    with Image.open(path) as image:
        width, height = image.size
    ratio = min(max_width / width, max_height / height)
    return Inches(width * ratio), Inches(height * ratio)


def add_picture_to_cell(cell, path):
    clear_cell(cell)
    paragraph = cell.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    width, height = fitted_dimensions(path, 3.25, 2.45)
    paragraph.add_run().add_picture(str(path), width=width, height=height)


def caption_text(value, index):
    text = (value or f"图 {index}").strip()
    if text.startswith("[") and text.endswith("]"):
        return text
    text = re.sub(r"^图\s*", "图 ", text)
    return f"[{text}]"


def add_drawing_before(marker, drawing, index):
    image_paragraph = marker.insert_paragraph_before()
    image_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    width, height = fitted_dimensions(drawing["path"], 6.46, 8.35)
    image_paragraph.add_run().add_picture(str(drawing["path"]), width=width, height=height)
    add_text_before(marker, caption_text(drawing["caption"], index), chinese=True, bold=True, center=True, size=15)


def fill_table(document, bibliography, drawings):
    if len(document.tables) != 1:
        raise ValueError("Template must contain exactly one bibliographic table")
    table = document.tables[0]
    if len(table.rows) != 13 or len(table.columns) != 2:
        raise ValueError("Template bibliographic table must be 13x2")
    labels = [row.cells[0].text.strip() for row in table.rows]
    if labels != LABELS:
        raise ValueError("Template bibliographic labels do not match the canonical contract")
    for row, label in zip(table.rows, LABELS):
        value_cell = row.cells[1]
        clear_cell(value_cell)
        if label == "首图" and drawings:
            add_picture_to_cell(value_cell, drawings[0]["path"])
        else:
            run = value_cell.paragraphs[0].add_run(bibliography.get(label, "/") if label != "首图" else "/")
            set_font(run, chinese=True)


def build(args):
    translations_payload = load_json(args.translations)
    bib_payload = load_json(args.bibliography)
    drawing_payload = load_json(args.drawings) if args.drawings else None
    rows = normalize_rows(translations_payload)
    bibliography = normalize_bibliography(bib_payload)
    drawings = normalize_drawings(drawing_payload) if args.include_drawings else []
    payload_language = translations_payload.get("source_language", "") if isinstance(translations_payload, dict) else ""
    output_mode = resolve_output_mode(args.source_language or payload_language, args.output_mode)

    document = Document(args.template)
    claims_marker = find_marker(document, MARKERS["claims"])
    description_marker = find_marker(document, MARKERS["description"])
    drawings_marker = find_marker(document, MARKERS["drawings"])
    fill_table(document, bibliography, drawings)

    for row in rows:
        if row["type"] == "claim":
            add_row_before(claims_marker, row, output_mode)
        elif row["type"] in {"description", "heading"}:
            add_row_before(description_marker, row, output_mode)
    for index, drawing in enumerate(drawings, start=1):
        add_drawing_before(drawings_marker, drawing, index)

    for marker in (claims_marker, description_marker, drawings_marker):
        remove_paragraph(marker)
    document.core_properties.title = f"{args.evidence_label + ' ' if args.evidence_label else ''}专利中文译文"
    document.core_properties.author = ""
    document.core_properties.last_modified_by = ""
    document.core_properties.comments = ""
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    document.save(output)
    return output_mode, len(drawings)


def parse_args(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--template", required=True)
    parser.add_argument("--translations", required=True)
    parser.add_argument("--bibliography", required=True)
    parser.add_argument("--drawings")
    parser.add_argument("--output", required=True)
    parser.add_argument("--source-language", default="")
    parser.add_argument("--output-mode", choices=["auto", "zh_only", "bilingual"], default="auto")
    parser.add_argument("--include-drawings", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--evidence-label", default="")
    return parser.parse_args(argv)


def main(argv=None):
    try:
        args = parse_args(argv)
        mode, drawing_count = build(args)
        print(json.dumps({"output": str(Path(args.output).resolve()), "output_mode": mode, "drawings": drawing_count}, ensure_ascii=False))
        return 0
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
