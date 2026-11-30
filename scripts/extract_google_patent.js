const fs = require("fs");
const path = require("path");

const input = process.argv[2];
const outJson = process.argv[3];
const outTxt = process.argv[4];
const outBibJson = process.argv[5] || "";

if (!input || !outJson || !outTxt) {
  console.error("Usage: node extract_google_patent.js input.html output.json output.txt [bib_draft.json]");
  process.exit(1);
}
const html = fs.readFileSync(input, "utf8");

function decode(s) {
  return String(s || "")
    .replace(/&#(\d+);/g, (_, n) => String.fromCodePoint(Number(n)))
    .replace(/&#x([0-9a-fA-F]+);/g, (_, n) => String.fromCodePoint(parseInt(n, 16)))
    .replace(/&nbsp;/g, " ")
    .replace(/&amp;/g, "&")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'");
}

function text(s) {
  return decode(s)
    .replace(/<script[\s\S]*?<\/script>/gi, " ")
    .replace(/<style[\s\S]*?<\/style>/gi, " ")
    .replace(/<[^>]+>/g, " ")
    .replace(/\s+/g, " ")
    .trim();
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

function extractBalancedDivs(fragment, classToken) {
  const results = [];
  const tagRe = /<\/?div\b[^>]*>/gi;
  const classRe = new RegExp(`\\bclass=["'][^"']*\\b${classToken}\\b[^"']*["']`, "i");
  let match;
  let captureStart = -1;
  let contentStart = -1;
  let depth = 0;

  while ((match = tagRe.exec(fragment)) !== null) {
    const tag = match[0];
    const isClose = tag.startsWith("</");
    const isSelfClosing = /\/>$/.test(tag);

    if (captureStart < 0) {
      if (!isClose && !isSelfClosing && classRe.test(tag)) {
        captureStart = match.index;
        contentStart = tagRe.lastIndex;
        depth = 1;
      }
    } else if (!isClose && !isSelfClosing) {
      depth += 1;
    } else if (isClose) {
      depth -= 1;
      if (depth === 0) {
        results.push({
          openTag: fragment.slice(captureStart, contentStart),
          innerHtml: fragment.slice(contentStart, match.index),
          index: captureStart,
        });
        captureStart = -1;
        contentStart = -1;
      }
    }
  }
  return results;
}

function extractTitle() {
  const item = html.match(/<span[^>]*itemprop=["']title["'][^>]*>([\s\S]*?)<\/span>/i);
  if (item) return text(item[1]);
  const dc = html.match(/<meta[^>]*name=["']DC\.title["'][^>]*>/i);
  if (dc) return attr(dc[0], "content");
  const tag = html.match(/<title[^>]*>([\s\S]*?)<\/title>/i);
  return tag ? text(tag[1]).replace(/\s*-\s*Google Patents\s*$/i, "") : "";
}

function extractPubNumber() {
  const pub = html.match(/<dd[^>]*itemprop=["']publicationNumber["'][^>]*>([\s\S]*?)<\/dd>/i);
  if (pub) return text(pub[1]);
  const meta = html.match(/<meta[^>]*name=["']citation_patent_number["'][^>]*>/i);
  return meta ? attr(meta[0], "content") : "";
}

const rows = [];
function addRow(prefix, type, source, num = "") {
  source = String(source || "").replace(/\s+/g, " ").trim();
  if (!source) return;
  if (num && !source.startsWith(`[${num}]`)) source = `[${num}] ${source}`;
  const countOfType = rows.filter((r) => r.id.startsWith(prefix)).length + 1;
  rows.push({ id: `${prefix}${String(countOfType).padStart(4, "0")}`, type, source });
}

const extractedTitle = extractTitle();
const abstractSection = between(/<section[^>]*itemprop=["']abstract["']/i, /<section[^>]*itemprop=["']description["']/i);
const abstractDivs = extractBalancedDivs(abstractSection, "abstract");
const extractedAbstract = abstractDivs.length ? text(abstractDivs[0].innerHtml) : text(abstractSection.replace(/^Abstract\s*/i, ""));

const claimsSection = between(/<section[^>]*itemprop=["']claims["']/i, /<section[^>]*itemprop=["']application["']/i);
let claimDivs = extractBalancedDivs(claimsSection, "claim");
if (claimDivs.length) {
  // Filter out wrapper containers if they merely wrap inner .claim elements, keeping actual numbered claim blocks
  const leafOrTopClaims = claimDivs.filter((item) => /\bnum=["']\d+["']/i.test(item.openTag) || !/<div[^>]*\bclass=["'][^"']*\bclaim\b/i.test(item.innerHtml));
  const selected = leafOrTopClaims.length ? leafOrTopClaims : claimDivs;
  for (const c of selected) addRow("c", "claim", text(c.innerHtml));
} else {
  const claimTextDivs = extractBalancedDivs(claimsSection, "claim-text");
  if (claimTextDivs.length) {
    for (const c of claimTextDivs) addRow("c", "claim", text(c.innerHtml));
  } else {
    const claimText = text(claimsSection).replace(/^Claims\s*(?:\(\s*\d+\s*\))?\s*/i, "");
    const starts = Array.from(claimText.matchAll(/(?:^|\s)(\d+)\s*[.．、]\s+/g));
    for (let i = 0; i < starts.length; i++) {
      const start = starts[i].index + (starts[i][0].startsWith(" ") ? 1 : 0);
      const end = i + 1 < starts.length ? starts[i + 1].index : claimText.length;
      addRow("c", "claim", claimText.slice(start, end).trim());
    }
  }
}

const description = between(/<section[^>]*itemprop=["']description["']/i, /<section[^>]*itemprop=["']claims["']/i);
const tokens = [];
for (const m of description.matchAll(/<heading[^>]*>([\s\S]*?)<\/heading>/gi)) {
  tokens.push({ index: m.index, type: "heading", source: text(m[1]), num: "" });
}
for (const d of extractBalancedDivs(description, "description-line")) {
  tokens.push({ index: d.index, type: "description", source: text(d.innerHtml), num: attr(d.openTag, "num") });
}
tokens.sort((a, b) => a.index - b.index);
for (const token of tokens) {
  addRow(token.type === "heading" ? "h" : "d", token.type, token.source, token.num && token.num !== "0000" ? token.num : "");
}

fs.mkdirSync(path.dirname(path.resolve(outJson)), { recursive: true });
fs.mkdirSync(path.dirname(path.resolve(outTxt)), { recursive: true });
fs.writeFileSync(outJson, `${JSON.stringify({ rows }, null, 2)}\n`, "utf8");
fs.writeFileSync(outTxt, rows.map((row) => `[${row.id}] ${row.source}`).join("\n\n"), "utf8");

const targetBibPath = outBibJson || `${outJson.replace(/\.json$/i, "")}.bib_draft.json`;
const claimCount = rows.filter((r) => r.type === "claim").length;
const bibDraft = {
  _note: "Draft extracted from HTML; translate title/abstract to Chinese and verify against official PDF before building.",
  source_title: extractedTitle,
  source_abstract: extractedAbstract,
  fields: {
    名称: "/",
    公开号: extractPubNumber() || "/",
    公开日: "/",
    申请号: "/",
    申请日: "/",
    优先权: "/",
    法律状态: "/",
    "申请人/专利权人": "/",
    发明人: "/",
    权利要求数: claimCount > 0 ? String(claimCount) : "/",
    独权数: "/",
    摘要: "/",
  },
};
fs.writeFileSync(targetBibPath, `${JSON.stringify(bibDraft, null, 2)}\n`, "utf8");
console.log(`Extracted ${rows.length} rows (${claimCount} claims); bibliography draft saved to ${targetBibPath}`);
