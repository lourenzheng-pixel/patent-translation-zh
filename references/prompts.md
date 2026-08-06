# Model-Neutral Prompt Patterns

Use only after the external-service gate in `SKILL.md` has been satisfied. Never include API keys in prompts or saved artifacts.

## Terminology

Return a Markdown table with `Source term | Chinese`. Treat `references/patent_terms_zh.yml` as fixed defaults. Add case-specific terms without silently overriding fixed terms.

## Translation

```text
Translate every supplied patent paragraph into Chinese.
Return JSON only: [{"id":"p0001","zh":"..."}].
Preserve every id, paragraph and claim number, dependency, FIG. label, reference numeral, formula, variable, unit, and limiting expression.
Do not merge, split, summarize, omit, soften, broaden, narrow, or add content.
Use the supplied glossary consistently.
```

For Traditional Chinese source text, request Simplified Chinese transcription while preserving patent syntax and technical terms. Do not paraphrase.

## Retry

If a chunk fails or returns invalid JSON, retry only that chunk with the same ids. Cache every accepted chunk and resume from the cache.

## Provider Record

Record the provider/model, input content type, whether the source was public, fields sent, and human review status in `_过程文件/vN/manifest_vN.json`. Keep this record out of the delivery DOCX.
