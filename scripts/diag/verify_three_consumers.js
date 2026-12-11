// 验证三个消费者都保住了（audit 指出的核心风险）
const fs = require('fs');
const exp = JSON.parse(fs.readFileSync('Output/gallery_v2/ship_l2d_map.json', 'utf8'));
const before = JSON.parse(fs.readFileSync('.diag/_map_before.json', 'utf8'));

function count(map, pred) {
  let n = 0;
  for (const sk of Object.keys(map)) for (const r of (map[sk] || [])) if (pred(r)) n++;
  return n;
}

// ① ACTION_MAP：index.html:2983 `if(r.kind!=='action') continue;` + 后面那条放宽
function inActionMap(r) {
  if (r.kind !== 'action') return false;
  if (!r.draw) return false;
  return !!(r.action || r.action_list || (r.relation && r.relation.map) ||
            (r.at && (r.at.down || r.at.circle) && typeof r.at.target === 'number'));
}
// ② DRAG_MAP：修改前 `kind==='drag' && draw && param`；修改后接 dragable
function inDragMapOld(r) { return r.kind === 'drag' && r.draw && r.param; }
function inDragMapNew(r) { return (r.kind === 'drag' || r.dragable === true) && r.draw && r.param; }
// ③ STATE_TOGGLES：`kind==='circle' && param && draw`
function inStateToggle(r) { return r.kind === 'circle' && r.param && r.draw; }

console.log('=== 三个消费者：修复前 vs 修复后 ===\n');
const rows = [
  ['ACTION_MAP',    count(before, inActionMap),    count(exp, inActionMap)],
  ['DRAG_MAP',      count(before, inDragMapOld),   count(exp, inDragMapNew)],
  ['STATE_TOGGLES', count(before, inStateToggle),  count(exp, inStateToggle)],
];
for (const [name, b, a] of rows) {
  const d = a - b;
  const flag = name === 'DRAG_MAP' ? (d > 0 ? ' ✅ 增加' : ' ⚠️') : (d === 0 ? ' ✅ 不变' : ' ❌ 变了 ' + d);
  console.log('  ' + name.padEnd(14) + ' ' + String(b).padStart(5) + ' → ' + String(a).padStart(5) + flag);
}
console.log();

// dragable 标记数量
const withDragable = count(exp, r => r.dragable === true);
console.log('dragable=true 的行数: ' + withDragable);
console.log('其中 kind 分布:');
const kd = {};
for (const sk of Object.keys(exp)) for (const r of (exp[sk] || [])) {
  if (r.dragable === true) kd[r.kind] = (kd[r.kind] || 0) + 1;
}
console.log('  ' + JSON.stringify(kd));
console.log();

// 关键：原本 action 且带 action 的行，现在还能进 ACTION_MAP 吗
let actionStillOk = 0, actionLost = 0;
for (const sk of Object.keys(exp)) for (const r of (exp[sk] || [])) {
  if (r.dragable !== true) continue;
  if (inActionMap(r)) actionStillOk++;
  else if (r.action) actionLost++;
}
console.log('dragable 行里仍能进 ACTION_MAP 的: ' + actionStillOk);
console.log('dragable 且有 action 但进不了 ACTION_MAP 的: ' + actionLost +
            (actionLost === 0 ? '  ✅' : '  ❌'));
console.log();

const circleOk = rows[2][1] === rows[2][2];
const actionOk = rows[0][1] === rows[0][2];
const dragOk = rows[1][2] > rows[1][1];
console.log('=== 结论 ===');
console.log('ACTION_MAP 不变: ' + (actionOk ? '✅' : '❌'));
console.log('STATE_TOGGLES 不变: ' + (circleOk ? '✅' : '❌'));
console.log('DRAG_MAP 增加: ' + (dragOk ? '✅ +' + (rows[1][2] - rows[1][1]) : '❌'));
console.log();
console.log((actionOk && circleOk && dragOk && actionLost === 0)
  ? '✅ 三个消费者全部保住 —— 这才是正确的修法'
  : '❌ 仍有消费者受损');
