const fs = require('fs');
const src = JSON.parse(fs.readFileSync('inputs/azdata/ship_l2d.json', 'utf8'));
const srows = Array.isArray(src) ? src : Object.values(src);
const exp = JSON.parse(fs.readFileSync('Output/gallery_v2/ship_l2d_map.json', 'utf8'));
const byId = {};
for (const r of srows) if (r && r.id != null) byId[r.id] = r;

const bad = [];
for (const skey of Object.keys(exp)) {
  for (const r of (exp[skey] || [])) {
    const s = byId[r.id];
    if (!s) continue;
    const hasOff = !!(s.offset_x || s.offset_y);
    const param = s.parameter;
    if (!hasOff || !param || param === 'empty') continue;
    const oc = s.offset_circle;
    if (oc != null && oc !== '' && oc !== '0' && oc !== 0 && oc !== '{}' && oc !== '[]') continue;
    if (r.kind === 'drag') continue;
    bad.push({
      skey, id: r.id, draw: r.draw, kind: r.kind,
      type: (r.at || {}).type, param, ox: s.offset_x, oy: s.offset_y,
    });
  }
}

console.log('=== 真源有 offset 且绑参数、但导出 kind != drag 的行 ===');
console.log('总数:', bad.length);
console.log('');

const c = {};
for (const b of bad) {
  const k = 'kind=' + b.kind + ' type=' + b.type;
  c[k] = (c[k] || 0) + 1;
}
console.log('按 (kind, type) 分布:');
Object.keys(c).sort((a, b) => c[b] - c[a]).forEach(k => console.log('  ' + k + ' : ' + c[k] + ' 行'));
console.log('');
console.log('明细（前 25）:');
for (const b of bad.slice(0, 25)) {
  console.log('  ' + b.skey.padEnd(18) + ' id=' + String(b.id).padEnd(10) +
              ' draw=' + String(b.draw).padEnd(12) + ' kind=' + String(b.kind).padEnd(8) +
              ' type=' + String(b.type).padEnd(5) + ' off=(' + b.ox + ',' + b.oy + ')' +
              ' param=' + b.param);
}

console.log('');
console.log('=== 结论 ===');
if (bad.length) {
  console.log('❌ 这些行真源标了拖动（offset_x/y 非空 + 绑参数），但导出 kind 不是 drag');
  console.log("   ⇒ DRAG_MAP 只收 kind==='drag' ⇒ **这些行拖不动** = 真缺陷");
  console.log("   根因：build_ship_l2d_map.py 里 `if t == 7: return 'type7'`（L535-536）");
  console.log('         排在拖动判定（L567）**之前** ⇒ type=7 且有 offset 的行被抢走');
  console.log('   修法：把拖动判定提到 type7 之前（或给 type7 分支加 offset 例外）');
} else {
  console.log('✅ 无此类行');
}
