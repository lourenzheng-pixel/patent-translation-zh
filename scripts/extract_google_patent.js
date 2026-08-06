const fs = require("fs");
const path = require("path");

const input = process.argv[2];
const outJson = process.argv[3];
const outTxt = process.argv[4];
if (!input || !outJson || !outTxt) {
  console.error("Usage: node extract_google_patent.js input.html output.json output.txt");
  process.exit(1);
}
const html = fs.readFileSync(input, "utf8");

function decode(s) {
  return String(s || "")
    .replace(/&#(\d+);/g, (_, n) => String.fromCodePoint(Number(n)))
    .replace(/&#x([0-9a-fA-F]+);/g, (_, n) => String.fromCodePoint(parseInt(n, 16)))
    .replace(/&nbsp;/g, " ").replace(/&amp;/g, "&").replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#39;/g, "'");
}
function text(s) {
  return decode(s).replace(/<script[\s\S]*?<\/script>/gi, " ").replace(/<style[\s\S]*?<\/style>/gi, " ")
    .replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
}
function attr(tag, name) {
  const m = tag.match(new RegExp(`${name}=["']([^"']*)["']`, "i"));
  return m ? decode(m[1]).trim() : "";
}
function between(startRe, endRe) {
  const start = html.search(startRe);
  if (start < 0) return "";
  const tail = html.slice(start);
  const end = tail.slice(1).search(endRe);
  return end < 0 ? tail : tail.slice(0, end + 1);
}
function title() {
  const item = html.match(/<span[^>]*itemprop=["']title["'][^>]*>([\s\S]*?)<\/span>/i);
  if (item) return text(item[1]);
  const dc = html.match(/<meta[^>]*name=["']DC\.title["'][^>]*>/i);
  if (dc) return attr(dc[0], "content");
  const tag = html.match(/<title[^>]*>([\s\S]*?)<\/title>/i);
  return tag ? text(tag[1]).replace(/\s*-\s*Google Patents\s*$/i, "") : "";
}

const rows = [];
function add(type, source, num = "") {
  source = String(source || "").replace(/\s+/g, " ").trim();
  if (!source) return;
  if (num && !source.startsWith(`[${num}]`)) source = `[${num}] ${source}`;
  rows.push({ id: `p${String(rows.length + 1).padStart(4, "0")}`, type, source });
}
add("title", title());

const abstract = between(/<section[^>]*itemprop=["']abstract["']/i, /<section[^>]*itemprop=["']description["']/i);
const abstractMatch = abstract.match(/<div[^>]*class=["'][^"']*abstract[^"']*["'][^>]*>([\s\S]*?)<\/div>/i);
if (abstractMatch) add("abstract", text(abstractMatch[1]));

const description = between(/<section[^>]*itemprop=["']description["']/i, /<section[^>]*itemprop=["']claims["']/i);
const tokens = [];
for (const m of description.matchAll(/<heading[^>]*>([\s\S]*?)<\/heading>/gi)) tokens.push({ index: m.index, type: "heading", source: text(m[1]) });
for (const m of description.matchAll(/<div([^>]*)class=["'][^"']*description-line[^"']*["']([^>]*)>([\s\S]*?)<\/div>/gi)) {
  tokens.push({ index: m.index, type: "description", source: text(m[3]), num: attr(`<div${m[1]}${m[2]}>`, "num") });
}
tokens.sort((a, b) => a.index - b.index);
for (const token of tokens) add(token.type, token.source, token.num && token.num !== "0000" ? token.num : "");

const claims = between(/<section[^>]*itemprop=["']claims["']/i, /<section[^>]*itemprop=["']application["']/i);
const nodes = Array.from(claims.matchAll(/<div[^>]*class=["'][^"']*claim-text[^"']*["'][^>]*>([\s\S]*?)<\/div>/gi));
if (nodes.length) {
  for (const m of nodes) add("claim", text(m[1]));
} else {
  const claimText = text(claims).replace(/^Claims\s*(?:\(\s*\d+\s*\))?\s*/i, "");
  const starts = Array.from(claimText.matchAll(/(?:^|\s)(\d+)\s*[.．]\s+/g));
  for (let i = 0; i < starts.length; i++) {
    const start = starts[i].index + (starts[i][0].startsWith(" ") ? 1 : 0);
    const end = i + 1 < starts.length ? starts[i + 1].index : claimText.length;
    add("claim", claimText.slice(start, end).trim());
  }
}

fs.mkdirSync(path.dirname(outJson), { recursive: true });
fs.writeFileSync(outJson, JSON.stringify(rows, null, 2), "utf8");
fs.writeFileSync(outTxt, rows.map((row) => `[${row.id}] ${row.source}`).join("\n\n"), "utf8");
console.log(`Extracted ${rows.length} rows, including ${rows.filter((row) => row.type === "claim").length} claims`);
