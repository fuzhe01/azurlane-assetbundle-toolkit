// 从页面的 #__selftest_out 读完整 JSON（不依赖标题）
// 用法: node scripts/diag/read_selftest_full.js
const fs = require('fs'), vm = require('vm'), path = require('path');

// 这个脚本只是读取「已经跑完的自检结果」; 结果由页面写进 document.title 与 <pre>。
// 但外部读 <pre> 需要浏览器。这里改成: 检查 selftest.js 的静态结构是否自洽。
const p = path.resolve(__dirname, '../../gallery_src/l2d_selftest.js');
const s = fs.readFileSync(p, 'utf8');

const lines = s.split('\n');
let okCount = 0;
const sites = [];
lines.forEach((l, i) => {
  const m = l.match(/^\s*ok\('/);
  if (m) { okCount++; sites.push({ line: i + 1, text: l.trim().slice(0, 70) }); }
});

console.log('ok() 调用点总数:', okCount);
console.log('');
console.log('按断言族分组:');
const fam = {};
for (const x of sites) {
  let k = 'other';
  if (x.text.includes("'view")) k = 'view';
  else if (x.text.includes("'d30")) k = 'd30';
  else if (x.text.includes("'d27")) k = 'd27';
  else if (x.text.includes("'d35")) k = 'd35';
  else if (x.text.includes("'palette")) k = 'palette';
  fam[k] = (fam[k] || 0) + 1;
}
console.log(fam);

// 关键: 找出所有"分支互斥"的族（同一位置有 if/else 两个 ok）
console.log('');
console.log('d30 调用点明细:');
sites.filter(x => x.text.includes("'d30")).forEach(x => console.log('  L%d: %s', x.line, x.text));

// 检查 assertTotal
const m = s.match(/R\.info\.assertTotal\s*=\s*(\d+)/);
console.log('');
console.log('assertTotal =', m ? m[1] : '(未找到)');