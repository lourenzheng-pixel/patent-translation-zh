#!/usr/bin/env python3
"""Perform deterministic structural validation of a patent-translation DOCX."""

import argparse
import json
import re
import sys
from pathlib import Path
from zipfile import ZipFile

from docx import Document


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")


LABELS = [
    "名称", "公开号", "公开日", "申请号", "申请日", "优先权", "法律状态",
    "申请人/专利权人", "发明人", "权利要求数", "独权数", "摘要", "首图",
]
HEADERS = ["著录项目Bib Data", "权利要求书Claims", "说明书Description", "说明书附图Drawings"]
FORBIDDEN = ("译文底稿", "Google Patents:", "Google Patents：", "TODO", "TBD", "XXX", "\ufffd")
CAPTION_RE = re.compile(r"^\[图\s*[0-9A-Za-z\u4e00-\u9fff\-._/()]+\]$")
CLAIM_PATTERNS = (
    # Range-canceled claims: e.g. "1-3. (Canceled)" or "1~3. （删除）"
    re.compile(r"^(\d+)\s*[-~～－—]\s*(\d+)\s*(?:[.．、:：]|\s*[（(\[])"),
    # Bracketed JP/KR/TW/CN claim headers: 【請求項1】 / 【权利要求1】 / [Claim 1] / [权利要求1]
    re.compile(r"^[【\[](?:請求項|請求項|权利要求|權利要求|Claim|청구항)\s*(\d+)\s*[】\]]", re.IGNORECASE),
    # Explicit prefix: 第1项 / 請求項1 / 权利要求1：
    re.compile(r"^(?:第\s*(\d+)\s*[项項]|(?:請求項|請求項|权利要求|權利要求|Claim)\s*(\d+)(?:\b|[.．、:：\s]))", re.IGNORECASE),
    # Standard dot or Chinese pause-mark numbering: "1. ..." / "1．..." / "1、..."
    re.compile(r"^(\d+)\s*[.．、]"),
)


def section_paragraph_groups(document):
    groups = [[]]
    for paragraph in document.paragraphs:
        if paragraph._p.xpath("./w:pPr/w:sectPr"):
            groups.append([])
        else:
            groups[-1].append(paragraph)
    return groups


def extract_claim_numbers_from_text(line):
    stripped = line.strip()
    if not stripped:
        return []
    range_match = CLAIM_PATTERNS[0].match(stripped)
    if range_match:
        start, end = int(range_match.group(1)), int(range_match.group(2))
        if 1 <= start <= end and (end - start) <= 200:
            return list(range(start, end + 1))
    for pattern in CLAIM_PATTERNS[1:]:
        match = pattern.match(stripped)
        if match:
            for group in match.groups():
                if group is not None:
                    return [int(group)]
    return []


def count_unique_claims(document):
    groups = section_paragraph_groups(document)
    claim_group = groups[1] if len(groups) > 1 else []
    numbers = set()
    for paragraph in claim_group:
        numbers.update(extract_claim_numbers_from_text(paragraph.text))
    return len(numbers)


def inspect(docx_path, expected_claims=None, expected_drawings=None, require_drawings=False):
    docx_path = Path(docx_path)
    result = {"path": str(docx_path.resolve()), "errors": [], "warnings": []}
    with ZipFile(docx_path) as zf:
        result["zip_test"] = zf.testzip() or "ok"
        footer_xml = "".join(
            zf.read(name).decode("utf-8")
            for name in zf.namelist()
            if name.startswith("word/footer") and name.endswith(".xml")
        )
        result["has_page_field"] = "PAGE" in footer_xml
    document = Document(docx_path)
    result["sections"] = len(document.sections)
    result["headers"] = ["".join(p.text for p in section.header.paragraphs).strip() for section in document.sections]
    result["tables"] = len(document.tables)
    if document.tables:
        table = document.tables[0]
        result["table_rows"] = len(table.rows)
        result["table_columns"] = len(table.columns)
        result["labels"] = [row.cells[0].text.strip() for row in table.rows]
        result["first_figure_count"] = len(table.rows[-1].cells[1]._tc.xpath(".//w:drawing")) if len(table.rows) >= 13 else 0
    else:
        result.update({"table_rows": 0, "table_columns": 0, "labels": [], "first_figure_count": 0})
    result["claims"] = count_unique_claims(document)
    result["body_drawings"] = sum(len(p._p.xpath(".//w:drawing")) for p in document.paragraphs)
    result["captions"] = sum(1 for p in document.paragraphs if CAPTION_RE.fullmatch(p.text.strip()))
    text = "\n".join(p.text for p in document.paragraphs)
    text += "\n" + "\n".join(cell.text for table in document.tables for row in table.rows for cell in row.cells)
    result["forbidden_hits"] = [token for token in FORBIDDEN if token in text]

    checks = [
        (result["zip_test"] == "ok", "DOCX ZIP package is corrupt"),
        (result["sections"] == 4, "expected exactly four sections"),
        (result["headers"] == HEADERS, "section headers do not match canonical order"),
        (result["tables"] == 1, "expected exactly one bibliographic table"),
        (result["table_rows"] == 13 and result["table_columns"] == 2, "bibliographic table must be 13x2"),
        (result["labels"] == LABELS, "bibliographic labels do not match canonical contract"),
        (result["has_page_field"], "PAGE field is missing from footers"),
        (not result["forbidden_hits"], "delivery contains internal or placeholder text"),
    ]
    if expected_claims is not None:
        checks.append((result["claims"] == expected_claims, f"expected {expected_claims} claims, found {result['claims']}"))
    if expected_drawings is not None:
        checks.extend(
            [
                (result["body_drawings"] == expected_drawings, f"expected {expected_drawings} body drawings, found {result['body_drawings']}"),
                (result["captions"] == expected_drawings, f"expected {expected_drawings} drawing captions, found {result['captions']}"),
            ]
        )
    if require_drawings:
        checks.append((result["first_figure_count"] == 1, "first figure is missing from bibliography"))
    for passed, message in checks:
        if not passed:
            result["errors"].append(message)
    result["ok"] = not result["errors"]
    return result


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("docx")
    parser.add_argument("--expected-claims", type=int)
    parser.add_argument("--expected-drawings", type=int)
    parser.add_argument("--require-drawings", action="store_true")
    parser.add_argument("--report")
    args = parser.parse_args(argv)
    result = inspect(args.docx, args.expected_claims, args.expected_drawings, args.require_drawings)
    output = json.dumps(result, ensure_ascii=False, indent=2)
    if args.report:
        Path(args.report).write_text(output, encoding="utf-8")
    print(output)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
