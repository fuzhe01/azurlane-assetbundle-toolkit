// 223 行「无 draw 但 kind 不在已知被动清单」的定性
// AGENTS.md DoD 6.6：先跑静态取值链，再动结论。
//
// 目标：判定这些行是不是「本来就不是交互区」（正常），还是「应该能点但点不到」（真缺口）。
// 判据：无 draw ⇒ localHit 永远返回不了这个名字 ⇒ 只能是**被动的行列**（由每帧逻辑消费，
//       或由别的 draw 触发的附属规则）。
//
// 分三组输出：
//   A. 有 at.type 且有其它可消费字段（const_fit / action_list / state_sets / relation ...）
//      ⇒ 可能是被动规则
//   B. 完全空行（无 type 无字段）⇒ 纯占位
//   C. 既不空也无明显被动特征 ⇒ 需要人工看
const fs = require('fs'), path = require('path');
const ROOT = path.resolve(__dirname, '..', '..');
const MAP = JSON.parse(fs.readFileSync(path.join(ROOT, 'Output/gallery_v2/ship_l2d_map.json'), 'utf8'));
const L2D_DIR = path.join(ROOT, 'Output', 'Live2D');

const HA = {};
function hitAreas(sk) {
  if (HA[sk]) return HA[sk];
  const p = path.join(L2D_DIR, sk, sk + '.model3.json');
  let s = new Set();
  if (fs.existsSync(p)) {
    try { s = new Set((JSON.parse(fs.readFileSync(p, 'utf8')).HitAreas || []).map(h => h && h.Id).filter(Boolean)); } catch (e) {}
  }
  HA[sk] = s; return s;
}

// 复刻 v2 的「无 draw 且 kind 不在已知被动清单」条件
const KNOWN_PASSIVE = r => {
  const t = r.at && r.at.type;
  return (t === 5 || t === 12 || r.kind === 'typed');
};

const groups = { A: [], B: [], C: [] };
let n = 0;
for (const sk of Object.keys(MAP)) {
  for (const r of (MAP[sk] || [])) {
    if (r.draw) continue;
    if (KNOWN_PASSIVE(r)) continue;
    n++;
    const at = r.at || {};
    const keys = Object.keys(r).filter(k => k !== 'id');
    const hasUseful = (at.type !== undefined) || r.action_list || r.const_fit ||
                      r.state_sets || r.relation || r.action || r.param || r.enable || r.ignore;
    const rec = { sk, kind: r.kind || '(none)', type: at.type, keys: keys.slice(0, 12),
                  action: r.action, param: r.param, hasUseful };
    if (!hasUseful) groups.B.push(rec);
    else if (at.type !== undefined) groups.A.push(rec);
    else groups.C.push(rec);
  }
}

console.log('=== 无 draw 且非已知被动清单的行 ===');
console.log('总数:', n, ' A(有type):', groups.A.length, ' B(全空):', groups.B.length, ' C(需看):', groups.C.length);

function stat(arr, label) {
  if (!arr.length) return;
  console.log(`\n--- ${label} ---`);
  const byKind = {}, byType = {};
  for (const r of arr) {
    byKind[r.kind] = (byKind[r.kind] || 0) + 1;
    byType[String(r.type)] = (byType[String(r.type)] || 0) + 1;
  }
  console.log('  kind:', JSON.stringify(byKind));
  console.log('  type:', JSON.stringify(byType));
  // 字段出现频次
  const kf = {};
  for (const r of arr) for (const k of r.keys) kf[k] = (kf[k] || 0) + 1;
  const top = Object.keys(kf).sort((a, b) => kf[b] - kf[a]).slice(0, 10);
  console.log('  字段频次 top10:', top.map(k => `${k}=${kf[k]}`).join(' '));
}

stat(groups.A, 'A：有 at.type');
stat(groups.B, 'B：全空');
stat(groups.C, 'C：需人工看');

console.log('\n--- A 组样本（前 12）---');
for (const r of groups.A.slice(0, 12)) {
  console.log(`  ${r.sk}  kind=${r.kind} type=${r.type} action=${JSON.stringify(r.action)} param=${JSON.stringify(r.param)}`);
}
console.log('\n--- C 组样本（前 12）---');
for (const r of groups.C.slice(0, 12)) {
  console.log(`  ${r.sk}  kind=${r.kind} type=${r.type} action=${JSON.stringify(r.action)} param=${JSON.stringify(r.param)}`);
}
console.log('\n--- B 组样本（前 6）---');
for (const r of groups.B.slice(0, 6)) {
  console.log(`  ${r.sk}  kind=${r.kind} keys=${JSON.stringify(r.keys)}`);
}