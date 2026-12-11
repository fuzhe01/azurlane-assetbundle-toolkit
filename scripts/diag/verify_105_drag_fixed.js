// 105 行修复的效果验证：它们现在能不能进 DRAG_MAP
//
// 判据：DRAG_MAP 建表条件（index.html:3337）`kind==='drag' && draw && param`
// ⇒ 逐行检查这 105 行在新产物里是否满足，并确认 draw 在 HitAreas 里（能点到）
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
  if (fs.existsSync(p)) {
    try { s = new Set((JSON.parse(fs.readFileSync(p, 'utf8')).HitAreas || []).map(h => h && h.Id).filter(Boolean)); } catch (e) {}
  }
  HA[sk] = s; return s;
}

// 105 行 = 非零 offset + 绑参数 + 无 offset_circle
const targets = [];
for (const sk of Object.keys(exp)) {
  for (const r of (exp[sk] || [])) {
    const s = byId[r.id];
    if (!s) continue;
    const ox = s.offset_x, oy = s.offset_y;
    if (!((ox && ox !== 0) || (oy && oy !== 0))) continue;
    const p = s.parameter;
    if (!p || p === 'empty') continue;
    const oc = s.offset_circle;
    if (oc != null && oc !== '' && oc !== '0' && oc !== 0 && oc !== '{}' && oc !== '[]') continue;
    targets.push({ sk, r, s });
  }
}

console.log('=== 105 行修复效果验证 ===');
console.log('目标行数（非零 offset + 绑参数 + 无 offset_circle）:', targets.length);
console.log('');

let inDragMap = 0, missingDraw = 0, notInHA = 0, noParam = 0;
const fails = [];
for (const { sk, r, s } of targets) {
  const hasKind = r.kind === 'drag';
  const hasDraw = !!r.draw;
  const hasParam = !!r.param;
  const inHA = hasDraw && ha(sk).has(r.draw);
  if (hasKind && hasDraw && hasParam) {
    inDragMap++;
    if (!inHA) { notInHA++; fails.push({ sk, draw: r.draw, why: 'draw 不在 HitAreas（点不到）' }); }
  } else {
    if (!hasKind) fails.push({ sk, draw: r.draw, why: 'kind 仍非 drag: ' + r.kind });
    if (!hasDraw) missingDraw++;
    if (!hasParam) noParam++;
  }
}

console.log('能进 DRAG_MAP 的:', inDragMap, '/', targets.length,
            inDragMap === targets.length ? ' ✅' : ' ❌');
console.log('其中 draw 不在 HitAreas（点得到但命中不了）:', notInHA);
console.log('缺 draw:', missingDraw, ' 缺 param:', noParam);
if (fails.length) {
  console.log('\n--- 未通过明细（前 15）---');
  for (const f of fails.slice(0, 15)) console.log('  ' + f.sk + '/' + f.draw + '  ' + f.why);
}
console.log('');
console.log('=== 结论 ===');
console.log(inDragMap === targets.length
  ? '✅ 105 行全部可进 DRAG_MAP ⇒ 拖动手感修复'
  : '⚠️ 仍有 ' + (targets.length - inDragMap) + ' 行进不去');
