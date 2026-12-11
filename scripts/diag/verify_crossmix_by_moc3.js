const fs = require('fs'), path = require('path');
const src = JSON.parse(fs.readFileSync('inputs/azdata/ship_l2d.json', 'utf8'));
const srows = Array.isArray(src) ? src : Object.values(src);
const exp = JSON.parse(fs.readFileSync('Output/gallery_v2/ship_l2d_map.json', 'utf8'));

const L2D = path.join('Output', 'Live2D');
function moc3Names(sk) {
  const p = path.join(L2D, sk, sk + '.moc3');
  if (!fs.existsSync(p)) return null;
  const buf = fs.readFileSync(p);
  const s = new Set(); let cur = [];
  for (let i = 0; i < buf.length; i++) {
    const c = buf[i];
    if (c >= 0x20 && c < 0x7f) cur.push(c);
    else { if (cur.length >= 3) s.add(Buffer.from(cur).toString('latin1')); cur = []; }
  }
  if (cur.length >= 3) s.add(Buffer.from(cur).toString('latin1'));
  return s;
}

// 6 个可疑 skin：检查它们的行 draw 是否都在该 skin 的 moc3 里
const suspects = ['ankeleiqi_3', 'aersasi_2', 'jinluhao_2', 'jinluhao_3', 'wuerlixi_3', 'yingxianzuo_3'];
console.log('=== 判据：导出 skin 里的 draw，是否存在于该 skin 的 moc3 ===');
console.log('（若"混入"的 draw 也在本模型 moc3 里 ⇒ 归这里是正确的）\n');

for (const sk of suspects) {
  const mn = moc3Names(sk);
  if (!mn) { console.log(sk + ': moc3 缺失'); continue; }
  const rows = (exp[sk] || []).filter(r => r.draw);
  let inMoc3 = 0, notIn = 0;
  const notInList = [];
  for (const r of rows) {
    if (mn.has(r.draw)) inMoc3++;
    else { notIn++; if (notInList.length < 4) notInList.push(r.draw); }
  }
  console.log(sk.padEnd(16) + ' 有 draw 的行 ' + String(rows.length).padEnd(4) +
              ' 在模型里 ' + String(inMoc3).padEnd(4) +
              ' 不在 ' + notIn + (notInList.length ? '  例:' + notInList.join(',') : ''));
}
console.log();

// 重点：ankeleiqi_3 里那 18 个"脏"draw
const mnA = moc3Names('ankeleiqi_3');
const dirty = srows.filter(r => String(r.ship_skin_id) === '199041' && String(r.id).startsWith('199032'));
console.log('=== ankelelqi_3 模型里，199041 那 18 个"脏"行的 draw 存在性 ===');
let d1 = 0, d0 = 0;
for (const r of dirty) {
  const has = mnA.has(r.draw_able_name);
  if (has) d1++; else d0++;
  if (dirty.indexOf(r) < 6) {
    console.log('  ' + String(r.draw_able_name).padEnd(14) + ' 在 ankelelqi_3.moc3: ' + has);
  }
}
console.log('  ⇒ 存在 ' + d1 + ' / 不存在 ' + d0);
console.log();
console.log('=== 结论 ===');
if (d1 === dirty.length) {
  console.log('✅ 全部 18 个 draw 都在 ankelelqi_3 的 moc3 里');
  console.log('   ⇒ 归到 ankelelqi_3 **正确**，不是串皮肤');
  console.log('   ⇒ 之前 audit_skin_crossmix.js 报的 32 行是**误判**（用 id 前缀众数反推 skin_id）');
} else {
  console.log('⚠️ 有 ' + d0 + ' 个 draw 不在模型里 ⇒ 可能真串了');
}
