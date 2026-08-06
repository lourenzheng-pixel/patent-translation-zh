# Patent Translation Input Contract

## Translation JSON

```json
{
  "source_language": "zh-Hant",
  "rows": [
    {"id": "c0001", "type": "claim", "source": "1. 一種裝置。", "zh": "1. 一种装置。"},
    {"id": "h0001", "type": "heading", "source": "<創作背景>", "zh": "<创作背景>"},
    {"id": "d0001", "type": "description", "source": "原文。", "zh": "译文。"}
  ]
}
```

Allowed row types are `claim`, `description`, and `heading`. Keep one stable id per source paragraph. Do not merge, split, summarize, omit, or add limitations.

## Bibliography JSON

```json
{
  "fields": {
    "名称": "测试专利",
    "公开号": "TW123B",
    "公开日": "2001年4月21日",
    "申请号": "TW123A",
    "申请日": "1997年7月15日",
    "优先权": "1997年7月9日",
    "法律状态": "/",
    "申请人/专利权人": "申请人",
    "发明人": "发明人",
    "权利要求数": "1",
    "独权数": "1",
    "摘要": "摘要译文。"
  },
  "bibliographic_overrides": {},
  "user_supplied_fields": [],
  "provenance": {
    "法律状态": {"verified": true, "source": "official registry", "checked_at": "2026-07-13"}
  }
}
```

`bibliographic_overrides` wins over `fields`. Missing values become `/`. A non-slash legal status is accepted only when `法律状态` is in `user_supplied_fields` or its provenance has `verified: true`.

## Drawings JSON

```json
{
  "drawings": [
    {"path": "C:/work/figure_001.png", "caption": "图 1"}
  ]
}
```

The first drawing is also placed in the bibliographic `首图` cell. Every drawing is inserted in the drawings section with a centered bold `[图 N]` caption. Use `scripts/extract_pdf_drawings.py` for reviewed PDF page/crop specifications.

## Output Modes

- `auto`: `zh-*` sources produce `zh_only`; other sources produce `bilingual`.
- `zh_only`: insert only each row's `zh` value.
- `bilingual`: insert `source`, then `zh`, for every row.
