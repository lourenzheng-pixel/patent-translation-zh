#!/usr/bin/env python3
"""Render and crop patent drawing pages according to a reviewable JSON specification.

Uses pypdfium2 natively when available (zero external binary dependency on Windows),
with optional fallback to pdftoppm when --pdftoppm is supplied or pypdfium2 is absent.
"""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image

try:
    import pypdfium2 as pdfium  # type: ignore
except ImportError:
    pdfium = None


def resolve_pdftoppm(explicit):
    if explicit:
        path = Path(explicit)
        if path.is_file():
            return str(path)
        raise FileNotFoundError(f"Explicit pdftoppm binary not found: {explicit}")
    return shutil.which("pdftoppm") or ""


def crop_image(image, bbox):
    if not bbox:
        return image
    if len(bbox) != 4:
        raise ValueError("bbox must have four values")
    width, height = image.size
    if all(0 <= value <= 1 for value in bbox):
        box = tuple(round(value * dimension) for value, dimension in zip(bbox, (width, height, width, height)))
    else:
        box = tuple(round(value) for value in bbox)
    return image.crop(box)


def render_page_pypdfium(pdf_doc, page_number: int, dpi: int) -> Image.Image:
    if page_number < 1 or page_number > len(pdf_doc):
        raise ValueError(f"Page {page_number} out of range (1..{len(pdf_doc)})")
    page = pdf_doc[page_number - 1]
    bitmap = page.render(scale=dpi / 72.0)
    return bitmap.to_pil().convert("RGB")


def render_page_pdftoppm(pdftoppm: str, pdf: Path, page_number: int, dpi: int, output_dir: Path) -> Image.Image:
    prefix = output_dir / f"_tmp_page_{page_number:04d}"
    command = [
        pdftoppm,
        "-f",
        str(page_number),
        "-l",
        str(page_number),
        "-r",
        str(dpi),
        "-png",
        "-singlefile",
        str(pdf),
        str(prefix),
    ]
    completed = subprocess.run(command, capture_output=True, text=True, errors="replace")
    if completed.returncode != 0:
        raise RuntimeError(completed.stderr or completed.stdout or f"pdftoppm failed for page {page_number}")
    rendered = prefix.with_suffix(".png")
    try:
        with Image.open(rendered) as source:
            return source.convert("RGB")
    finally:
        rendered.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", required=True)
    parser.add_argument("--spec", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--result", required=True)
    parser.add_argument("--pdftoppm", default="")
    parser.add_argument("--dpi", type=int, default=300)
    args = parser.parse_args(argv)

    pdf = Path(args.pdf).resolve()
    if not pdf.is_file():
        raise FileNotFoundError(f"PDF file not found: {pdf}")

    pdftoppm = resolve_pdftoppm(args.pdftoppm)
    use_pypdfium = (not args.pdftoppm) and (pdfium is not None)
    if not use_pypdfium and not pdftoppm:
        raise RuntimeError(
            "Neither pypdfium2 nor pdftoppm is available. Install pypdfium2 in Python or pass --pdftoppm."
        )

    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    entries = spec.get("drawings", spec)
    output_dir = Path(args.output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    pdf_doc = pdfium.PdfDocument(str(pdf)) if use_pypdfium else None
    result = []
    try:
        for index, entry in enumerate(entries, start=1):
            page = int(entry["page"])
            if use_pypdfium:
                raw_image = render_page_pypdfium(pdf_doc, page, args.dpi)
            else:
                raw_image = render_page_pdftoppm(pdftoppm, pdf, page, args.dpi, output_dir)
            figure = crop_image(raw_image, entry.get("bbox"))
            output = output_dir / f"figure_{index:03d}.png"
            figure.save(output)
            result.append(
                {
                    "path": str(output),
                    "caption": entry.get("caption", f"图 {index}"),
                    "source_page": page,
                    "renderer": "pypdfium2" if use_pypdfium else "pdftoppm",
                }
            )
    finally:
        if pdf_doc is not None and hasattr(pdf_doc, "close"):
            pdf_doc.close()

    result_path = Path(args.result).resolve()
    result_path.parent.mkdir(parents=True, exist_ok=True)
    result_path.write_text(json.dumps({"drawings": result}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(result_path)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1)
