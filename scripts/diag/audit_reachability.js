// 真实用户可达性普查（v2，逐行判据）
//
// ## v1 为什么是废的（2026-12-11 audit-reachability 的 REJECT）
// ```js
// canEnterClick = !!r.draw                    // :61-64
// hasDraw       = samples.some(x=>x.draw) || s.click>0
// anyOk         = reachable>0 || s.click>0
// if (!anyOk && !hasDraw) → 被动规则
// else if (!anyOk)        → 不可达       ← 与 click>0 互斥，**结构上恒空**
// ```
// `click` 与 `hasDraw` 同一条件 ⇒ `unreachable` 恒空，与数据无关。
// 阴性对照实测：把 D20 缺陷改回去，v1 仍判 ✅OK ⇒ **零区分力**。
//
// ## v2 的做法：逐行判「这一行能不能被真实用户触发」
// 对每一行按**真实入口链**依次检查，任一环节失败即记为不可达，并给出失败环节：
//
//   环节 1  该 draw 名是否出现在模型的 **HitAreas** 里？
//           （localHit 只从 hitAreas 取名字 —— index.html:10427-10462）
//           不在 ⇒ 永久点不到。**这是 v1 完全漏掉的硬前置。**
//   环节 2  该行是否**有 draw**？（无 draw ⇒ 不是交互区，属被动规则）
//   环节 3  按 kind/type 找对应的入口：
//             action + (action|action_list|relation.map)  → ACTION_MAP → fireTrigger
//             type=8                                      → dt8Down
//             type=15 且 kind 非 action                  → __l2FireTrigger 的 t15 直通
//             kind='circle'                               → STATE_TOGGLES
//             relation && relation.xy                     → relDown
//             type=5 / type=12（无 draw）                  → 被动规则（不判）
//           都对不上 ⇒ **无入口**
//   环节 4  该行是否被 `ignore_action` 永久挡住？**不** —— 只在播动作时挡，不是永久
//           （真源 live2ddrag.lua:236，这里只记录不判红）
//
// ## 阴性对照（必须能抓出真缺陷）
// 用 v2 跑「D20 修复前」的假设：把 dt8Down 通道拿掉 ⇒ type=8 那一行必须报不可达。
// 脚本内置该对照（--negate-d20），不通过则整体判 FAIL。
const fs = require('fs'), path = require('path');
const ROOT = path.resolve(__dirname, '..', '..');
const MAP = JSON.parse(fs.readFileSync(path.join(ROOT, 'Output/gallery_v2/ship_l2d_map.json'), 'utf8'));
const L2D_DIR = path.join(ROOT, 'Output', 'Live2D');

const NEGATE_D20 = process.argv.includes('--negate-d20');

// ── 模型侧事实：HitAreas（localHit 的唯一来源）
const HA_CACHE = {};
function hitAreasFor(skin) {
  if (HA_CACHE[skin]) return HA_CACHE[skin];
  const p = path.join(L2D_DIR, skin, skin + '.model3.json');
  let set = new Set();
  if (fs.existsSync(p)) {
    try {
      const m = JSON.parse(fs.readFileSync(p, 'utf8'));
      set = new Set((m.HitAreas || []).map(h => h && h.Id).filter(Boolean));
    } catch (e) {}
  }
  HA_CACHE[skin] = set;
  return set;
}

// ── 逐行判定
function judgeRow(sk, r) {
  const draw = r.draw ? String(r.draw) : '';
  const at = r.at || {};
  const type = (at.type !== undefined && at.type !== null) ? Number(at.type) : null;
  const kind = r.kind || '';

  // 环节 2：无 draw ⇒ 被动规则（不是交互区）
  if (!draw) {
    const passive = (type === 5 || type === 12 || kind === 'typed');
    return { ok: passive, why: passive ? 'passive-rule(no-draw)' : 'no-draw-but-not-known-passive', type, kind, draw };
  }

  // 环节 1：draw 是否在 HitAreas
  const ha = hitAreasFor(sk);
  if (!ha.has(draw)) {
    return { ok: false, why: 'draw-not-in-HitAreas(localHit永不命中)', type, kind, draw };
  }

  // 环节 3：找入口
  //   a) type=8 → **只走 dt8Down**（阴性对照时视为无入口）
  //      ⚠️ 不能落到下面的通用 kind='action' 分支 —— 那样阴性对照永远绿
  //         （实测踩到：type=8 的 kind 也是 'action'，会被通用分支救回）
  if (type === 8) {
    return NEGATE_D20
      ? { ok: false, why: 'type8-no-dt8Down(negative-control)', type, kind, draw }
      : { ok: true, why: 'dt8Down', type, kind, draw };
  }
  //   b) type=15 且 kind 非 action → __l2FireTrigger 的 t15 直通
  if (type === 15 && kind !== 'action') {
    return { ok: true, why: 't15-direct', type, kind, draw };
  }
  //   c) action + 有 action/action_list/relation.map → ACTION_MAP → fireTrigger
  if (kind === 'action' && (r.action || r.action_list || (r.relation && r.relation.map))) {
    return { ok: true, why: 'ACTION_MAP→fireTrigger', type, kind, draw };
  }
  //   d) kind='drag' + 有 param → DRAG_MAP（onDown 起拖）
  //      ⚠️ 这是全库最大的一类入口（269 行），v2 第一版漏了它，误报成不可达。
  if (kind === 'drag' && r.param) {
    return { ok: true, why: 'DRAG_MAP', type, kind, draw };
  }
  //   e) kind='drag' 但 param 为空 → 真无入口（拖不了任何参数）
  if (kind === 'drag' && !r.param) {
    return { ok: false, why: 'drag-without-param', type, kind, draw };
  }
  //   f) kind='circle' → STATE_TOGGLES
  if (kind === 'circle') {
    return { ok: true, why: 'STATE_TOGGLES', type, kind, draw };
  }
  //   e) relation && relation.xy → relDown
  if (r.relation && r.relation.xy) {
    return { ok: true, why: 'relDown', type, kind, draw };
  }
  //   f) 其余：有 draw 但无入口
  return { ok: false, why: 'draw-ok-but-no-entry', type, kind, draw };
}

// ── 全库扫描
const bad = [];
const byWhy = {};
let total = 0;
for (const sk of Object.keys(MAP)) {
  for (const r of (MAP[sk] || [])) {
    total++;
    const v = judgeRow(sk, r);
    if (!v.ok) {
      bad.push({ sk, ...v });
      byWhy[v.why] = (byWhy[v.why] || 0) + 1;
    }
  }
}

console.log('=== 可达性普查 v2（逐行判据）===');
if (NEGATE_D20) console.log('⚠️ 阴性对照模式：已禁用 dt8Down 通道');
console.log(`总行数: ${total}`);
console.log(`不可达行数: ${bad.length}`);
console.log('');

console.log('--- 失败环节分布 ---');
for (const w of Object.keys(byWhy).sort()) console.log(`  ${w}: ${byWhy[w]} 行`);

if (bad.length) {
  console.log('\n--- 明细（按 skin 分组）---');
  const g = {};
  for (const b of bad) (g[b.sk] = g[b.sk] || []).push(b);
  for (const sk of Object.keys(g).sort()) {
    console.log(`\n${sk} (${g[sk].length})`);
    for (const b of g[sk].slice(0, 20)) {
      console.log(`  ${b.draw}  kind=${b.kind} type=${b.type}  why=${b.why}`);
    }
    if (g[sk].length > 20) console.log(`  ... 还有 ${g[sk].length - 20} 行`);
  }
}

// ── 阴性对照判定
console.log('\n=== 阴性对照 ===');
if (NEGATE_D20) {
  const t8bad = bad.filter(b => b.type === 8);
  if (t8bad.length > 0) {
    console.log(`✅ 关掉 dt8Down 后，type=8 有 ${t8bad.length} 行报不可达 ⇒ **判据有区分力**`);
    process.exit(0);
  } else {
    console.log('❌ 关掉 dt8Down 后 type=8 仍未报不可达 ⇒ 判据无效');
    process.exit(1);
  }
} else {
  const t8 = bad.filter(b => b.type === 8);
  console.log(`type=8 不可达行数: ${t8.length}（正常应为 0）`);
  console.log('\nVERDICT:', bad.length === 0 ? 'PASS（无不可达）' : `有 ${bad.length} 行不可达，见上`);
  process.exit(bad.length === 0 ? 0 : 1);
}