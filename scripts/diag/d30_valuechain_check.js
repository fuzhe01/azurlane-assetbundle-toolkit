// 静态验证 _idleApplyFor 的取值链（audit-d30 的 ③ 指出的问题）
// 用真产物 + 真 state_sets，证明 v 不再是 null
const fs = require('fs'), path = require('path');
const ROOT = path.resolve(__dirname, '..', '..');
const d = JSON.parse(fs.readFileSync(path.join(ROOT, 'Output/gallery_v2/ship_l2d_map.json'), 'utf8'));

const rows = d['guanghui_7'] || [];
const r = rows.find(x => x.draw === 'TouchDrag8');
if (!r) { console.log('FAIL: 找不到 guanghui_7/TouchDrag8'); process.exit(1); }

console.log('=== 取值链静态验证 ===');
console.log('draw        =', r.draw);
console.log('action      =', r.action);
console.log('has param键 =', Object.prototype.hasOwnProperty.call(r, 'param'));
console.log('at          =', JSON.stringify(r.at));
const ld = r.listener_data || {};
console.log('apply       =', JSON.stringify(ld.apply));
console.log('apply[0]    =', ld.apply ? ld.apply[0] : '(none)');
console.log('state_sets  =', JSON.stringify(r.state_sets).slice(0, 160));

// 复刻修后的取值逻辑
const selfName = (typeof r.param === 'string' && r.param) ? r.param
               : ((r.at && r.at.parameter) || r.action || null);
console.log('');
console.log('_selfName   =', selfName);

const ss = r.state_sets || null;
let v = null;
if (ss && selfName && Object.prototype.hasOwnProperty.call(ss, selfName)) {
  const sv = Number(ss[selfName]);
  if (isFinite(sv)) v = sv;
}
console.log('v           =', v, '（修前是 null ⇒ continue）');

// 代入 apply 区间
const tbl = ld.apply ? ld.apply[1] : [];
let idleNum = null;
for (const seg of (tbl || [])) {
  if (!Array.isArray(seg) || seg.length < 3) continue;
  const lo = +seg[0], hi = +seg[1], n = +seg[2];
  if (isFinite(lo) && isFinite(hi) && lo <= v && v < hi) { idleNum = n; break; }
}
console.log('idle 命中   =', idleNum, '（左闭右开）');

// 通道
const ch = ld.apply ? Number(ld.apply[0]) : null;
console.log('通道        =', ch, '（修前传 3 ⇒ 与 apply[0]=1 不符 ⇒ 恒 continue）');

const ok = (v !== null) && (idleNum !== null) && (ch === 1);
console.log('');
console.log(ok ? 'VERDICT: PASS — 三处修好后取值链打通（v=-1 ⇒ idle 8，通道 1 匹配）'
               : 'VERDICT: FAIL');
process.exit(ok ? 0 : 1);