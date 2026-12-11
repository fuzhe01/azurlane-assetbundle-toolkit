const fs = require('fs');
const exp = JSON.parse(fs.readFileSync('Output/gallery_v2/ship_l2d_map.json', 'utf8'));
const idx = JSON.parse(fs.readFileSync('Output/gallery_v2/index.json', 'utf8'));

// 从 index.json 取 skey → live2d 目录名
const l2dOf = {};
for (const s of (idx.ships || [])) {
  for (const sk of (s.skins || [])) {
    if (sk.key && sk.live2d) l2dOf[sk.key] = sk.live2d;
  }
}
console.log('=== 可疑 skin 的 index.json live2d 指向 ===');
for (const k of ['ankeleiqi_3', 'aersasi_2', 'jinluhao_2', 'jinluhao_3', 'wuerlixi_3', 'yingxianzuo_3']) {
  console.log('  ' + k.padEnd(16) + ' live2d=' + JSON.stringify(l2dOf[k]));
}
console.log();

// 检查这些 skin 的 live2d 目录是否存在、以及目录里的 model3 名字
console.log('=== 每个 skin 的行里 id 前缀分布（前4位即 skin 数字 id 前缀）===');
for (const k of ['ankeleiqi_3', 'aersasi_2', 'jinluhao_2', 'jinluhao_3', 'wuerlixi_3', 'yingxianzuo_3']) {
  const rows = exp[k] || [];
  const pref = {};
  for (const r of rows) {
    const p = String(r.id || '').slice(0, 4);
    pref[p] = (pref[p] || 0) + 1;
  }
  console.log('  ' + k.padEnd(16) + JSON.stringify(pref));
}
