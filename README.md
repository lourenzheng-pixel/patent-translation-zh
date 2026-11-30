# patent-translation-zh

外文及繁体中文（含台湾地区）专利文献标准中文证据译文构建技能（兼容 Google Antigravity 技能体系），支持四节十三行模板填充、首图与全附图原生裁切嵌入，以及确定性 OOXML 结构门禁校验。

## 核心脚本

- `scripts/translate_patent.ps1`：一键版本递增构建（`_v1.docx`）+ `_过程文件\vN` 隔离 + 结构门禁核验
- `scripts/build_patent_translation.py`：基于标准模板填充著录项目表、权利要求书、说明书与附图（兼容西文 Times New Roman 与中日韩宋体回退）
- `scripts/extract_pdf_drawings.py`：优先使用 `pypdfium2` 原生 300 DPI 渲染并按 `bbox` 裁切专利附图（支持 `pdftoppm` 备选）
- `scripts/verify_output.py`：确定性校验 13×2 著录表、四节页眉、PAGE 域、多格式权项计数（含 `.`、`、`、`【請求項N】`、`1-3. Canceled`）及子图题注（如 `[图 1A]`）
- `scripts/extract_google_patent.js` / `make_translation_prompts.js` / `validate_translations.js` / `postprocess_terms.js`：HTML 嵌套标签安全提取与本案术语表后处理工具链

## 本地自检

```powershell
python -m unittest discover -s tests -v
```
