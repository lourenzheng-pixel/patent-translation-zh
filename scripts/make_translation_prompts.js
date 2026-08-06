const fs = require("fs");
const path = require("path");

const paragraphsPath = process.argv[2];
const outDir = process.argv[3];
const glossaryPath = process.argv[4] || "";
if (!paragraphsPath || !outDir) {
  console.error("Usage: node make_translation_prompts.js paragraphs.json output_dir [glossary.md]");
  process.exit(1);
}
const payload = JSON.parse(fs.readFileSync(paragraphsPath, "utf8"));
const rows = Array.isArray(payload) ? payload : payload.rows || [];
const normalized = rows.map((row) => ({ id: row.id, source: row.source || row.en || "" }));
fs.mkdirSync(outDir, { recursive: true });
const glossary = glossaryPath && fs.existsSync(glossaryPath) ? fs.readFileSync(glossaryPath, "utf8") : "";

const termsPrompt = `Build a concise source-Chinese terminology glossary for the supplied patent paragraphs.
Return a Markdown table only: Source term | Chinese.
Preserve claim numbers, paragraph numbers, figure labels, reference numerals, formulas, variables, and units.
Do not override supplied fixed terms without explicit instruction.

Patent text:
${normalized.map((row) => `[${row.id}] ${row.source}`).join("\n\n")}`;
fs.writeFileSync(path.join(outDir, "terms_prompt.txt"), termsPrompt, "utf8");

const chunkSize = 22;
let chunkIndex = 0;
for (let index = 0; index < normalized.length; index += chunkSize) {
  chunkIndex += 1;
  const chunk = normalized.slice(index, index + chunkSize);
  const prompt = `Translate every supplied patent paragraph into Chinese.
Return JSON only: [{"id":"p0001","zh":"..."}].
Preserve every id, paragraph and claim number, dependency, FIG. label, reference numeral, formula, variable, unit, and limiting expression.
Do not merge, split, summarize, omit, soften, broaden, narrow, or add content.
Use the glossary consistently.

Glossary:
${glossary || "(No case-specific glossary supplied.)"}

Paragraphs:
${chunk.map((row) => `[${row.id}] ${row.source}`).join("\n\n")}`;
  fs.writeFileSync(path.join(outDir, `translate_${String(chunkIndex).padStart(2, "0")}.txt`), prompt, "utf8");
}
console.log(`Wrote 1 terminology prompt and ${chunkIndex} translation prompts`);
