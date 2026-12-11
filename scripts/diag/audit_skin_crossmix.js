// 跨皮肤混入检测（v2，正确判据）
//
// ## v1 为什么错（2026-12-11 自查）
// v1 用「id 前缀众数」反推每个导出 skin 的数字 id，然后比对每行的 id 属于谁。
// 但真源里 `ship_skin_id` 与 lid 编号段**不严格对应**：
// ```python
// build_ship_l2d_map.py:786  「ship_skin_id 1.5% 脏数据
//                              （lid=19903239 写 199041，用户实测否定）」
// ```
// ⇒ v1 把 32 行报成"跨皮肤混入"，实测**全部是误判**。
//
// ## v2 正确判据：**看 draw 是否存在于该 skin 的 moc3**
// 模型文件是硬事实：一个区名只可能属于「它有这个 artMesh 的那个模型」。
// ```
// 导出 skin S 的每行 draw：
//   · 在 S.moc3 里 ⇒ 归 S 正确
//   · 不在 S.moc3 里 ⇒ 真的串了（或该行本就无 draw）
// ```
// 这是**单向判据**：只证明"不该在这里"，不证明"该在哪里"（后者需要全模型搜索）。
const fs = require('fs'), path = require('path');
const exp = JSON.parse(fs.readFileSync('Output/gallery_v2/ship_l2d_map.json', 'utf8'));
const L2D = path.join('Output', 'Live2D');

const MOC3 = {};
function moc3Names(sk) {
  if (MOC3[sk] !== undefined) return MOC3[sk];
  const p = path.join(L2D, sk, sk + '.moc3');
  if (!fs.existsSync(p)) { MOC3[sk] = null; return null; }
  const buf = fs.readFileSync(p);
  const s = new Set(); let cur = [];
  for (let i = 0; i < buf.length; i++) {
    const c = buf[i];
    if (c >= 0x20 && c < 0x7f) cur.push(c);
    else { if (cur.length >= 3) s.add(Buffer.from(cur).toString('latin1')); cur = []; }
  }
  if (cur.length >= 3) s.add(Buffer.from(cur).toString('latin1'));
  MOC3[sk] = s;
  return s;
}

console.log('=== 跨皮肤混入检测 v2（判据：draw 是否在本 skin 的 moc3 里）===\n');

const bad = [];
let checkedSkins = 0, checkedRows = 0, noMoc3 = 0;
for (const sk of Object.keys(exp)) {
  const mn = moc3Names(sk);
  if (!mn) { noMoc3++; continue; }
  checkedSkins++;
  for (const r of (exp[sk] || [])) {
    if (!r.draw) continue;              // 无 draw 的行不适用本判据
    checkedRows++;
    if (!mn.has(r.draw)) {
      bad.push({ sk, draw: r.draw, kind: r.kind, type: (r.at || {}).type, param: r.param });
    }
  }
}

console.log('检查 skin: ' + checkedSkins + '（moc3 缺失 ' + noMoc3 + '）');
console.log('检查有 draw 的行: ' + checkedRows);
console.log('draw 不在本 skin moc3 的行: ' + bad.length);
console.log('');

if (bad.length) {
  console.log('--- 明细（前 30）---');
  for (const b of bad.slice(0, 30)) {
    console.log('  ' + b.sk + '/' + b.draw + '  kind=' + b.kind + ' type=' + b.type +
                ' param=' + JSON.stringify(b.param));
  }
  const bySkin = {};
  for (const b of bad) bySkin[b.sk] = (bySkin[b.sk] || 0) + 1;
  console.log('\n按 skin 分布: ' + JSON.stringify(bySkin));
}

console.log('');
console.log('=== 结论 ===');
if (bad.length === 0) {
  console.log('✅ 无跨皮肤混入：每个导出 skin 的 draw 全部存在于它自己的 moc3 里');
  console.log('   ⇒ 之前 audit_skin_crossmix.js 报的 32 行是**误判**');
  console.log('     （它用 id 前缀众数反推 skin_id，而真源 ship_skin_id 与 lid 编号段不严格对应）');
} else {
  console.log('❌ 有 ' + bad.length + ' 行的 draw 不在本 skin 模型里 ⇒ 真串皮肤');
}
process.exit(bad.length === 0 ? 0 : 1);