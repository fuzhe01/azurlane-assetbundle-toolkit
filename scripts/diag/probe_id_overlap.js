const fs = require('fs');
const src = JSON.parse(fs.readFileSync('inputs/azdata/ship_l2d.json', 'utf8'));
const srows = Array.isArray(src) ? src : Object.values(src);

// 199032 与 199041 的 id 是否冲突（同一个 id 出现两次）
const idToRows = {};
for (const r of srows) {
  if (!r || r.id == null) continue;
  (idToRows[r.id] = idToRows[r.id] || []).push(r);
}

console.log('=== id 重复情况（同一 id 对应多行）===');
let dupIds = 0, dupRows = 0;
for (const id of Object.keys(idToRows)) {
  if (idToRows[id].length > 1) {
    dupIds++;
    dupRows += idToRows[id].length;
    if (dupIds <= 5) {
      const skins = idToRows[id].map(r => r.ship_skin_id + '/' + r.draw_able_name);
      console.log('  id=' + id + ' → ' + skins.join('  |  '));
    }
  }
}
console.log('重复 id 数: ' + dupIds + '  涉及行数: ' + dupRows);

console.log();
console.log('=== 199041 那 52 行的 id 是否与 199032 的 id 重叠 ===');
const idsA = new Set((srows.filter(r => String(r.ship_skin_id) === '199041')).map(r => r.id));
const idsB = new Set((srows.filter(r => String(r.ship_skin_id) === '199032')).map(r => r.id));
const inter = [...idsA].filter(x => idsB.has(x));
console.log('  199041 的 id 数: ' + idsA.size);
console.log('  199032 的 id 数: ' + idsB.size);
console.log('  交集: ' + inter.length + (inter.length ? '  ⇒ 同一批 id 被两个 ship_skin_id 共用' : ''));
if (inter.length) console.log('  交集样例: ' + inter.slice(0, 6).join(', '));

console.log();
console.log('=== 结论 ===');
if (inter.length === 0) {
  console.log('199041 与 199032 的 id **不重叠** ⇒ 199041 的行借用了 199032 的编号段，但 id 本身唯一。');
  console.log('⇒ 真源里 ship_skin_id 与 id 前 6 位不是严格对应关系（id 可跨段）。');
  console.log('⇒ 「跨皮肤混入」是我的检测脚本用「众数推断 skin_id」造成的**误判**。');
} else {
  console.log('同一 id 被两个 skin 共用 ⇒ 需要进一步区分。');
}