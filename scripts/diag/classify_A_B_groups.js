// A 组（91 行，有 at.type 但无 draw）与 B 组（11 行全空）的定性
//
// A 组特征（从上一步）：
//   kind: action 13 / type7 73 / circle 5
//   type: 2 → 5 行 / 7 → 82 行 / 10 → 4 行
//   字段：state_sets 81 / state_modes 81 / state_type 81
//   ⇒ 全都有 state_sets ⇒ 是 **listener 状态设置行**（被动规则）
//
// B 组：11 行，无 type、无 action/param，但字段齐全（range/mode/smooth/revert_smooth/...）
//   ⇒ 看起来是"配置骨架但无实际内容"的占位行
const fs = require('fs'), path = require('path');
const ROOT = path.resolve(__dirname, '..', '..');
const MAP = JSON.parse(fs.readFileSync(path.join(ROOT, 'Output/gallery_v2/ship_l2d_map.json'), 'utf8'));

const A = [], B = [];
for (const sk of Object.keys(MAP)) {
  for (const r of (MAP[sk] || [])) {
    if (r.draw) continue;
    const t = r.at && r.at.type;
    if (t === 5 || t === 12 || r.kind === 'typed') continue;
    const hasUseful = (r.at && r.at.type !== undefined) || r.action_list || r.const_fit ||
                      r.state_sets || r.relation || r.action || r.param || r.enable || r.ignore;
    if (!hasUseful) { B.push({ sk, r }); continue; }
    if (t !== undefined) A.push({ sk, r });
  }
}

console.log('=== A 组（有 at.type 无 draw）定性 ===\n');
console.log(`共 ${A.length} 行`);

// 按 type 分组统计字段
const byType = {};
for (const { sk, r } of A) {
  const t = (r.at && r.at.type);
  (byType[t] = byType[t] || []).push({ sk, r });
}
for (const t of Object.keys(byType).sort()) {
  const arr = byType[t];
  console.log(`\n--- type=${t}  (${arr.length} 行) ---`);
  const kf = {};
  for (const { r } of arr) for (const k of Object.keys(r)) kf[k] = (kf[k] || 0) + 1;
  const top = Object.keys(kf).sort((a, b) => kf[b] - kf[a]).filter(k => k !== 'id').slice(0, 10);
  console.log('  字段频次:', top.map(k => `${k}=${kf[k]}`).join(' '));
  // 有 state_sets 的比例
  const withSS = arr.filter(x => x.r.state_sets && Object.keys(x.r.state_sets).length).length;
  const withAct = arr.filter(x => x.r.action).length;
  const withParam = arr.filter(x => x.r.param).length;
  console.log(`  有 state_sets: ${withSS}/${arr.length}   有 action: ${withAct}   有 param: ${withParam}`);
  console.log('  样本:');
  for (const { sk, r } of arr.slice(0, 4)) {
    console.log(`    ${sk} kind=${r.kind} action=${JSON.stringify(r.action)} param=${JSON.stringify(r.param)} ` +
                `state_sets=${String(JSON.stringify(r.state_sets) || '') .slice(0, 70)}`);
  }
}

console.log('\n\n=== B 组（全空）定性 ===\n');
console.log(`共 ${B.length} 行`);
for (const { sk, r } of B) {
  const nonTrivial = Object.keys(r).filter(k => {
    const v = r[k];
    if (k === 'id' || k === 'kind') return false;
    if (v === null || v === undefined || v === '') return false;
    if (typeof v === 'number' && (v === 0 || v === -1)) return false;
    if (typeof v === 'object' && !Array.isArray(v) && Object.keys(v).length === 0) return false;
    if (Array.isArray(v) && v.length === 0) return false;
    return true;
  });
  console.log(`  ${sk}  kind=${r.kind || '(none)'}  非默认字段: ${JSON.stringify(nonTrivial)}`);
}

console.log('\n=== 判定 ===');
const aSS = A.filter(x => x.r.state_sets && Object.keys(x.r.state_sets).length).length;
console.log(`A 组有 state_sets 的: ${aSS}/${A.length}`);
if (aSS === A.length) {
  console.log('✅ A 组全部带 state_sets ⇒ 是 **listener 状态设置行**（被动规则）');
  console.log('   无 draw 是设计如此：它们不挂区，由点击其它区时广播 listener 触发');
  console.log('   ⇒ 不是缺口');
} else {
  console.log(`⚠️ 有 ${A.length - aSS} 行不带 state_sets，需单独看`);
}
console.log(`B 组 ${B.length} 行：无 type、无 action/param/state_sets ⇒ 配置骨架占位，无实际行为`);