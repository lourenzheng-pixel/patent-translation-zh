# Model-Neutral Prompt Patterns

Use **only** after the user has explicitly authorized external-model usage for the current task in accordance with `SKILL.md`. Never include API keys, client identities, or litigation notes in prompts or saved artifacts.

## Terminology

Return a Markdown table with `Source term | Chinese`. Treat `references/patent_terms_zh.yml` as universal patent-drafting defaults, and build a case-specific glossary for technical components and reference numerals of the patent at hand.

## Translation

```text
Translate every supplied patent paragraph into Simplified Chinese.
Return JSON only: [{"id":"c0001","zh":"..."}].
Preserve every id, paragraph and claim number, dependency, FIG. label, reference numeral, formula, variable, unit, and limiting expression.
Do not merge, split, summarize, omit, soften, broaden, narrow, or add content.
Use the supplied glossary consistently.
```

For Traditional Chinese source text (e.g., Taiwan patent publications), request faithful Simplified Chinese conversion while preserving exact patent claim syntax, dependencies, and technical terms without paraphrasing.

## Helper Scripts

- `node scripts/extract_google_patent.js input.html rows.json rows.txt bib_draft.json`: extract balanced claim/description/heading paragraphs and a bibliography draft from saved HTML (must still be verified word-for-word against the official PDF).
- `node scripts/make_translation_prompts.js rows.json prompts_dir [glossary.md]`: split rows into 22-paragraph prompt chunks when external batching is authorized.
- `node scripts/validate_translations.js rows.json chunks_dir translations_merged.json`: merge and verify chunk ID completeness.
- `node scripts/postprocess_terms.js translations_merged.json translations_final.json [case_replacements.json]`: apply deterministic case-specific term replacements without mutating unrelated patents.

## Provider Record

Record the provider/model, authorization basis, input content type, whether the source was public, fields sent, and human review status in `_过程文件/vN/manifest_vN.json`. Keep this record out of the delivery DOCX.
