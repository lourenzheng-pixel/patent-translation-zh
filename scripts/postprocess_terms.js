const fs = require("fs");
const path = require("path");

const input = process.argv[2];
const output = process.argv[3];
const rulesPath = process.argv[4] || "";

if (!input || !output) {
  console.error("Usage: node postprocess_terms.js input.json output.json [replacements.json]");
  process.exit(1);
}

const payload = JSON.parse(fs.readFileSync(input, "utf8"));
const isArrayPayload = Array.isArray(payload);
const rows = isArrayPayload ? payload : payload && Array.isArray(payload.rows) ? payload.rows : null;

if (!rows) {
  console.error("Input JSON must be an array of rows or an object containing a rows array.");
  process.exit(1);
}

function loadRules(filePath) {
  if (!filePath) return [];
  const raw = JSON.parse(fs.readFileSync(filePath, "utf8"));
  if (Array.isArray(raw)) {
    return raw
      .filter((item) => item && typeof item.from === "string" && item.from.length > 0)
      .map((item) => ({ from: item.from, to: String(item.to ?? "") }));
  }
  if (raw && typeof raw === "object") {
    const entries = raw.replacements && typeof raw.replacements === "object" ? raw.replacements : raw;
    return Object.entries(entries)
      .filter(([from]) => from.length > 0)
      .sort((a, b) => b[0].length - a[0].length)
      .map(([from, to]) => ({ from, to: String(to ?? "") }));
  }
  return [];
}

const replacementRules = loadRules(rulesPath);

function normalizeZh(value) {
  let result = String(value ?? "")
    .replace(/\uFEFF/g, "")
    .replace(/[\u200B-\u200D\u2060]/g, "")
    .trim();
  for (const rule of replacementRules) {
    result = result.split(rule.from).join(rule.to);
  }
  return result;
}

const updatedRows = rows.map((row) => ({
  ...row,
  zh: normalizeZh(row.zh),
}));

const finalPayload = isArrayPayload
  ? updatedRows
  : { ...payload, rows: updatedRows };

fs.mkdirSync(path.dirname(path.resolve(output)), { recursive: true });
fs.writeFileSync(output, `${JSON.stringify(finalPayload, null, 2)}\n`, "utf8");
console.log(`Wrote ${output} (${updatedRows.length} rows, ${replacementRules.length} case rules applied)`);
