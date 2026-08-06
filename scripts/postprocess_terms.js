const fs = require("fs");

const input = process.argv[2] || "work/translations_merged.json";
const output = process.argv[3] || "work/translations_final.json";
const rows = JSON.parse(fs.readFileSync(input, "utf8"));

function normalizeZh(s) {
  return String(s || "")
    .replace(/单位轮/g, "个位轮")
    .replace(/单位数字/g, "个位数字")
    .replace(/梭式锁/g, "穿梭锁")
    .replace(/梭形锁/g, "穿梭锁")
    .replace(/穿梭锁定件/g, "穿梭锁")
    .replace(/梭锁/g, "穿梭锁")
    .replace(/里程表机构/g, "里程计式计数器机构")
    .replace(/里程计机构/g, "里程计式计数器机构")
    .replace(/计程器机构/g, "里程计式计数器机构")
    .replace(/里程表/g, "里程计式计数器")
    .replace(/里程计(?!式)/g, "里程计式计数器")
    .replace(/药物/g, "药剂")
    .replace(/周缘齿/g, "周边齿")
    .replace(/端表面/g, "端面")
    .replace(/旋转地锁定/g, "旋转锁定")
    .replace(/可旋转地锁定/g, "旋转锁定")
    .replace(/可选择地接合/g, "可选择性地接合")
    .replace(/选择性地接合/g, "可选择性地接合")
    .replace(/轴向可移动/g, "可轴向移动")
    .replace(/可轴向移动的/g, "可轴向移动的")
    .replace(/针座单元/g, "针毂单元");
}

for (const row of rows) row.zh = normalizeZh(row.zh);
fs.writeFileSync(output, JSON.stringify(rows, null, 2), "utf8");
console.log(`Wrote ${output}`);
