const fs = require('fs');
// 复现导出器的 _owner_of 逻辑，定位 199041 那 52 行为什么被分到 ankeleiqi_3
const src = JSON.parse(fs.readFileSync('inputs/azdata/ship_l2d.json', 'utf8'));
const srows = Array.isArray(src) ? src : Object.values(src);

// skin 表：ship_skin_id -> painting
// 项目里 skin 来自 ship_skin_template，这里用一个近似：读 index.json 的 live2d 目录名
const idx = JSON.parse(fs.readFileSync('Output/gallery_v2/index.json', 'utf8'));
const l2dOf = {};
for (const s of (idx.ships || [])) {
  for (const sk of (s.skins || [])) {
    if (sk.key && sk.live2d) l2dOf[sk.key] = sk.live2d;
  }
}

// 199041 那 52 行的 lid
const rows199041 = srows.filter(r => String(r.ship_skin_id) === '199041');
console.log('=== ship_skin_id=199041 的 52 行 ===');
console.log('lid 区间: ' + Math.min(...rows199041.map(r => r.id)) +
            ' ~ ' + Math.max(...rows199041.map(r => r.id)));
const prefixes = {};
for (const r of rows199041) {
  const p = String(r.id).slice(0, 6);
  prefixes[p] = (prefixes[p] || 0) + 1;
}
console.log('lid 前 6 位分布: ' + JSON.stringify(prefixes));
console.log();

// 199032 是否有独立 painting？
const rows199032 = srows.filter(r => String(r.ship_skin_id) === '199032');
console.log('=== ship_skin_id=199032 ===');
console.log('行数: ' + rows199032.length);
console.log('lid 区间: ' + (rows199032.length ? Math.min(...rows199032.map(r => r.id)) + ' ~ ' + Math.max(...rows199032.map(r => r.id)) : 'n/a'));
console.log();

// 关键：199032 和 199041 里有没有同名 draw（说明是同一模型的互补数据）
const dA = new Set(rows199041.map(r => r.draw_able_name));
const dB = new Set(rows199032.map(r => r.draw_able_name));
const inter = [...dA].filter(x => dB.has(x));
console.log('=== 两个 skin 的 draw 集合 ===');
console.log('  199041: ' + dA.size + ' 个: ' + [...dA].slice(0, 8).join(', '));
console.log('  199032: ' + dB.size + ' 个: ' + [...dB].slice(0, 8).join(', '));
console.log('  交集: ' + inter.length + (inter.length ? ' (' + inter.slice(0, 6).join(', ') + ')' : ''));
console.log();

console.log('=== 判读 ===');
if (inter.length === 0) {
  console.log('两个 skin 的 draw **完全不重叠** ⇒ 它们是同一模型的两个互补数据集');
  console.log('（199032 管 TouchIdle*，199041 管 TouchDrag*）');
  console.log('⇒ 导出时合并到同一个皮肤是**正确**的，不是"串皮肤"');
} else {
  console.log('draw 有重叠 ⇒ 可能是真串皮肤');
}
