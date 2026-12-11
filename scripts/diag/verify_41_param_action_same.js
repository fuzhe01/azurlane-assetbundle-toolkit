// 41 行的取值链（DoD 6.6）：
// `_override` 判 parameter ∈ 动作组名 ⇒ 当成动作名、清空 param。
// 但真源 updateDrag 需要 parameter 作驱动目标。
//
// 判据：这 41 行的 parameter 是否**同时**是模型里真实存在的参数名？
//   · 是 ⇒ 同名不代表互斥，应同时保留 action 和 param
//   · 否 ⇒ 只当动作名是对的（保持现状）
const fs = require('fs'), path = require('path');
const exp = JSON.parse(fs.readFileSync('Output/gallery_v2/ship_l2d_map.json', 'utf8'));
const src = JSON.parse(fs.readFileSync('inputs/azdata/ship_l2d.json', 'utf8'));
const srows = Array.isArray(src) ? src : Object.values(src);
const byId = {};
for (const r of srows) if (r && r.id != null) byId[r.id] = r;

const L2D = path.join('Output', 'Live2D');
const MOC3 = {};
function moc3(sk) {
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

// 找 dragable 且 param 为空的行（就是这 41 行）
const rows = [];
for (const sk of Object.keys(exp)) {
  for (const r of (exp[sk] || [])) {
    if (r.dragable !== true) continue;
    if (r.param) continue;
    const s = byId[r.id];
    if (!s) continue;
    rows.push({ sk, r, s });
  }
}

console.log('=== dragable 但 param 为空的行：' + rows.length + ' 行 ===\n');
console.log('判据：真源 parameter 是否**也在该模型 moc3 的参数表里**');
console.log('');

let bothOk = 0, onlyAction = 0, noParam = 0;
const detail = [];
for (const { sk, r, s } of rows) {
  const pname = s.parameter;
  const mn = moc3(sk);
  const isParam = mn ? mn.has(String(pname)) : null;
  const isAction = (r.action === pname);   // 导出器把 action 设成了 pname

  let tag;
  if (!pname || pname === 'empty') { noParam++; tag = '无 parameter'; }
  else if (isParam) { bothOk++; tag = '参数名 ✅（同名，应两者都保留）'; }
  else { onlyAction++; tag = '不是参数名 ⇒ 只当动作名正确'; }

  if (detail.length < 15) {
    detail.push(sk + '/' + r.draw + '  parameter=' + JSON.stringify(pname) +
                '  action=' + JSON.stringify(r.action) +
                '  offset=(' + s.offset_x + ',' + s.offset_y + ')  ⇒ ' + tag);
  }
}
for (const d of detail) console.log('  ' + d);

console.log();
console.log('=== 汇总 ===');
console.log('  parameter 也是模型真实参数名（应两者都留）: ' + bothOk);
console.log('  parameter 只是动作名: ' + onlyAction);
console.log('  parameter 为空: ' + noParam);
console.log();
console.log('=== 结论 ===');
if (bothOk === rows.length) {
  console.log('✅ 全部 ' + rows.length + ' 行的 parameter 都是模型真实参数名');
  console.log('   ⇒ 「同名 ⇒ 只能当动作名」是过度判断');
  console.log('   ⇒ 修法：`_override` 命中时，若 parameter 同时是模型参数，则**两者都保留**');
} else if (bothOk > 0) {
  console.log('⚠️ 混合：' + bothOk + ' 行两者都是 / ' + onlyAction + ' 行只是动作名');
  console.log('   ⇒ 修法必须**按行判断**，不能一刀切');
} else {
  console.log('❌ 没有一行是"两者都是" ⇒ 现有 _override 行为正确，不需修');
}
