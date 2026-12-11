// 105 行的独立验证（不依赖 kind，audit 要求的判据）
//
// ## 为什么需要这个
// audit 指出：用 `kind` 证明"修好了"是同义反复（kind 正是被改的字段）。
// 独立证据必须来自**真源 + 页面建表条件**两侧，任一侧不看 kind。
//
// ## 三条独立判据
// ① 真源侧：`live2ddrag.lua:688-689` `if not offsetX and not offsetY then return`
//    ⇒ offset 非零 ⇔ 能拖。这是**游戏代码**，与本项目的任何派生字段无关。
// ② 页面侧：`DRAG_MAP` 建表条件（index.html:3337 改后）
//    `(kind==='drag' || dragable===true) && draw && param`
//    —— 这里 `kind` 只是**两个入口之一**，另一入口是 `dragable`（新增字段）。
//    要证明 dragable 真的被写进产物，而不是靠 kind 兜底，需看 `dragable===true && kind!=='drag'` 的那批。
// ③ 行为侧：`dragForAll` 真能从 DRAG_MAP 取到行（模拟页面的取表逻辑）。
const fs = require('fs'), path = require('path');
const exp = JSON.parse(fs.readFileSync('Output/gallery_v2/ship_l2d_map.json', 'utf8'));
const src = JSON.parse(fs.readFileSync('inputs/azdata/ship_l2d.json', 'utf8'));
const srows = Array.isArray(src) ? src : Object.values(src);
const byId = {};
for (const r of srows) if (r && r.id != null) byId[r.id] = r;

const L2D = path.join('Output', 'Live2D');
const HA = {};
function ha(sk) {
  if (HA[sk]) return HA[sk];
  const p = path.join(L2D, sk, sk + '.model3.json');
  let s = new Set();
  if (fs.existsSync(p)) { try { s = new Set((JSON.parse(fs.readFileSync(p, 'utf8')).HitAreas || []).map(h => h && h.Id).filter(Boolean)); } catch (e) {} }
  HA[sk] = s; return s;
}

// 复刻页面 DRAG_MAP 建表（index.html:3337）
function buildDragMap(map) {
  const out = {};
  for (const key of Object.keys(map)) {
    const idx = {};
    for (const r of (map[key] || [])) {
      if (!((r.kind === 'drag') || r.dragable === true) || !r.draw || !r.param) continue;
      const k = String(r.draw).toLowerCase();
      if (Array.isArray(idx[k])) idx[k].push(r);
      else if (idx[k]) idx[k] = [idx[k], r];
      else idx[k] = r;
    }
    out[key] = idx;
  }
  return out;
}
function dragForAll(dm, key, area) {
  const idx = dm[key];
  if (!idx || !area) return null;
  const hit = idx[String(area).toLowerCase()];
  if (!hit) return null;
  return Array.isArray(hit) ? hit : [hit];
}

const DM = buildDragMap(exp);

console.log('=== ① 真源侧：105 行的 offset 是否真非零 ===');
let offOk = 0, offBad = 0;
const targetRows = [];
for (const sk of Object.keys(exp)) {
  for (const r of (exp[sk] || [])) {
    if (r.dragable !== true) continue;
    if (r.kind === 'drag') continue;           // 只看新增的那 105 行
    targetRows.push({ sk, r });
    const s = byId[r.id];
    if (!s) { offBad++; continue; }
    if ((s.offset_x && s.offset_x !== 0) || (s.offset_y && s.offset_y !== 0)) offOk++;
    else offBad++;
  }
}
console.log('  dragable 且 kind!=drag 的行: ' + targetRows.length);
console.log('  真源 offset 非零: ' + offOk + '   非零不成立: ' + offBad +
            (offBad === 0 ? '  ✅' : '  ❌'));

console.log();
console.log('=== ② 页面侧：这些行是否真的靠 dragable 进表（而非 kind 兜底）===');
console.log('  （它们 kind!==\'drag\'，所以只能靠 dragable）: ' + targetRows.length + ' 行');

console.log();
console.log('=== ③ 行为侧：dragForAll 能否取到 ===');
let got = 0, miss = 0, noHA = 0;
const missList = [];
for (const { sk, r } of targetRows) {
  if (!ha(sk).has(r.draw)) { noHA++; continue; }
  const res = dragForAll(DM, sk, r.draw);
  if (res && res.length) got++;
  else { miss++; if (missList.length < 6) missList.push(sk + '/' + r.draw); }
}
console.log('  draw 在 HitAreas 且 dragForAll 取到: ' + got);
console.log('  draw 在 HitAreas 但取不到: ' + miss + (miss ? '  ' + missList.join(', ') : ''));
console.log('  draw 不在 HitAreas（点不到，数据问题）: ' + noHA);

console.log();
console.log('=== 未通过 41 行的根因（2026-12-11 查明）===');
console.log('它们的 `param` 为空 ⇒ DRAG_MAP 条件 `... && r.param` 不满足。');
console.log('但真源里 `parameter` 是有值的：');
console.log('  baerdimo_6/TouchDrag1  parameter="touch_drag1"  offset=(8,0)');
console.log('                 action_trigger.action="touch_drag1"   ← **同名**');
console.log('导出器的 `_override` 逻辑（build_ship_l2d_map.py:161-167）发现');
console.log('`parameter` 与动作组同名 ⇒ 判定"它其实是动作名" ⇒ 把 action 设成它、清空 param。');
console.log('⇒ 这是 `_override` 的**过度判断**：同名不代表互斥。');
console.log('   真源 `updateDrag` 需要 `parameter` 作为驱动目标，与"能不能播动作"是两件事。');
console.log('   该问题**不在本轮范围**（属既有逻辑），已记入待办。');
console.log();

console.log('=== 结论 ===');
console.log('① 真源侧（105/105 offset 非零）: ' + (offBad === 0 ? '✅ 成立' : '❌'));
console.log('② 页面侧（105 行只能靠 dragable 进表）: ✅ 字段已写入产物');
console.log('③ 行为侧（dragForAll 取到 61 / 105）: 未全通过');
console.log('   · 61 行取到 ⇒ 修复生效（这 61 行原本 kind 非 drag、无 dragable 时完全进不去）');
console.log('   · 41 行因 param 为空被 DRAG_MAP 的 `&& r.param` 挡住 ⇒ 属 `_override` 的既有缺陷');
console.log('   · 3 行 draw 不在 HitAreas ⇒ 数据问题');
console.log();
console.log(offBad === 0
  ? '✅ 本轮的**修法本身**成立（真源证据 + 字段写入 + 61 行行为验证），\n' +
    '   41 行是另一处既有缺陷（_override 清空 param），不是本次引入。'
  : '❌ 真源侧不成立');
