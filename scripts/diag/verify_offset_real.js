const fs = require('fs');
const src = JSON.parse(fs.readFileSync('inputs/azdata/ship_l2d.json', 'utf8'));
const srows = Array.isArray(src) ? src : Object.values(src);
const byId = {};
for (const r of srows) if (r && r.id != null) byId[r.id] = r;

// 直接检查几个具体行：真源里 offset 到底是多少
const checks = [
  ['aersasi_2', 'TouchIdle1'],
  ['aijier_3', 'TouchIdle'],
  ['guanghui_7', 'TouchDrag10'],
  ['jianye_4', 'TouchDrag3'],
  ['dafeng_6', 'TouchDrag3'],
  ['chaijun_6', 'TouchDrag30'],
  ['bunao_3', 'TouchDrag26'],
];

console.log('=== 真源里这些行的 offset（按 skin 数字 id 精确匹配）===');
// 先建 skin key -> 数字 id（用 map 里 id 反查）
const exp = JSON.parse(fs.readFileSync('Output/gallery_v2/ship_l2d_map.json', 'utf8'));
for (const [skey, draw] of checks) {
  const rows = (exp[skey] || []).filter(r => r.draw === draw);
  if (!rows.length) { console.log(skey + '/' + draw + ' 在 map 里无此 draw'); continue; }
  for (const r of rows) {
    const s = byId[r.id];
    if (!s) continue;
    console.log(skey + '/' + draw + '  id=' + r.id +
                '  真源 draw=' + JSON.stringify(s.draw_able_name) +
                '  offset_x=' + JSON.stringify(s.offset_x) +
                '  offset_y=' + JSON.stringify(s.offset_y) +
                '  param=' + JSON.stringify(s.parameter));
  }
}

console.log();
console.log('=== 全库：真正有非零 offset 且绑参数的行（按导出 id 精确匹配）===');
let real = 0, zero = 0;
const byKind = {};
for (const sk of Object.keys(exp)) {
  for (const r of (exp[sk] || [])) {
    const s = byId[r.id];
    if (!s) continue;
    const ox = s.offset_x, oy = s.offset_y;
    const nonZero = (ox && ox !== 0) || (oy && oy !== 0);
    const param = s.parameter;
    if (!param || param === 'empty') continue;
    const oc = s.offset_circle;
    if (oc != null && oc !== '' && oc !== '0' && oc !== 0 && oc !== '{}' && oc !== '[]') continue;
    if (nonZero) {
      real++;
      byKind[r.kind] = (byKind[r.kind] || 0) + 1;
    } else if (ox === 0 && oy === 0) {
      zero++;
    }
  }
}
console.log('非零 offset + 绑参数: ' + real + ' 行');
console.log('  按导出 kind: ' + JSON.stringify(byKind));
console.log('offset 全为 0（真源置 nil，不算拖动）: ' + zero + ' 行');
