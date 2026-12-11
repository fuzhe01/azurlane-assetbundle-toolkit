// D24(type=13) / D26(type=15) 取值链静态预检（AGENTS.md DoD 6.6）
//
// 真源：
//   type=13 DRAG_WITH_PARAMETER_MOVE  live2ddrag.lua:1179-1206
//     参数值接近 num（10% 容差）⇒ 播 action；离开则复位
//   type=15 DRAG_GAME_XIAQI          live2d.lua:359-398 + live2dextend.lua XiaQi 系列
//     井字棋：点击格 → 玩家落子 → AI 应手 → 查终局
const fs = require('fs'), path = require('path');
const ROOT = path.resolve(__dirname, '..', '..');
const MAP = JSON.parse(fs.readFileSync(path.join(ROOT, 'Output/gallery_v2/ship_l2d_map.json'), 'utf8'));

function scan(type) {
  const out = [];
  for (const sk of Object.keys(MAP)) {
    for (const r of (MAP[sk] || [])) {
      const at = r.at || {};
      if (Number(at.type) !== type) continue;
      out.push({ sk, r, at });
    }
  }
  return out;
}

console.log('=== D24 type=13 取值链 ===\n');
const t13 = scan(13);
console.log('① 行数:', t13.length, ' 皮肤:', [...new Set(t13.map(x => x.sk))].join(', '));
console.log('');
for (const { sk, r, at } of t13) {
  console.log(`② ${sk}/${r.draw || '(no-draw)'}`);
  console.log(`   kind=${r.kind}  draw=${JSON.stringify(r.draw)}`);
  for (const k of ['parameter', 'num', 'action', 'rate']) {
    console.log(`   at.${k}: hasOwn=${Object.prototype.hasOwnProperty.call(at, k)}  value=${JSON.stringify(at[k])}`);
  }
  console.log(`   row.param: hasOwn=${Object.prototype.hasOwnProperty.call(r, 'param')}  value=${JSON.stringify(r.param)}`);
  const pn = at.parameter;
  const want = at.num;
  const okPn = (typeof pn === 'string' && pn);
  const okWant = (typeof want === 'number' && isFinite(want));
  console.log(`   ⇒ 判定前提: parameter可用=${!!okPn} num可用=${!!okWant}  tol=±${okWant ? (Math.abs(want) * 0.1).toFixed(3) : 'n/a'}`);
  console.log('');
}

console.log('=== D26 type=15 取值链 ===\n');
const t15 = scan(15);
console.log('① 行数:', t15.length, ' 皮肤:', [...new Set(t15.map(x => x.sk))].join(', '));
const cells = t15.map(x => x.r.param || x.at.parameter).filter(Boolean);
console.log('② 格坐标参数:', JSON.stringify(cells));
console.log('③ 期望 9 格:', cells.length === 9 ? '✅ 齐' : `⚠️ 只有 ${cells.length} 个`);
const t16 = scan(16);
console.log('④ type=16（结果动作）行数:', t16.length, ' action:',
            JSON.stringify(t16.map(x => x.at.action || x.r.action)));

// 判据可行性
const ok13 = t13.length > 0 && t13.some(x => typeof x.at.parameter === 'string' && typeof x.at.num === 'number');
const ok15 = t15.length === 9 && t16.length > 0;
console.log('');
console.log('=== 判据可行性 ===');
console.log('type=13 可构造「接近/偏离」双态:', ok13 ? '✅' : '❌');
console.log('type=15 九格齐 + 有结果动作:', ok15 ? '✅' : '❌');
process.exit((ok13 && ok15) ? 0 : 1);