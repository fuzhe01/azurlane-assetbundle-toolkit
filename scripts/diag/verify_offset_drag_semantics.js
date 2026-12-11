// 105 行「有 offset 但 kind 非 drag」的完整取值链（DoD 6.6）
//
// ## 真源判定（live2ddrag.lua:688-704 updateDrag）
// ```lua
// updateDrag():
//     if not slot0.offsetX and not slot0.offsetY then return end   -- offset 是拖动前提
//     if slot0._active then
//         offsetDragX = offsetDragTargetX + (mouse.x - down.x) / offsetX   -- 分母
// ```
// ⇒ **offset_x/y 非空 ⇔ 这一行可以拖动**（与 action_trigger.type 无关）
//
// ## startDrag（:235-254）只拦两件事
//   ① ignoreAction and l2dIsPlaying
//   ② （无 kind 概念 —— kind 是我们导出的派生标签）
//
// ## 页面现状
// index.html:3337 `if(r.kind!=='drag' || !r.draw || !r.param) continue;`
// ⇒ kind 非 drag 的行进不了 DRAG_MAP ⇒ 拖不动
//
// ## 本脚本做什么
// 对 105 行逐行打印：真源 offset / param / 导出 kind ⇒ 判定是否应可拖
const fs = require('fs');
const src = JSON.parse(fs.readFileSync('inputs/azdata/ship_l2d.json', 'utf8'));
const srows = Array.isArray(src) ? src : Object.values(src);
const exp = JSON.parse(fs.readFileSync('Output/gallery_v2/ship_l2d_map.json', 'utf8'));
const byId = {};
for (const r of srows) if (r && r.id != null) byId[r.id] = r;

const groups = {};
for (const skey of Object.keys(exp)) {
  for (const r of (exp[skey] || [])) {
    const s = byId[r.id];
    if (!s) continue;
    if (!(s.offset_x || s.offset_y)) continue;
    const param = s.parameter;
    if (!param || param === 'empty') continue;
    const oc = s.offset_circle;
    if (oc != null && oc !== '' && oc !== '0' && oc !== 0 && oc !== '{}' && oc !== '[]') continue;
    if (r.kind === 'drag') continue;

    const t = (r.at || {}).type;
    const k = 'type=' + t + ' kind=' + r.kind;
    (groups[k] = groups[k] || []).push({
      skey, id: r.id, draw: r.draw, param,
      ox: s.offset_x, oy: s.offset_y,
      atAction: (s.action_trigger || {}).action,
      hasDraw: !!r.draw,
    });
  }
}

console.log('=== 105 行按 type 分组，逐类判定 ===\n');
let shouldBeDrag = 0, ambiguous = 0;
for (const k of Object.keys(groups).sort()) {
  const arr = groups[k];
  console.log(`\n── ${k}  (${arr.length} 行)`);
  for (const x of arr.slice(0, 5)) {
    console.log(`   ${x.skey}/${x.draw}  off=(${x.ox},${x.oy}) param=${x.param}` +
                ` at.action=${JSON.stringify(x.atAction)}`);
  }
  if (arr.length > 5) console.log(`   ... 还有 ${arr.length - 5} 行`);

  // 判定：真源 updateDrag 只看 offset 是否存在 ⇒ 有 offset 就该能拖
  // 唯一排除：offset 全为 0（真源 :30-31 offsetX==0 时置 nil）
  const realDrag = arr.filter(x => (x.ox && x.ox !== 0) || (x.oy && x.oy !== 0));
  console.log(`   ⇒ offset 非零的: ${realDrag.length}/${arr.length}`);
  shouldBeDrag += realDrag.length;
  ambiguous += (arr.length - realDrag.length);
}

console.log('\n=== 汇总 ===');
console.log('有非零 offset + 绑参数、但导出 kind 非 drag:', shouldBeDrag, '行');
console.log('offset 全为 0（真源会置 nil，不算拖动）:', ambiguous, '行');
console.log('');
console.log('判定依据（live2ddrag.lua）:');
console.log('  :689  `if not offsetX and not offsetY then return end`  ⇒ offset 是拖动前提');
console.log('  :699  `offsetDragX = ... + (mouse.x - down.x) / offsetX` ⇒ offset 是分母');
console.log('  :235  startDrag 只拦 ignoreAction+l2dIsPlaying，**不看 type**');
console.log('  :30-31 offsetX==0 ⇒ 置 nil ⇒ 全 0 的 offset 等价于没有');
console.log('');
console.log('⇒ 结论：这', shouldBeDrag, '行应当可拖，导出 kind 标错了。');
