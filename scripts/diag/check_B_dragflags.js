const fs = require('fs');
const exp = JSON.parse(fs.readFileSync('Output/gallery_v2/ship_l2d_map.json', 'utf8'));
const src = JSON.parse(fs.readFileSync('inputs/azdata/ship_l2d.json', 'utf8'));
const srows = Array.isArray(src) ? src : Object.values(src);
const byId = {};
for (const r of srows) if (r && r.id != null) byId[r.id] = r;

// B 类 20 行
const B = [];
for (const sk of Object.keys(exp)) {
  for (const r of (exp[sk] || [])) {
    if (!r.draw) continue;
    const t = (r.at && r.at.type !== undefined) ? Number(r.at.type) : null;
    const k = r.kind || '';
    if (t === 8) continue;
    if (t === 15 && k !== 'action') continue;
    if (k === 'action' && (r.action || r.action_list || (r.relation && r.relation.map))) continue;
    if (k === 'drag' && r.param) continue;
    if (k === 'circle') continue;
    if (r.relation && r.relation.xy) continue;
    // 只保留有 draw 且命中 hitArea 的（B 类前提）
    const L2D = require('path').join('Output', 'Live2D');
    const p = require('path').join(L2D, sk, sk + '.model3.json');
    let has = false;
    if (fs.existsSync(p)) {
      try {
        const ha = (JSON.parse(fs.readFileSync(p, 'utf8')).HitAreas || []).map(h => h && h.Id);
        has = ha.includes(r.draw);
      } catch (e) {}
    }
    if (!has) continue;
    B.push({ sk, r, t, k });
  }
}

console.log('=== B 类 20 行在真源里的拖动标志 ===\n');
console.log('判据：真源 kind 字段不存在；拖动行的特征是 offset_x/offset_y 非空 或 parameter 有值');
console.log('');
for (const { sk, r, t, k } of B) {
  const s = byId[r.id];
  if (!s) { console.log(`  ${sk}/${r.draw}  id=${r.id}  **真源找不到该 id**`); continue; }
  console.log(`${sk}/${r.draw}  (id=${r.id})`);
  console.log(`  导出: kind=${k} type=${t} param=${JSON.stringify(r.param)}`);
  console.log(`  真源: parameter=${JSON.stringify(s.parameter)} offset_x=${JSON.stringify(s.offset_x)} ` +
              `offset_y=${JSON.stringify(s.offset_y)} target=${JSON.stringify(s.target)}`);
  console.log(`        action_trigger=${JSON.stringify(s.action_trigger)}`);
  console.log('');
}
