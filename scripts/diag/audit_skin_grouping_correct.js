// ⚠️ 2026-12-12 接管标注：**本脚本的判据口径已被 v2 正解取代，勿用于定案**。
//   它按 `ship_skin_id` 分组报「13 个真源 skin 被拆到多个导出 skin」，结论「需修导出器」；
//   但 2026-12-11 已独立定性那 32 行「跨皮肤混入」是**误判**（真源 ship_skin_id 与 lid
//   编号段不严格对应，且 1.5% 脏数据）⇒ 见 docs/CROSSMIX_FALSE_POSITIVE.md。
//   正确判据：`scripts/diag/audit_skin_crossmix.js`(v2) + `verify_crossmix_by_moc3.js`（按 moc3 存在性）。
//   本文件保留仅为留痕，不作为修导出器的依据。
const fs = require('fs');
const src = JSON.parse(fs.readFileSync('inputs/azdata/ship_l2d.json', 'utf8'));
const srows = Array.isArray(src) ? src : Object.values(src);
const exp = JSON.parse(fs.readFileSync('Output/gallery_v2/ship_l2d_map.json', 'utf8'));
const idx = JSON.parse(fs.readFileSync('Output/gallery_v2/index.json', 'utf8'));

// skey → live2d 目录名
const l2dOf = {};
for (const s of (idx.ships || [])) {
  for (const sk of (s.skins || [])) {
    if (sk.key && sk.live2d) l2dOf[sk.key] = sk.live2d;
  }
}

// 真源：按 ship_skin_id 分组，得到每组的 id 集合
const bySkin = {};
for (const r of srows) {
  if (!r || r.ship_skin_id == null || r.id == null) continue;
  (bySkin[String(r.ship_skin_id)] = bySkin[String(r.ship_skin_id)] || new Set()).add(r.id);
}

// 反向：id → 真源 ship_skin_id（唯一，因为 id 无重复）
const id2skin = {};
for (const r of srows) if (r && r.id != null) id2skin[r.id] = String(r.ship_skin_id);

// 真源：每个 skin_id 的 draw 集合
const drawsOf = {};
for (const r of srows) {
  if (!r || r.ship_skin_id == null) continue;
  const k = String(r.ship_skin_id);
  (drawsOf[k] = drawsOf[k] || new Set()).add(r.draw_able_name);
}

console.log('=== 正确性判据：导出某 skin 的行，其真源 ship_skin_id 是否**唯一** ===');
console.log('（导出器应按 ship_skin_id 分组；一个导出的 skin 对应一个逻辑模型）');
console.log();

let multiSkin = 0;
const bad = [];
for (const skey of Object.keys(exp)) {
  const rows = exp[skey] || [];
  const skins = new Set();
  for (const r of rows) {
    const s = id2skin[r.id];
    if (s) skins.add(s);
  }
  if (skins.size > 1) {
    multiSkin++;
    bad.push({ skey, skins: [...skins], n: rows.length });
  }
}
console.log('导出 skin 内部含多个真源 ship_skin_id 的: ' + multiSkin + ' 个');
for (const b of bad.slice(0, 10)) {
  console.log('  ' + b.skey + '  (' + b.n + ' 行)  真源 skin: ' + b.skins.join(', '));
}

console.log();
console.log('=== 另一种判据：同一真源 skin_id 是否被拆到多个导出 skin ===');
const skinToExp = {};
for (const skey of Object.keys(exp)) {
  for (const r of (exp[skey] || [])) {
    const s = id2skin[r.id];
    if (s) (skinToExp[s] = skinToExp[s] || new Set()).add(skey);
  }
}
let split = 0;
for (const s of Object.keys(skinToExp)) {
  if (skinToExp[s].size > 1) {
    split++;
    if (split <= 10) console.log('  真源 skin ' + s + ' → 导出到 ' + [...skinToExp[s]].join(', '));
  }
}
console.log('被拆分的真源 skin: ' + split + ' 个');

console.log();
console.log('=== 结论 ===');
if (multiSkin === 0 && split === 0) {
  console.log('✅ 导出分组与真源 ship_skin_id **完全一致**');
  console.log('   ⇒ 之前的「32 行跨皮肤混入」是 audit_skin_crossmix.js 的**误判**');
  console.log('   （它用 id 前缀众数反推 skin_id，而真源 id 编号段与 skin_id 不严格对应）');
} else {
  console.log('❌ 存在真实分组错位，需修导出器');
}