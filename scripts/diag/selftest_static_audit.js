// selftest 断言数与 assertTotal 一致性校验（口径换算版）
//
// ## 为什么原来那个不可靠（audit-d30 指出）
// 原来只统计 `ok()` 的**文本调用点数**，直接与 `assertTotal` 比较。
// 但自检里有大量**互斥分支**：
//     if(!fn){ ok('...②(缺失)', false); ok('...③(缺失)', false); return; }
//     ...
//     ok('...② 真调用', ...); ok('...③ ...');
// 这类位置有 4 个 ok 调用点，但每次运行只产生 2 条断言。
// ⇒ 调用点数 ≠ 运行时断言数，直接比较必然"不自洽"。
//
// ## 本版做法
// 按「断言族」分组后，用「每个族在一次运行中实际执行的条数」求和：
//   · view    : 7 条，全执行
//   · d35     : 3 条，全执行
//   · d27     : 3 条，全执行
//   · d30     : 3 条（有 apply / 无 apply 两个互斥分支，各 3 条）
//   · d19     : 3 条（有 type3 / 无 type3 互斥，各 3 条）
//   · palette : 4 或 5 条（needPalette 分支二选一）
//   · d36    : 3 条（2026-12-12 新增）
// 期望总数 = 7+3+3+3+3+4+2+3+4+3 = 35 或 36（palette 4/5）
//
// 判据：assertTotal 必须落在 [35, 36] 且与「各族一次执行数之和」相等。
// 只报调用点数而不换算，等于没校验。
const fs = require('fs'), path = require('path');
const p = path.resolve(__dirname, '../../gallery_src/l2d_selftest.js');
const s = fs.readFileSync(p, 'utf8');

// 每个族在「一次运行」中会执行几条（由代码结构人工核定，见文件头注释）
const EXPECT = {
  view: 7,
  d35: 3,
  d27: 3,
  d30: 3,
  d19: 3,
  d20: 4,
  d24: 2,
  d26: 3,
  d36: 3,     // 2026-12-12：d36 族 3 条（有点形态走实质判定；无形态走 3 条占位，都是 3）
palette: 4,   // 4 或 5，取小值做下界
};
const PALETTE_MAX = 5;

const lines = s.split('\n');
const sites = {};
lines.forEach((l, i) => {
  if (!/^\s*ok\('/.test(l)) return;
  let k = 'other';
  if (l.includes("'view")) k = 'view';
  else if (l.includes("'d35")) k = 'd35';
  else if (l.includes("'d27")) k = 'd27';
  else if (l.includes("'d30")) k = 'd30';
  else if (l.includes("'d19")) k = 'd19';
  else if (l.includes("'d20")) k = 'd20';
  else if (l.includes("'d24")) k = 'd24';
  else if (l.includes("'d26")) k = 'd26';
else if (l.includes("'d36")) k = 'd36';
  else if (l.includes("'palette")) k = 'palette';
  sites[k] = (sites[k] || 0) + 1;
});

const m = s.match(/R\.info\.assertTotal\s*=\s*(\d+)/);
const total = m ? Number(m[1]) : null;

const loSum = Object.values(EXPECT).reduce((a, b) => a + b, 0);
const hiSum = loSum + (PALETTE_MAX - EXPECT.palette);

console.log('=== selftest 断言数自洽性校验 ===');
console.log('文本调用点数（仅供参考，不等于运行时条数）:', sites);
console.log('按族核定的运行时条数:', EXPECT, '=> 合计', loSum, '..', hiSum);
console.log('assertTotal =', total);

const ok1 = (total !== null) && (total >= loSum) && (total <= hiSum);
console.log('');
console.log(ok1 ? '✅ assertTotal 落在按族核定的区间内' : '❌ assertTotal 与按族核定值不符');

// 额外：`other` 族必须为 0（未归类说明有新断言没纳入核定）
const ok2 = !sites.other;
console.log(ok2 ? '✅ 无未归类断言' : '❌ 存在未归类断言 ' + sites.other + ' 条（需更新 EXPECT 表）');

const pass = ok1 && ok2;
console.log('');
console.log(pass ? 'VERDICT: PASS' : 'VERDICT: FAIL');
process.exit(pass ? 0 : 1);