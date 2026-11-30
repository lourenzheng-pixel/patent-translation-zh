---
name: patent-translation-zh
description: Use when translating foreign-language or Traditional Chinese patent publications into Chinese, converting scanned Taiwan patent evidence to Simplified Chinese, or producing template-based patent translation DOCX deliverables with bibliographic data, claims, descriptions, and drawings.
---

# Patent Translation ZH

Produce evidence-ready patent translations without changing claim scope or leaking internal process notes.

## Defaults

- Use `auto` output mode: `zh-*` sources produce Simplified Chinese only; all other sources produce source paragraph followed by Chinese paragraph.
- Use `assets/foreign_patent_translation_template.docx`. Preserve its four sections in this order: 著录项目, 权利要求书, 说明书, 说明书附图.
- Include the first figure in `首图` and all available drawings in the drawings section, each followed by centered bold `[图 N]`.
- Use Times New Roman for non-Chinese text and 宋体 for Chinese text. Preserve the template's A4 geometry, headers, footers, and PAGE fields.
- Keep missing bibliographic values as `/`. Do not guess.

## Workflow

1. Identify the publication and source language. Prefer structured public text for metadata and clean paragraphs; use the local PDF/OCR when structured text is missing, noisy, or incomplete.
2. Split claims and description into stable ids. Preserve claim numbers, paragraph numbers, figure numbers, reference numerals, formulas, units, dependencies, and limiting language. Do not summarize, merge, split, omit, or add content.
3. Use `references/patent_terms_zh.yml` and add a case-specific glossary when needed. Read `references/prompts.md` before using any external model.
4. Prepare translation, bibliography, and drawing JSON according to `references/input_schema.md`.
5. Build through `scripts/translate_patent.ps1`, passing the bundled Python path from workspace dependencies. The script must create the next `_vN` output and place inputs, manifests, and verification records in `_过程文件/vN`.
6. Render the final DOCX with the documents skill and inspect every page. If rendering is unavailable, record the reason and rely on `scripts/verify_output.py`; never start an unbounded Word COM process.

## Bibliographic Rules

Use exactly 13 rows: 名称, 公开号, 公开日, 申请号, 申请日, 优先权, 法律状态, 申请人/专利权人, 发明人, 权利要求数, 独权数, 摘要, 首图.

- Fill legal status only from a user override or verified reliable source; do not infer it solely from patent term.
- Use Chinese names for applicants and inventors when reliable. Remove database annotations from delivery text.
- Keep source URLs, OCR notes, provider names, and `译文底稿` only in the process manifest.

## External Models

Treat model providers as interchangeable. Use an external model only when the material is public or the user authorized transmission. Keep client-sensitive facts, unpublished technology, and legal conclusions local. Record provider, input type, scope, and human review status in the manifest. Prefer the user's configured DeepSeek model for suitable public-text work; never store API keys in scripts, reports, or deliverables.

## Validation

Require: one 13x2 table, four ordered section headers, PAGE fields, source claim count, drawing/caption parity, first figure when drawings exist, no replacement characters, placeholders, database annotations, or internal process text. Treat any mismatch as a failed build.


## Publication checks and parallel deliverables

- Compare the designated PDF's complete claim wording and dependency tree with any database/export text before using the latter. Do not silently reinstate canceled claims, renumber claim 1, or substitute a family member's text. Preserve the original claim numbers and identify missing or layout-uncertain passages in the review record.
- If an editable Word version and a Markdown translation are both requested, derive them from the same reviewed alignment; compare claim numbers, dependency references, translation text and drawing labels across outputs, as applicable. Distinguish Word structure checks from native editor pagination checks; successful PDF or extracted-text inspection does not establish Word pagination.
