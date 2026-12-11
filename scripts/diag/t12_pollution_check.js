// 核对 type=12 全局并入的真实污染面（审核员 audit-t12 的判据）
// 用法: node scripts/diag/t12_pollution_check.js <l2d_trigger.js 路径> [标签]
const fs = require('fs'), vm = require('vm'), path = require('path');

const trig = process.argv[2];
const label = process.argv[3] || trig;

const src = fs.readFileSync(trig, 'utf8');
const g = {};
g.window = g; g.globalThis = g; g.performance = { now: () => 0 };
vm.createContext(g);
vm.runInContext(src, g);

const root = path.resolve(__dirname, '..', '..');
const d = JSON.parse(fs.readFileSync(path.join(root, 'Output/gallery_v2/ship_l2d_map.json'), 'utf8'));

let pollutedSkins = 0;
const injected = new Set();

for (const sk of Object.keys(d)) {
  const rows = d[sk];
  const gate = g.L2DTrigger.createGate({
    getSkinKey: () => sk, getRows: () => rows, getCore12: () => null,
    getGateEnable: () => null, getGateIgnore: () => null, getIdleIdx: () => null,
  });
  // 传一个**绝不可能是真实动作名**的字符串 ⇒ 只有「不看动作名」的代码才会注入
  const r = gate._gateSets('___NOT_AN_ACTION___');
  if (r.ignore && r.ignore.size) {
    pollutedSkins++;
    for (const x of r.ignore) injected.add(x);
  }
}

console.log(`[${label}]`);
console.log(`  被污染皮肤数 = ${pollutedSkins} / ${Object.keys(d).length}`);
console.log(`  注入名字数   = ${injected.size}`);
if (injected.size) {
  console.log(`  样例         = ${[...injected].slice(0, 12).join(', ')}`);
}
console.log(`  __l2ExtendN  = ${typeof g.__l2ExtendN === 'undefined' ? 'undefined' : g.__l2ExtendN}`);