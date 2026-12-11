// 那 5 个「param 不在 moc3」的逐行核实
const fs = require('fs'), path = require('path');
const ROOT = path.resolve(__dirname, '..', '..');
const MAP = JSON.parse(fs.readFileSync(path.join(ROOT, 'Output/gallery_v2/ship_l2d_map.json'), 'utf8'));
const L2D_DIR = path.join(ROOT, 'Output', 'Live2D');

function moc3Names(skin) {
  const p = path.join(L2D_DIR, skin, skin + '.moc3');
  if (!fs.existsSync(p)) return null;
  const buf = fs.readFileSync(p);
  const names = new Set();
  let cur = [];
  for (let i = 0; i < buf.length; i++) {
    const c = buf[i];
    if (c >= 0x20 && c < 0x7f) cur.push(c);
    else { if (cur.length >= 3) names.add(Buffer.from(cur).toString('latin1')); cur = []; }
  }
  if (cur.length >= 3) names.add(Buffer.from(cur).toString('latin1'));
  return names;
}

const cases = [
  ['aersasi_3', 'Param153 '],
  ['fengyun_4', 'touchX'],
  ['fengyun_4', 'touchY'],
  ['jinluhao_3', 'ParamLowerBodyY'],
  ['sailimiye_2', 'Paramtouch_idle54'],
];

console.log('=== 5 个 param 不在 moc3 的行，逐个核实 ===\n');
for (const [sk, pn] of cases) {
  const mn = moc3Names(sk);
  const trimmed = pn.trim();
  console.log(`${sk}  param=${JSON.stringify(pn)}`);
  console.log(`  去掉首尾空格后: ${JSON.stringify(trimmed)}`);
  console.log(`  trim 后存在于 moc3: ${mn.has(trimmed)}`);
  // 找相近名
  const near = [...mn].filter(n => n.toLowerCase().startsWith(trimmed.toLowerCase().slice(0, 6))).slice(0, 6);
  console.log(`  相近名(前6字符): ${near.length ? near.join(', ') : '(无)'}`);
  // 该行在 map 里的完整内容
  const row = (MAP[sk] || []).find(r => !r.draw && r.param === pn);
  if (row) {
    console.log(`  行内容: kind=${row.kind} type=${(row.at && row.at.type) || 'null'} ` +
                `range=${JSON.stringify(row.range)} start=${row.start_value}`);
  }
  console.log('');
}

console.log('=== 判读 ===');
console.log('· aersasi_3 "Param153 " —— 尾随空格。trim 后是否存在于 moc3 见上。');
console.log('  若 trim 后存在 ⇒ 是导出时带了空格（数据瑕疵，但不影响"不是交互区"的结论）');
console.log('· fengyun_4 touchX/touchY —— 这两个是**标准全局触摸参数**（视线跟随），');
console.log('  真源里由 live2d.lua 的全局输入写，不靠点击；若该模型 moc3 没有这两个参数，');
console.log('  则这两行在游戏里也不会生效（参数不存在 ⇒ 写不进去）');
console.log('· jinluhao_3 ParamLowerBodyY —— 下半身 Y（物理/姿势）');
console.log('· sailimiye_2 Paramtouch_idle54 —— 参数名疑似拼错（Param + touch_idle54）');