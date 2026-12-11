const fs = require('fs');
const exp = JSON.parse(fs.readFileSync('Output/gallery_v2/ship_l2d_map.json', 'utf8'));
const src = JSON.parse(fs.readFileSync('inputs/azdata/ship_l2d.json', 'utf8'));
const srows = Array.isArray(src) ? src : Object.values(src);
const id2skin = {};
for (const r of srows) if (r && r.id != null) id2skin[r.id] = String(r.ship_skin_id);

// beilaosenlin_2 的 id 分布
const rows = exp['beilaosenlin_2'] || [];
const c = {};
for (const r of rows) {
  const ts = id2skin[r.id] || '(unknown)';
  c[ts] = (c[ts] || 0) + 1;
}
console.log('beilaosenlin_2 的行按真源 skin 分组:', JSON.stringify(c));
console.log('总行数:', rows.length);
console.log();

// 已知 beilaosenlin_2 = 102134（前面查过）。看那行 dxyfjk3
const bad = rows.filter(r => r.param === 'dxyfjk3');
console.log('param=dxyfjk3 的行:', JSON.stringify(bad.map(r => ({ id: r.id, draw: r.draw, skin: id2skin[r.id] }))));
console.log();

// 806011 是什么皮肤？
const s806 = srows.filter(r => r && String(r.ship_skin_id) === '806011');
console.log('真源 skin=806011 的行数:', s806.length);
console.log('  该 skin 的 draw 列表:', [...new Set(s806.map(r => r.draw_able_name))].slice(0, 10).join(', '));
console.log();
console.log('索引里 beilaosenlin_2 与 806011 的关系：');
const idx = JSON.parse(fs.readFileSync('Output/gallery_v2/index.json', 'utf8'));
for (const s of (idx.ships || [])) {
  for (const sk of (s.skins || [])) {
    if (sk.key === 'beilaosenlin_2' || sk.key === 'beilaosenlin_3') {
      console.log('  ' + sk.key + '  live2d=' + JSON.stringify(sk.live2d));
    }
  }
}
