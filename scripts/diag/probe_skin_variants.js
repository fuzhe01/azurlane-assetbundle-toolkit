const fs = require('fs');
const src = JSON.parse(fs.readFileSync('inputs/azdata/ship_l2d.json', 'utf8'));
const srows = Array.isArray(src) ? src : Object.values(src);

// 收集真源所有 ship_skin_id，按前缀分组
const bySkin = {};
for (const r of srows) {
  if (!r || r.ship_skin_id == null) continue;
  const k = String(r.ship_skin_id);
  (bySkin[k] = bySkin[k] || []).push(r);
}

console.log('=== 可疑前缀的 skin 列表 ===');
const suspicious = ['199041', '199032', '805031', '206072', '9600031', '307083', '399052', '405032'];
for (const s of suspicious) {
  const rows = bySkin[s] || [];
  console.log('  skin=' + s.padEnd(9) + ' 行数=' + String(rows.length).padEnd(4) +
              '  draw 样例=' + JSON.stringify([...new Set(rows.map(r => r.draw_able_name))].slice(0, 6)));
}

console.log();
console.log('=== 199041 与 199032 的全部行（对比是否同一模型）===');
for (const s of ['199041', '199032']) {
  const rows = bySkin[s] || [];
  console.log('\nskin=' + s + '  (' + rows.length + ' 行)');
  for (const r of rows.slice(0, 8)) {
    const at = r.action_trigger;
    const t = at && typeof at === 'object' ? at.type : null;
    console.log('   id=' + r.id + ' draw=' + String(r.draw_able_name).padEnd(14) +
                ' type=' + t + ' param=' + JSON.stringify(r.parameter));
  }
}

console.log();
console.log('=== 806011 与 806001/806002 等相邻 skin 的存在性 ===');
const near = Object.keys(bySkin).filter(k => k.startsWith('8060')).sort();
for (const k of near) console.log('  ' + k + ': ' + bySkin[k].length + ' 行');
