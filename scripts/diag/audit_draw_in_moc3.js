// 「draw 名不在模型里」核实（AGENTS.md DoD 6.6）
//
// 审核 audit-reachability 发现 23 行 draw 名不在 moc3 的 artMesh 里
// ⇒ localHit 永不命中 ⇒ 真实用户点不到。
//
// ## 本脚本做什么
// ① 独立复核这 23 行是否真的不在模型里（读 moc3 的 artMesh 名 + model3 的 HitAreas）
// ② 区分两种"不在"：
//    a. moc3 artMesh 里没有，但 model3.json 的 HitAreas 里有 —— 这仍可命中
//       （页面 :10427-10462 会补全 TouchDrag* drawable）
//    b. 两处都没有 —— 真不可达
// ③ 打印每行的 kind/type/param，判断是否"本来就不该点"（如被动规则）
const fs = require('fs'), path = require('path');
const ROOT = path.resolve(__dirname, '..', '..');

const MAP = JSON.parse(fs.readFileSync(path.join(ROOT, 'Output/gallery_v2/ship_l2d_map.json'), 'utf8'));
const L2D_DIR = path.join(ROOT, 'Output', 'Live2D');

// 从 moc3 提取 artMesh 名（moc3 是二进制，artMesh 名以 null 结尾的 UTF-8 串散落其中）
function moc3Names(skin) {
  const p = path.join(L2D_DIR, skin, skin + '.moc3');
  if (!fs.existsSync(p)) return null;
  const buf = fs.readFileSync(p);
  const names = new Set();
  // 扫可打印 ASCII 序列（长度 >= 3），覆盖 'TouchDrag12' 这类标识
  let cur = [];
  for (let i = 0; i < buf.length; i++) {
    const c = buf[i];
    if (c >= 0x20 && c < 0x7f) { cur.push(c); }
    else {
      if (cur.length >= 3) names.add(Buffer.from(cur).toString('latin1'));
      cur = [];
    }
  }
  if (cur.length >= 3) names.add(Buffer.from(cur).toString('latin1'));
  return names;
}

// 从 model3.json 取 HitAreas
function hitAreas(skin) {
  const p = path.join(L2D_DIR, skin, skin + '.model3.json');
  if (!fs.existsSync(p)) return null;
  try {
    const m = JSON.parse(fs.readFileSync(p, 'utf8'));
    const names = new Set();
    for (const h of (m.HitAreas || [])) if (h && h.Id) names.add(h.Id);
    return names;
  } catch (e) { return null; }
}

const suspects = [];
for (const sk of Object.keys(MAP)) {
  const mn = moc3Names(sk);
  if (!mn) continue;
  const ha = hitAreas(sk) || new Set();
  for (const r of (MAP[sk] || [])) {
    const dr = r.draw;
    if (!dr) continue;
    if (mn.has(dr)) continue;                 // 在 moc3 里 ⇒ 正常
    suspects.push({
      sk, draw: dr, kind: r.kind,
      type: (r.at && r.at.type) !== undefined ? r.at.type : null,
      param: r.param, action: r.action,
      inHitAreas: ha.has(dr),
    });
  }
}

console.log('=== draw 名不在 moc3 artMesh 的行 ===');
console.log('总数:', suspects.length);
const realBlocked = suspects.filter(s => !s.inHitAreas);
const savedByHitAreas = suspects.filter(s => s.inHitAreas);
console.log('  a) 但 model3.HitAreas 里有 ⇒ **仍可命中**:', savedByHitAreas.length);
console.log('  b) 两处都没有 ⇒ **真不可达**:', realBlocked.length);
console.log('');

if (savedByHitAreas.length) {
  console.log('--- a) 有 HitAreas 兜底（不是问题）---');
  for (const s of savedByHitAreas) {
    console.log(`  ${s.sk}/${s.draw}  kind=${s.kind} type=${s.type}`);
  }
  console.log('');
}

console.log('--- b) 真不可达明细 ---');
const bySkin = {};
for (const s of realBlocked) (bySkin[s.sk] = bySkin[s.sk] || []).push(s);
for (const sk of Object.keys(bySkin)) {
  console.log(`\n${sk} (${bySkin[sk].length} 行)`);
  for (const s of bySkin[sk]) {
    console.log(`  ${s.draw}  kind=${s.kind || '(none)'} type=${s.type} ` +
                `param=${JSON.stringify(s.param)} action=${JSON.stringify(s.action)}`);
  }
}

// 分类：这些行是不是"本来就不该点"
console.log('\n=== 按 kind/type 分类（判断该不该点）===');
const cls = {};
for (const s of realBlocked) {
  const k = `${s.kind || '(none)'}|type=${s.type}`;
  cls[k] = (cls[k] || 0) + 1;
}
for (const k of Object.keys(cls)) console.log(`  ${k}: ${cls[k]} 行`);

console.log('\nVERDICT:', realBlocked.length ? `有 ${realBlocked.length} 行需处理` : '无真不可达');
process.exit(realBlocked.length ? 1 : 0);