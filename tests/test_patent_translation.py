from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw


SKILL_ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = SKILL_ROOT / "assets" / "foreign_patent_translation_template.docx"
BUILDER = SKILL_ROOT / "scripts" / "build_patent_translation.py"
VERIFIER = SKILL_ROOT / "scripts" / "verify_output.py"
DRAWING_EXTRACTOR = SKILL_ROOT / "scripts" / "extract_pdf_drawings.py"
EXTRACT_GP_JS = SKILL_ROOT / "scripts" / "extract_google_patent.js"
POSTPROCESS_JS = SKILL_ROOT / "scripts" / "postprocess_terms.js"


class PatentTranslationPipelineTests(unittest.TestCase):
    def test_alphanumeric_figure_captions_and_taiwan_and_canceled_claims_pass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fig1a = root / "fig1a.png"
            fig1b = root / "fig1b.png"
            for p, label in ((fig1a, "1A"), (fig1b, "1B")):
                img = Image.new("RGB", (240, 180), "white")
                draw = ImageDraw.Draw(img)
                draw.rectangle((10, 10, 230, 170), outline="black", width=2)
                draw.text((100, 80), label, fill="black")
                img.save(p)

            translations = {
                "source_language": "zh-Hant",
                "rows": [
                    {"id": "c0001", "type": "claim", "source": "1-2. (刪除)", "zh": "1-2. （删除）"},
                    {"id": "c0003", "type": "claim", "source": "3、一種光學組件。", "zh": "3、一种光学组件。"},
                    {"id": "c0004", "type": "claim", "source": "【請求項4】如請求項3所述之光學組件。", "zh": "【权利要求4】如权利要求3所述的光学组件。"},
                    {"id": "h0001", "type": "heading", "source": "【發明內容】", "zh": "【发明内容】"},
                    {"id": "d0001", "type": "description", "source": "[0001] 參見圖1A與圖1B。", "zh": "[0001] 参见图1A与图1B。"},
                ],
            }
            bibliography = {
                "fields": {
                    "名称": "光学组件",
                    "公开号": "TW202500001A",
                    "权利要求数": "99",
                    "独权数": "1",
                    "摘要": "一种光学组件摘要。",
                },
                "bibliographic_overrides": {
                    "权利要求数": "4",
                },
            }
            drawings = {
                "drawings": [
                    {"path": str(fig1a), "caption": "图 1A"},
                    {"path": str(fig1b), "caption": "图 1B"},
                ]
            }

            trans_path = root / "translations.json"
            bib_path = root / "bib.json"
            draw_path = root / "drawings.json"
            out_docx = root / "output_v1.docx"
            report_json = root / "verify_report.json"

            trans_path.write_text(json.dumps(translations, ensure_ascii=False), encoding="utf-8")
            bib_path.write_text(json.dumps(bibliography, ensure_ascii=False), encoding="utf-8")
            draw_path.write_text(json.dumps(drawings, ensure_ascii=False), encoding="utf-8")

            build_proc = subprocess.run(
                [
                    sys.executable,
                    str(BUILDER),
                    "--template",
                    str(TEMPLATE),
                    "--translations",
                    str(trans_path),
                    "--bibliography",
                    str(bib_path),
                    "--drawings",
                    str(draw_path),
                    "--output",
                    str(out_docx),
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(build_proc.returncode, 0, msg=build_proc.stderr)

            verify_proc = subprocess.run(
                [
                    sys.executable,
                    str(VERIFIER),
                    str(out_docx),
                    "--expected-claims",
                    "4",
                    "--expected-drawings",
                    "2",
                    "--require-drawings",
                    "--report",
                    str(report_json),
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(verify_proc.returncode, 0, msg=verify_proc.stdout + "\n" + verify_proc.stderr)
            report = json.loads(report_json.read_text(encoding="utf-8"))
            self.assertTrue(report["ok"])
            self.assertEqual(report["claims"], 4)
            self.assertEqual(report["captions"], 2)

    def test_postprocess_terms_handles_object_payload_and_case_rules(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            in_json = root / "merged.json"
            rules_json = root / "rules.json"
            out_json = root / "final.json"

            in_json.write_text(
                json.dumps(
                    {
                        "source_language": "en",
                        "rows": [
                            {"id": "c0001", "type": "claim", "source": "1. A cartridge for a printer.", "zh": "1. 一种用于打印机的药物墨盒组件。"}
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            rules_json.write_text(
                json.dumps({"药物墨盒组件": "墨盒组件"}, ensure_ascii=False),
                encoding="utf-8",
            )

            proc = subprocess.run(
                ["node", str(POSTPROCESS_JS), str(in_json), str(out_json), str(rules_json)],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            parsed = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(parsed["source_language"], "en")
            self.assertEqual(parsed["rows"][0]["zh"], "1. 一种用于打印机的墨盒组件。")

    def test_extract_google_patent_preserves_nested_claim_divs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            html_path = root / "patent.html"
            out_json = root / "rows.json"
            out_txt = root / "rows.txt"
            out_bib = root / "bib.json"

            html_path.write_text(
                """
                <html><head><meta name="DC.title" content="Optical Connector Assembly"></head>
                <body>
                  <section itemprop="abstract"><div class="abstract">An optical assembly abstract.</div></section>
                  <section itemprop="description">
                    <heading>BACKGROUND</heading>
                    <div class="description-line" num="0001">First paragraph.</div>
                  </section>
                  <section itemprop="claims">
                    <div class="claim" num="1">
                      <div class="claim-text">1. An apparatus comprising:
                        <div class="claim-text">a housing; and</div>
                        <div class="claim-text">a lens coupled to the housing.</div>
                      </div>
                    </div>
                  </section>
                  <section itemprop="application"></section>
                </body></html>
                """,
                encoding="utf-8",
            )

            proc = subprocess.run(
                ["node", str(EXTRACT_GP_JS), str(html_path), str(out_json), str(out_txt), str(out_bib)],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            payload = json.loads(out_json.read_text(encoding="utf-8"))
            rows = payload["rows"]
            claims = [r for r in rows if r["type"] == "claim"]
            self.assertEqual(len(claims), 1)
            self.assertIn("a lens coupled to the housing.", claims[0]["source"])
            self.assertTrue(all(r["type"] in {"claim", "description", "heading"} for r in rows))
            bib = json.loads(out_bib.read_text(encoding="utf-8"))
            self.assertEqual(bib["source_title"], "Optical Connector Assembly")

    def test_extract_pdf_drawings_via_pypdfium2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdf_path = root / "sample.pdf"
            img = Image.new("RGB", (400, 400), "white")
            draw = ImageDraw.Draw(img)
            draw.ellipse((50, 50, 350, 350), outline="black", width=4)
            img.save(pdf_path, "PDF", resolution=100.0)

            spec_path = root / "spec.json"
            spec_path.write_text(
                json.dumps({"drawings": [{"page": 1, "bbox": [0.1, 0.1, 0.9, 0.9], "caption": "图 1A"}]}),
                encoding="utf-8",
            )
            result_json = root / "result.json"
            out_dir = root / "figs"

            proc = subprocess.run(
                [
                    sys.executable,
                    str(DRAWING_EXTRACTOR),
                    "--pdf",
                    str(pdf_path),
                    "--spec",
                    str(spec_path),
                    "--output-dir",
                    str(out_dir),
                    "--result",
                    str(result_json),
                    "--dpi",
                    "150",
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            result = json.loads(result_json.read_text(encoding="utf-8"))
            self.assertEqual(len(result["drawings"]), 1)
            self.assertEqual(result["drawings"][0]["renderer"], "pypdfium2")
            self.assertTrue(Path(result["drawings"][0]["path"]).is_file())


if __name__ == "__main__":
    unittest.main()
