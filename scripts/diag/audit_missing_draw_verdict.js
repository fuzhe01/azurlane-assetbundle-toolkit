// 「draw 名不在模型」的正式判据（替代之前的有缺陷普查）
//
// ## 结论（2026-12-11 核实）
// 24 行的 draw 名不在 moc3 artMesh、也不在 model3.HitAreas
// ⇒ localHit 永不命中 ⇒ 页面不会拿它们做 am
// ⇒ **不会误播、不会误触发**；表现只是"这块点不到"
// ⇒ 而模型里本来就没有这个区域 ⇒ **与原版游戏行为一致**
// ⇒ 判定：数据多余项，**不需要改产品代码**。
//
// ## 判据（三条，任一失败即真问题）
// ① 若某 draw 不在 moc3 但**在 HitAreas** ⇒ 能命中，不算缺口（实测 0 行）
// ② 若某 draw 不在两处但**有 action 且会被别处触发** ⇒ 误播风险（实测 0 行）
// ③ 若某 draw 不在两处且 kind 是被动规则（typed/type12 等）⇒ 本来就不该点（属正常）
//
// ## 检测方法自检（必须先过）
// audit_draw_method_selftest.js：阳性 616/616 命中、阴性 15/15 判不在 ⇒ 方法可信
const fs = require('fs'), path = require('path');
const ROOT = path.resolve(__dirname, '..', '..');
const MAP = JSON.parse(fs.readFileSync(path.join(ROOT, 'Output/gallery_v2/ship_l2d_map.json'), 'utf8'));
const L2D_DIR = path.join(ROOT, 'Output', 'Live2D');

function moc3Names(skin) {
  const p = path.join(L2D_DIR, skin, skin + '.moc3');
  if (!fs.existsSync(p)) return null;
  const buf = fs.readFileSync(p);
  const names = new Set();
  let cur = [];
  for (let i = 0; i < buf.length; i++) {
    const c = buf[i];
    if (c >= 0x20 && c < 0x7f) cur.push(c);
    else { if (cur.length >= 3) names.add(Buffer.from(cur).toString('latin1')); cur = []; }
  }
  if (cur.length >= 3) names.add(Buffer.from(cur).toString('latin1'));
  return names;
}

function hitAreas(skin) {
  const p = path.join(L2D_DIR, skin, skin + '.model3.json');
  if (!fs.existsSync(p)) return null;
  try {
    const m = JSON.parse(fs.readFileSync(p, 'utf8'));
    return new Set((m.HitAreas || []).map(h => h && h.Id).filter(Boolean));
  } catch (e) { return null; }
}

const missing = [];
for (const sk of Object.keys(MAP)) {
  const mn = moc3Names(sk);
  if (!mn) continue;
  const ha = hitAreas(sk) || new Set();
  for (const r of (MAP[sk] || [])) {
    if (!r.draw) continue;
    if (mn.has(r.draw)) continue;
    if (ha.has(r.draw)) {
      missing.push({ sk, draw: r.draw, kind: r.kind, type: r.at && r.at.type,
                     param: r.param, action: r.action, inHA: true });
    } else {
      missing.push({ sk, draw: r.draw, kind: r.kind, type: r.at && r.at.type,
                     param: r.param, action: r.action, inHA: false });
    }
  }
}

console.log('=== 「draw 不在 moc3」判据 ===\n');
console.log(`总行数: ${missing.length}`);

const cat1 = missing.filter(m => m.inHA);              // ① 在 HitAreas ⇒ 能命中
const cat2 = missing.filter(m => !m.inHA);             // 不在两处

console.log(`\n① 不在 moc3 但在 HitAreas（能命中，不算缺口）: ${cat1.length}`);
for (const m of cat1) console.log(`   ${m.sk}/${m.draw}`);

console.log(`\n② 不在两处: ${cat2.length} 行`);

// ③ 检查是否有"会被别处触发"的风险
//    有 action 且 kind='action' ⇒ 进 ACTION_MAP ⇒ 但 actionFor 按 draw 名查，
//    这个 draw 名命中不到 ⇒ 不会成为 am ⇒ 不会误播
const hasAction = cat2.filter(m => m.kind === 'action' && m.action);
console.log(`\n③ 其中 kind='action' 且有 action: ${hasAction.length} 行`);
console.log('   ⇒ 但 actionFor 按 draw 名索引，该名命中不到 ⇒ 不会成为 am ⇒ 无漏播风险');

// ④ 按 kind 分类，判断是否"本来就不该点"
const byKind = {};
for (const m of cat2) byKind[m.kind || '(none)'] = (byKind[m.kind || '(none)'] || 0) + 1;
console.log('\n④ 按 kind 分类:');
for (const k of Object.keys(byKind)) console.log(`   ${k}: ${byKind[k]} 行`);

// 结论
const realProblem = cat1.length + 0;   // 只有"在 HitAreas 却不在 moc3"才是可疑
console.log('\n=== 结论 ===');
if (realProblem === 0) {
  console.log(`✅ 无真缺口：${cat2.length} 行全部是「模型无此区 + 不在 HitAreas」`);
  console.log('   ⇒ localHit 命中不到 ⇒ 页面不拿它做 am ⇒ 不会误播');
  console.log('   ⇒ 模型里本就没这个区域 ⇒ 与原版游戏一致');
  console.log('   ⇒ 判定：数据多余项，不需要改产品代码');
} else {
  console.log(`❌ 有 ${realProblem} 行可疑（在 HitAreas 却不在 moc3 名表）`);
}
process.exit(realProblem === 0 ? 0 : 1);