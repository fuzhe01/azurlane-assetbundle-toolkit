// D20 type=8（DRAG_DOWN_TOUCH）取值链静态预检
// 按 AGENTS.md DoD 6.6：落笔写页面代码前，先把取值链跑通并打印每一级实际值。
//
// 真源 live2ddrag.lua:1113-1118
//   elseif type == DRAG_DOWN_TOUCH(8) then
//       setAbleWithFlag(_active)
//       if _active then
//           setTargetValue(fixParameterTargetValue(
//               parameterTargetValue + Time.deltaTime / actionTrigger.delta,
//               range, rangeAbs, dragDirect))
//       end
//
// 消费的关键字段：actionTrigger.delta、parameterTargetValue、range、rangeAbs、dragDirect
const fs = require('fs'), path = require('path');
const ROOT = path.resolve(__dirname, '..', '..');

const MAP = JSON.parse(fs.readFileSync(path.join(ROOT, 'Output/gallery_v2/ship_l2d_map.json'), 'utf8'));
const TRUE_SRC = JSON.parse(fs.readFileSync(path.join(ROOT, 'inputs/azdata/ship_l2d.json'), 'utf8'));
const trueRows = Array.isArray(TRUE_SRC) ? TRUE_SRC : Object.values(TRUE_SRC);

console.log('=== D20 type=8 取值链预检 ===\n');

// ── ① 数据里到底有没有 type=8 ──
const hitMap = [];
for (const sk of Object.keys(MAP)) {
  for (const r of (MAP[sk] || [])) {
    const at = r.at || {};
    if (Number(at.type) === 8) hitMap.push({ sk, r });
  }
}
console.log('① 产物 ship_l2d_map.json 里 type=8 行数:', hitMap.length);

const hitTrue = trueRows.filter(r => {
  const at = r && r.action_trigger;
  return at && Number(at.type) === 8;
});
console.log('   真源 ship_l2d.json 里 type=8 行数:', hitTrue.length);

if (!hitMap.length) {
  console.log('\n⇒ 产物里没有 type=8 行 —— D20 **零数据**，无法验证也无法实现针对性逻辑。');
  console.log('  （仍应确认真源是否也没有；若真源有而产物无，则是导出缺失。）');
  if (hitTrue.length) {
    console.log('  ⚠️ 真源有 ' + hitTrue.length + ' 行但产物为 0 ⇒ **导出器漏字段/漏行**，这是真缺陷。');
    console.log('  样例:', JSON.stringify(hitTrue.slice(0, 3).map(r => ({
      id: r.id, skin: r.ship_skin_id, draw: r.draw_able_name, at: r.action_trigger
    })), null, 1));
  } else {
    console.log('  ✅ 真源同样为 0 ⇒ 该类型在当前数据版本中不存在，D20 记为「零数据，不适用」。');
  }
  process.exit(hitTrue.length && !hitMap.length ? 1 : 0);
}

// ── ② 字段存不存在（hasOwnProperty，不是 === undefined）──
const s0 = hitMap[0];
const r0 = s0.r;
const at0 = r0.at || {};
console.log('\n② 字段存在性（第一行样本 ' + s0.sk + ' / ' + r0.draw + '）:');
for (const k of ['delta', 'num', 'parameter', 'type']) {
  console.log(`   at.${k}: hasOwn=${Object.prototype.hasOwnProperty.call(at0, k)}  value=${JSON.stringify(at0[k])}`);
}
for (const k of ['range', 'range_abs', 'drag_direct', 'start_value', 'param']) {
  console.log(`   row.${k}: hasOwn=${Object.prototype.hasOwnProperty.call(r0, k)}  value=${JSON.stringify(r0[k])}`);
}

// ── ③ 每行 delta 是否可用 ──
console.log('\n③ 全部 type=8 行的 delta:');
let usable = 0;
for (const { sk, r } of hitMap) {
  const at = r.at || {};
  const d = at.delta;
  const okD = (typeof d === 'number' && isFinite(d) && d > 0);
  if (okD) usable++;
  console.log(`   ${sk}/${r.draw}  delta=${JSON.stringify(d)}  ${okD ? 'OK' : '❌ 不可用'}` +
              `  range=${JSON.stringify(r.range)}  dd=${r.drag_direct}`);
}
console.log(`\n   delta 可用的行: ${usable} / ${hitMap.length}`);

// ── ④ 代入消费逻辑：一帧涨多少、多少帧到顶 ──
if (usable) {
  console.log('\n④ 代入真源公式（假设 60fps ⇒ deltaTime ≈ 0.01667）:');
  const dt = 1 / 60;
  for (const { sk, r } of hitMap) {
    const at = r.at || {};
    const d = at.delta;
    if (!(typeof d === 'number' && isFinite(d) && d > 0)) continue;
    const step = dt / d;
    const rg = r.range || [0, 1];
    const span = Math.abs(rg[1] - rg[0]);
    const frames = step > 0 ? Math.ceil(span / step) : Infinity;
    console.log(`   ${sk}/${r.draw}  每帧 +${step.toFixed(5)}  range=[${rg[0]},${rg[1]}]  ` +
                `约 ${frames} 帧（${(frames / 60).toFixed(2)}s）到顶`);
  }
}

console.log('\nVERDICT: ' + (usable ? '数据可跑，可以开始实现' : '数据不可用，先查导出'));
process.exit(usable ? 0 : 1);