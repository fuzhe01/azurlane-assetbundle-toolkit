const fs = require('fs');
const src = JSON.parse(fs.readFileSync('inputs/azdata/ship_l2d.json', 'utf8'));
const srows = Array.isArray(src) ? src : Object.values(src);
const exp = JSON.parse(fs.readFileSync('Output/gallery_v2/ship_l2d_map.json', 'utf8'));

// id → 真源 skin
const id2skin = {};
for (const r of srows) if (r && r.id != null) id2skin[r.id] = String(r.ship_skin_id);

// 用众数推断每个 skey 的数字 id
const skey2num = {};
for (const skey of Object.keys(exp)) {
  const c = {};
  for (const r of (exp[skey] || [])) {
    const ts = id2skin[r.id];
    if (ts) c[ts] = (c[ts] || 0) + 1;
  }
  const keys = Object.keys(c).sort((a, b) => c[b] - c[a]);
  if (keys.length) skey2num[skey] = keys[0];
}
console.log('推断 skey→skin_id 样例:',
  Object.keys(skey2num).slice(0, 5).map(k => k + '→' + skey2num[k]).join('  '));

const mismatch = {};
const examples = {};
let total = 0, mixed = 0;
for (const skey of Object.keys(exp)) {
  const myid = skey2num[skey];
  if (!myid) continue;
  for (const r of (exp[skey] || [])) {
    total++;
    const ts = id2skin[r.id];
    if (ts && ts !== myid) {
      mixed++;
      const k = skey + ' ← skin ' + ts;
      mismatch[k] = (mismatch[k] || 0) + 1;
      if (!examples[k]) examples[k] = [];
      if (examples[k].length < 2) examples[k].push(r.id + '/' + r.draw + '/' + r.param);
    }
  }
}

console.log('\n=== 混入其它 skin 的行 ===');
const keys = Object.keys(mismatch).sort((a, b) => mismatch[b] - mismatch[a]);
for (const k of keys.slice(0, 25)) {
  console.log('  ' + k + ' : ' + mismatch[k] + ' 行   例: ' + examples[k].join(', '));
}
console.log('\n混入总数: ' + mixed + ' / 总行数 ' + total);
console.log(mixed ? '\n❌ 存在跨皮肤混入 ⇒ 导出器皮肤归属有缺陷' : '\n✅ 无跨皮肤混入');
