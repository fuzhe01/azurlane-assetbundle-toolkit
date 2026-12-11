const fs = require('fs');
const src = JSON.parse(fs.readFileSync('inputs/azdata/ship_l2d.json', 'utf8'));
const srows = Array.isArray(src) ? src : Object.values(src);

// 199041 里 lid 前缀是 199032 的那 18 行
const dirty = srows.filter(r => String(r.ship_skin_id) === '199041' && String(r.id).startsWith('199032'));
console.log('=== 脏数据：ship_skin_id=199041 但 lid 前缀=199032 的 ' + dirty.length + ' 行 ===');
for (const r of dirty.slice(0, 8)) {
  console.log('  lid=' + r.id + ' draw=' + String(r.draw_able_name).padEnd(14) +
              ' param=' + JSON.stringify(r.parameter) +
              ' at.type=' + ((r.action_trigger || {}).type));
}
console.log();

// 这些 lid 是否与 199032 自己那 25 行冲突
const own199032 = new Set(srows.filter(r => String(r.ship_skin_id) === '199032').map(r => r.id));
const clash = dirty.filter(r => own199032.has(r.id));
console.log('与本尊 199032 的 lid **冲突**的: ' + clash.length + ' 行');
console.log();

// 判据：这 18 行的 draw 是否在 199032 里也出现，且 param 相同（= 重复定义）
const key = r => r.draw_able_name + '|' + String(r.parameter);
const set199032 = new Set(srows.filter(r => String(r.ship_skin_id) === '199032').map(key));
const dupWith199032 = dirty.filter(r => set199032.has(key(r)));
console.log('与 199032 的 (draw|param) **完全相同**的: ' + dupWith199032.length + ' 行');
if (dupWith199032.length) {
  console.log('  ⇒ 这些是重复定义，归哪个 skin 都不改变行为');
  for (const r of dupWith199032.slice(0, 4)) console.log('    ' + key(r));
}
console.log();

// 反过来：这 18 行的 draw 是否在 199041 自己的行里也出现
const set199041own = new Set(srows.filter(r => String(r.ship_skin_id) === '199041' && String(r.id).startsWith('199041')).map(key));
const dupWithOwn = dirty.filter(r => set199041own.has(key(r)));
console.log('与 199041 自己的行 **完全相同**的: ' + dupWithOwn.length + ' 行');
console.log();

console.log('=== 结论 ===');
if (dirty.length && clash.length === 0) {
  console.log('这 18 行的 lid 在 199032 里**不存在**（不冲突）⇒ 它们不是"抄"的，');
  console.log('而是 199041 的行把 lid 写进了 199032 的编号段（真源编号乱）。');
  console.log('按 ship_skin_id=199041 归组是**最合理**的选择（ship_skin_id 是显式字段）。');
}
console.log();
console.log('❗ 但真正的判据应该是：这些行的 draw 是否存在于该 skin 的 moc3 里。');
console.log('   若 draw 在 199041 的模型里有、在 199032 的模型里没有 ⇒ 应归 199041（现状正确）');
