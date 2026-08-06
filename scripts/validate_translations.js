const fs = require("fs");

const paragraphsPath = process.argv[2];
const translationsDir = process.argv[3];
const outputPath = process.argv[4];
if (!paragraphsPath || !translationsDir || !outputPath) {
  console.error("Usage: node validate_translations.js paragraphs.json translations_dir output.json");
  process.exit(1);
}
const payload = JSON.parse(fs.readFileSync(paragraphsPath, "utf8"));
const paragraphs = Array.isArray(payload) ? payload : payload.rows || [];

function extractJson(raw) {
  let value = raw.replace(/^\uFEFF/, "").trim();
  const fence = value.match(/```(?:json)?\s*([\s\S]*?)```/i);
  if (fence) value = fence[1].trim();
  const start = value.indexOf("[");
  const end = value.lastIndexOf("]");
  if (start >= 0 && end > start) value = value.slice(start, end + 1);
  return JSON.parse(value);
}

const byId = new Map();
const errors = [];
for (const file of fs.readdirSync(translationsDir).filter((name) => name.endsWith(".json")).sort()) {
  try {
    const rows = extractJson(fs.readFileSync(`${translationsDir}/${file}`, "utf8"));
    for (const row of rows) if (row && row.id && row.zh) byId.set(String(row.id), String(row.zh).trim());
  } catch (error) {
    errors.push(`${file}: ${error.message}`);
  }
}
const missing = paragraphs.map((row) => String(row.id)).filter((id) => !byId.has(id));
const result = {
  source_language: payload.source_language || "",
  rows: paragraphs.map((row) => ({ ...row, source: row.source || row.en || "", zh: byId.get(String(row.id)) || row.zh || "" })),
};
fs.writeFileSync(outputPath, JSON.stringify(result, null, 2), "utf8");
if (errors.length) console.error(errors.join("\n"));
if (missing.length) console.error(`Missing translations: ${missing.join(", ")}`);
if (errors.length || missing.length) process.exitCode = 2;
