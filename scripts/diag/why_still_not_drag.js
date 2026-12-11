const fs = require('fs');
const src = JSON.parse(fs.readFileSync('inputs/azdata/ship_l2d.json', 'utf8'));
const srows = Array.isArray(src) ? src : Object.values(src);
const after = JSON.parse(fs.readFileSync('Output/gallery_v2/ship_l2d_map.json', 'utf8'));
const byId = {};
for (const r of srows) if (r && r.id != null) byId[r.id] = r;

// 找「有 offset 但 kind 仍非 drag」的行，打印原因
const still = {};
for (const sk of Object.keys(after)) {
  for (const r of (after[sk] || [])) {
    const s = byId[r.id];
    if (!s) continue;
    if (!(s.offset_x || s.offset_y)) continue;
    const p = s.parameter;
    if (!p || p === 'empty') continue;
    const oc = s.offset_circle;
    if (oc != null && oc !== '' && oc !== '0' && oc !== 0 && oc !== '{}' && oc !== '[]') continue;
    if (r.kind === 'drag') continue;
    const t = (r.at || {}).type;
    const k = 'type=' + t + ' kind=' + r.kind;
    (still[k] = still[k] || []).push({ sk, draw: r.draw, param: p, ox: s.offset_x, oy: s.offset_y });
  }
}

console.log('=== 重建后「有 offset 但 kind 仍非 drag」的行 ===');
let n = 0;
for (const k of Object.keys(still).sort()) {
  console.log('\n' + k + '  (' + still[k].length + ' 行)');
  for (const x of still[k].slice(0, 4)) {
    console.log('   ' + x.sk + '/' + x.draw + '  off=(' + x.ox + ',' + x.oy + ') param=' + x.param);
  }
  n += still[k].length;
}
console.log('\n合计: ' + n + ' 行');
console.log();
console.log('=== 为什么没被改成 drag ===');
console.log('若 offset_x/offset_y 有值但等于 0 之外的形式（字符串 "0"、null 等），');
console.log('我加的 `bool((_ox and _ox != 0) or (_oy and _oy != 0))` 判定可能不成立。');
console.log('逐个检查这些行的 offset 原始类型：');
for (const k of Object.keys(still).sort()) {
  const x = still[k][0];
  const s = Object.values(byId).find(r => r.draw_able_name === x.draw && r.parameter === x.param);
  if (s) {
    console.log('   ' + x.sk + '/' + x.draw +
                '  offset_x=' + JSON.stringify(s.offset_x) + ' (' + typeof s.offset_x + ')' +
                '  offset_y=' + JSON.stringify(s.offset_y) + ' (' + typeof s.offset_y + ')');
  }
}
