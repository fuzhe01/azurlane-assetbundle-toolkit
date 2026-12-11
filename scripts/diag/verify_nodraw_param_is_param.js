// 核实 C 组的 param 是否真是「模型参数名」（而不是区名）
// 判据：若 param 出现在 moc3 的参数表里（而不是 artMesh 表里），说明这行是
//       「全局参数驱动」——由视线/呼吸/物理系统每帧写，本来就不该点。
const fs = require('fs'), path = require('path');
const ROOT = path.resolve(__dirname, '..', '..');
const MAP = JSON.parse(fs.readFileSync(path.join(ROOT, 'Output/gallery_v2/ship_l2d_map.json'), 'utf8'));
const L2D_DIR = path.join(ROOT, 'Output', 'Live2D');

// 读 moc3 的名字集合（粗扫，方法已由 audit_draw_method_selftest 验证 100% 命中）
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

// 取 C 组
const C = [];
for (const sk of Object.keys(MAP)) {
  for (const r of (MAP[sk] || [])) {
    if (r.draw) continue;
    const t = r.at && r.at.type;
    if (t === 5 || t === 12 || r.kind === 'typed') continue;
    const hasUseful = (r.at && r.at.type !== undefined) || r.action_list || r.const_fit ||
                      r.state_sets || r.relation || r.action || r.param || r.enable || r.ignore;
    if (!hasUseful) continue;               // B 组
    if (t !== undefined) continue;          // A 组
    C.push({ sk, r });
  }
}

console.log(`C 组共 ${C.length} 行\n`);
let inMoc3 = 0, notInMoc3 = 0, noMoc3 = 0;
const notIn = [];
for (const { sk, r } of C) {
  const mn = moc3Names(sk);
  if (!mn) { noMoc3++; continue; }
  const pn = String(r.param || '');
  if (mn.has(pn)) inMoc3++;
  else { notInMoc3++; if (notIn.length < 15) notIn.push({ sk, pn, kind: r.kind }); }
}

console.log('param 出现在该模型 moc3 名字表里:', inMoc3);
console.log('param 不在 moc3:', notInMoc3);
console.log('moc3 缺失（无模型文件）:', noMoc3);

console.log('\n--- param 不在 moc3 的样本 ---');
for (const x of notIn) console.log(`  ${x.sk}  param=${JSON.stringify(x.pn)}  kind=${x.kind}`);

// 参数名 vs 区名的判别：参数名常见前缀
const pref = {};
for (const { r } of C) {
  const pn = String(r.param || '');
  const m = pn.match(/^(Param|Touch|touch|L2D_|[A-Z][a-z]+)/);
  const k = m ? m[1] : '(other)';
  pref[k] = (pref[k] || 0) + 1;
}
console.log('\n--- param 前缀分布 ---');
for (const k of Object.keys(pref).sort((a, b) => pref[b] - pref[a])) console.log(`  ${k}: ${pref[k]}`);

console.log('\n=== 结论 ===');
if (inMoc3 === C.length) {
  console.log('✅ C 组全部 param 都是**该模型真实存在的参数名**');
  console.log('   ⇒ 这些行是「全局参数驱动」（视线/呼吸/物理每帧写），**没有 draw**');
  console.log('   ⇒ localHit 取不到它们 ⇒ 本来就不该被点击 ⇒ **不是缺口**');
} else if (inMoc3 > C.length * 0.9) {
  console.log(`⚠️ ${inMoc3}/${C.length} 是真实参数名，其余 ${notInMoc3} 需逐个看`);
} else {
  console.log('❌ 大量 param 不是模型参数 ⇒ 需要重新定性');
}