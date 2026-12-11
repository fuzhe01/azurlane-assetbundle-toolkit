const fs = require('fs');
const before = JSON.parse(fs.readFileSync('.diag/_map_before.json', 'utf8'));
const after = JSON.parse(fs.readFileSync('Output/gallery_v2/ship_l2d_map.json', 'utf8'));

const kindChanges = {};
const examples = {};
let totalBefore = 0, totalAfter = 0;

for (const sk of Object.keys(before)) {
  for (const r of (before[sk] || [])) {
    totalBefore++;
    const ar = (after[sk] || []).find(x => x.id === r.id);
    if (!ar) continue;
    if (r.kind !== ar.kind) {
      const k = r.kind + ' -> ' + ar.kind;
      kindChanges[k] = (kindChanges[k] || 0) + 1;
      if (!examples[k]) examples[k] = [];
      if (examples[k].length < 4) {
        examples[k].push(sk + '/' + r.draw + ' type=' + JSON.stringify((r.at || {}).type));
      }
    }
  }
}
for (const sk of Object.keys(after)) totalAfter += (after[sk] || []).length;

console.log('=== 重建前后对比 ===');
console.log('行数: ' + totalBefore + ' -> ' + totalAfter + (totalBefore === totalAfter ? '  ✅ 无增减' : '  ⚠️ 有变化'));
console.log('');
console.log('=== kind 变化 ===');
const keys = Object.keys(kindChanges).sort((a, b) => kindChanges[b] - kindChanges[a]);
let sum = 0;
for (const k of keys) {
  sum += kindChanges[k];
  console.log('  ' + k.padEnd(24) + kindChanges[k] + ' 行');
  for (const e of examples[k]) console.log('      ' + e);
}
console.log('');
console.log('kind 变化总行数: ' + sum);
console.log('');

// 反向检查：有没有原本是 drag 的被改走
const back = keys.filter(k => k.startsWith('drag ->'));
console.log('原本 drag 被改成别的: ' + (back.length ? back.join(', ') : '无 ✅'));
console.log('');

// 校验：改后的 drag 行是否都真有 offset
const src = JSON.parse(fs.readFileSync('inputs/azdata/ship_l2d.json', 'utf8'));
const srows = Array.isArray(src) ? src : Object.values(src);
const byId = {};
for (const r of srows) if (r && r.id != null) byId[r.id] = r;
let newDragBad = 0;
for (const sk of Object.keys(after)) {
  for (const r of (after[sk] || [])) {
    if (r.kind !== 'drag') continue;
    const s = byId[r.id];
    if (!s) continue;
    if (!(s.offset_x || s.offset_y)) { newDragBad++; }
  }
}
console.log('新产物里 kind=drag 但真源无 offset 的行: ' + newDragBad + (newDragBad === 0 ? '  ✅' : '  ❌'));
