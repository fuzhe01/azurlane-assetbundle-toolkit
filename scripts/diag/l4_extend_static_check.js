// 静态验证 verify_l4_extend 的 E1 / E1c 前提（不需要浏览器）
//
// 为什么能静态做：E1 判据的载荷是 `__l2ExtendBlockedN`，
// 它由 `_gateBlocked(target)` 在「区间命中 且 target ∈ 该行 ignore」时自增。
// 只要用真产物 + 真 core 值把这个函数跑一遍，就能知道计数器会不会涨。
//
// 用法: node scripts/diag/l4_extend_static_check.js
const fs = require('fs'), vm = require('vm'), path = require('path');

const ROOT = path.resolve(__dirname, '..', '..');
const src = fs.readFileSync(path.join(ROOT, 'gallery_src/l2d_trigger.js'), 'utf8');
const g = {};
g.window = g; g.globalThis = g; g.performance = { now: () => 0 };
vm.createContext(g);
vm.runInContext(src, g);

const cfg = JSON.parse(fs.readFileSync(
  path.join(ROOT, 'Output/gallery_v2/ship_l2d_map.json'), 'utf8'));

// ── 复刻 pick_models 的筛选（与 verify_l4_extend.py 同逻辑）──
const LD = path.join(ROOT, 'Output', 'Live2D');
let with12 = null, none12 = null, fallback = null;
for (const m of Object.keys(cfg)) {
  const rs = cfg[m];
  if (!Array.isArray(rs)) continue;
  if (!fs.existsSync(path.join(LD, m))) continue;
  const n12 = rs.filter(r => (r.at || {}).type === 12).length;
  const acts = rs.map(r => r.action).filter(Boolean);
  if (n12 && acts.length) {
    let ig = [];
    for (const r of rs) if ((r.at || {}).type === 12) { ig = r.ignore || []; break; }
    const anyEnable = rs.some(r => (r.enable || []).length);
    const igset = new Set(ig);
    const hit = acts.find(a => igset.has(a)) || null;
    if (hit === null) { if (!fallback) fallback = { m, act: acts[0], ig, hit: null }; continue; }
    if (!anyEnable && !with12) with12 = { m, act: hit, ig, hit };
    else if (!fallback) fallback = { m, act: acts[0], ig, hit };
  }
  if (n12 === 0 && acts.length && !none12) none12 = { m };
}
const sel = with12 || fallback;

console.log('=== L4 type=12 E1/E1c 静态前提验证 ===');
console.log(`E1 样本 = ${sel.m}   播放动作 = ${sel.act}   ∈ignore = ${sel.hit ? 'yes' : 'no'}`);
console.log(`E3 对照 = ${none12 ? none12.m : '(无)'}`);

// ── 找该模型 type=12 行的 parameter 与区间 ──
const rows = cfg[sel.m];
const r12 = rows.find(r => (r.at || {}).type === 12);
const at12 = r12.at;
console.log(`type=12 行: parameter=${at12.parameter}  num=${JSON.stringify(at12.num)}`);

// ── 造两个假 core：区间内 / 区间外 ──
function makeGate(coreVal, target) {
  const core = {
    getParameterIndex: (n) => (n === at12.parameter ? 0 : -1),
    getParameterValueByIndex: () => coreVal,
  };
  g.__l2ExtendBlockedN = 0;
  const gate = g.L2DTrigger.createGate({
    getSkinKey: () => sel.m, getRows: () => rows, getCore12: () => core,
    getGateEnable: () => null, getGateIgnore: () => null, getIdleIdx: () => null,
  });
  const blocked = gate._gateBlocked(target);
  return { blocked, n: g.__l2ExtendBlockedN || 0 };
}

const mid = (at12.num[0] + at12.num[1]) / 2;

const e1 = makeGate(mid, sel.act);              // 区间内 + 命中动作
const e1c = makeGate(mid, '__NOT_IN_IGNORE__'); // 区间内 + 不在 ignore
const eOut = makeGate(at12.num[1] + 100, sel.act); // 区间外 + 命中动作

console.log('');
console.log(`E1  区间内(${mid}) + play=${sel.act}`);
console.log(`    blocked=${e1.blocked}  __l2ExtendBlockedN=${e1.n}  ⇒ 期望 n>0 : ${e1.n > 0 ? 'PASS ✅' : 'FAIL ❌'}`);
console.log(`E1c 区间内 + play=__NOT_IN_IGNORE__`);
console.log(`    blocked=${e1c.blocked}  __l2ExtendBlockedN=${e1c.n}  ⇒ 期望 n==0 : ${e1c.n === 0 ? 'PASS ✅' : 'FAIL ❌'}`);
console.log(`E1d 区间外 + play=${sel.act}（这行是附加观察，不是原判据）`);
console.log(`    blocked=${eOut.blocked}  __l2ExtendBlockedN=${eOut.n}  ⇒ 区间外不拦 : ${eOut.n === 0 ? 'PASS ✅' : 'FAIL ❌'}`);

const allOk = (e1.n > 0) && (e1c.n === 0) && (eOut.n === 0);
console.log('');
console.log(allOk ? '判别力：E1 与 E1c 方向相反 ⇒ 计数器真在区分，非恒0/恒1' : '判别力：不足');
process.exit(allOk ? 0 : 1);