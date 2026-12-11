const fs = require('fs');
const MAP = JSON.parse(fs.readFileSync('Output/gallery_v2/ship_l2d_map.json', 'utf8'));

// 统计无 draw 行里各字段的存在情况
let n = 0;
const fields = {};
const samples = [];
for (const sk of Object.keys(MAP)) {
  for (const r of (MAP[sk] || [])) {
    if (r.draw) continue;
    n++;
    for (const k of Object.keys(r)) fields[k] = (fields[k] || 0) + 1;
    if (samples.length < 3) samples.push({ sk, keys: Object.keys(r) });
  }
}
console.log('无 draw 行总数:', n);
console.log('\n字段出现频次:');
Object.keys(fields).sort((a, b) => fields[b] - fields[a]).forEach(k =>
  console.log('  ' + k.padEnd(22) + fields[k]));

console.log('\n样本 1 的字段:', JSON.stringify(samples[0]));
console.log();
console.log('=== 关键：react_pos / gyro / state_sets 在导出地图里存在吗 ===');
['react_pos_x', 'react_pos_y', 'reactX', 'reactY', 'gyro', 'gyro_x', 'state_sets', 'react'].forEach(k => {
  console.log('  ' + k.padEnd(14) + (fields[k] || 0));
});
