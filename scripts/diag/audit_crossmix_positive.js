// 跨皮肤混入的正向检测：某个 model3 的 HitAreas 里有的区，
// 是否被导出到了**别的** skin 的行里（那才是真串）
const fs = require('fs'), path = require('path');
const exp = JSON.parse(fs.readFileSync('Output/gallery_v2/ship_l2d_map.json', 'utf8'));
const L2D = path.join('Output', 'Live2D');

function hitAreas(sk) {
  const p = path.join(L2D, sk, sk + '.model3.json');
  if (!fs.existsSync(p)) return null;
  try {
    return new Set((JSON.parse(fs.readFileSync(p, 'utf8')).HitAreas || []).map(h => h && h.Id).filter(Boolean));
  } catch (e) { return null; }
}

// draw 名 → 有哪些 skin 的 HitAreas 包含它
const haCache = {};
const drawToSkins = {};
for (const sk of Object.keys(exp)) {
  const ha = hitAreas(sk);
  haCache[sk] = ha;
  if (!ha) continue;
  for (const d of ha) (drawToSkins[d] = drawToSkins[d] || []).push(sk);
}

console.log('=== 正向检测：draw 是否被导出到了"没有这个区"的 skin ===\n');

let wrong = 0;
const detail = [];
for (const sk of Object.keys(exp)) {
  const ha = haCache[sk];
  if (!ha) continue;
  for (const r of (exp[sk] || [])) {
    if (!r.draw) continue;
    // 该 draw 在别的 skin 的 HitAreas 里有，但**本 skin 没有**
    const others = drawToSkins[r.draw] || [];
    if (!ha.has(r.draw) && others.length > 0) {
      wrong++;
      if (detail.length < 20) {
        detail.push({ sk, draw: r.draw, others: others.slice(0, 3), kind: r.kind });
      }
    }
  }
}

console.log('被导出到"本 skin 无此区、但别的 skin 有"的行: ' + wrong);
for (const d of detail) {
  console.log('  ' + d.sk + '/' + d.draw + '  kind=' + d.kind +
              '  （该区在 ' + d.others.join(',') + ' 里存在）');
}
console.log('');
console.log('=== 结论 ===');
if (wrong === 0) {
  console.log('✅ 没有任何行被导到"别的皮肤才有这个区"的位置 ⇒ 无真串皮肤');
} else {
  console.log('⚠️ 有 ' + wrong + ' 行疑似串到别的皮肤');
  console.log('   但需注意：同 draw 名可存在于多个模型（如 TouchDrag1 几乎所有模型都有），');
  console.log('   所以「别的 skin 也有这个名字」本身不构成串皮肤证据。');
}
