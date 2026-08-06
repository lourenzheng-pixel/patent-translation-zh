#!/usr/bin/env python3
"""Render and crop patent drawing pages according to a reviewable JSON specification."""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image


def resolve_pdftoppm(explicit):
    if explicit:
        path = Path(explicit)
        if path.is_file():
            return str(path)
    command = shutil.which("pdftoppm")
    if command:
        return command
    raise FileNotFoundError("pdftoppm not found; pass --pdftoppm from workspace dependencies")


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


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", required=True)
    parser.add_argument("--spec", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--result", required=True)
    parser.add_argument("--pdftoppm", default="")
    parser.add_argument("--dpi", type=int, default=300)
    args = parser.parse_args(argv)
    pdftoppm = resolve_pdftoppm(args.pdftoppm)
    pdf = Path(args.pdf).resolve()
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    entries = spec.get("drawings", spec)
    output_dir = Path(args.output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    result = []
    for index, entry in enumerate(entries, start=1):
        page = int(entry["page"])
        prefix = output_dir / f"page_{page:04d}"
        command = [pdftoppm, "-f", str(page), "-l", str(page), "-r", str(args.dpi), "-png", "-singlefile", str(pdf), str(prefix)]
        completed = subprocess.run(command, capture_output=True, text=True, errors="replace")
        if completed.returncode != 0:
            raise RuntimeError(completed.stderr or completed.stdout or f"pdftoppm failed for page {page}")
        rendered = prefix.with_suffix(".png")
        with Image.open(rendered) as source:
            figure = crop_image(source.convert("RGB"), entry.get("bbox"))
            output = output_dir / f"figure_{index:03d}.png"
            figure.save(output)
        rendered.unlink(missing_ok=True)
        result.append({"path": str(output), "caption": entry.get("caption", f"图 {index}"), "source_page": page})
    Path(args.result).write_text(json.dumps({"drawings": result}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(Path(args.result).resolve())
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1)
