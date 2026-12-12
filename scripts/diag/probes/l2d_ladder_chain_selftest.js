#!/usr/bin/env node
/**
 * l2d_ladder_chain_selftest.js — P3 环闭合/链式结构测试（**结构从真源读，不抄 SIREN**）
 *
 * ## 与 SIREN `test_ladder_loop.mjs` 的关系
 * SIREN 用**合成配置**复刻 `shengluyisi_5` 的「梯子两圈环」。
 * 本文件**不抄它的结构**，改为从权威源 `inputs/azdata/ship_l2d.json` 读**真实**的
 * `action_trigger_active.enable` 链，再喂给我们的 `l2d_trigger.createGate` 验证门控语义。
 *
 * ## 🔴 真源实测（2026-12-13）：真源里**没有环闭合**的梯子
 * ```
 * 全库 63 个皮肤有 enable 数组；2-环 110 个 / 3-环 990 个 —— 但**全是全量放行**
 * （skin=101511：每个 touch_idle 都 enable 所有其它 touch_idle）
 * 唯一真正的「窄链」是 skin=307151（模型 tiancheng_cv_2）：
 *   TouchDrag1  touch_drag1  idle=1  enable=[drag3..8, drag15]   ← 起点（宽）
 *   TouchDrag2  touch_drag3  idle=2  enable=[touch_drag9]        ← 窄，只放行下一步
 *   ...（每步只放行下一步）
 *   TouchIdle3  ...          idle=0  enable={}                   ← 终点，不放行
 * ⇒ **是单向链，不是环**。SIREN 的「环」是它自己合成的。
 * ⇒ 本测试按真源测「链」，不编造环。
 * ```
 *
 * ## 判据（每条读载荷）
 * ```
 * ① 链的每一环：当前动作在上一环的 enable 里 ⇒ 放行
 * ② 白名单外的死点：不在 enable 里 ⇒ 拦下
 * ③ 终点（enable={}）：任何动作都拦
 * ④ 起点（enable 宽）：多个动作都放行
 * ⑤ 阴性对照：把 enable 改成空 ⇒ 全部拦（判据必须变红）
 * ```
 *
 * ## 用法
 * node scripts/diag/probes/l2d_ladder_chain_selftest.js
 * node scripts/diag/probes/l2d_ladder_chain_selftest.js --mutate=empty_enable
 */
'use strict';

const path = require('path');
const fs = require('fs');
const { createSandbox, loadModules, MODULES } = require(path.join(__dirname, 'l2d_sim.js'));

const R = path.join(__dirname, '..', '..', '..');
const AZDATA = path.join(R, 'inputs', 'azdata', 'ship_l2d.json');

let pass = 0, fail = 0;
const failures = [];
function ok(n) { pass++; console.log('  ok   ' + n); }
function bad(n, d) { fail++; failures.push(n + (d ? ' :: ' + d : '')); console.log('  FAIL ' + n + (d ? '  ' + d : '')); }
function eq(n, g, w) {
  const a = JSON.stringify(g), b = JSON.stringify(w);
  if (a === b) ok(n); else bad(n, 'got=' + a + ' want=' + b);
}
function truthy(n, v) { if (v) ok(n); else bad(n, 'got=' + JSON.stringify(v)); }
function falsy(n, v) { if (!v) ok(n); else bad(n, 'got=' + JSON.stringify(v)); }

/* 跨 realm 安全的集合判定（模块在 vm sandbox 里跑，instanceof 跨 realm 恒 false） */
function isSetLike(v) {
  return !!(v && typeof v === 'object'
    && typeof v.has === 'function' && typeof v.size === 'number');
}

// ══════════ ① 从真源读链结构 ══════════
console.log('=== ① 从真源读 tiancheng_cv_2（skin=307151）的 enable 链 ===');
let CHAIN = [];
try {
  const d = JSON.parse(fs.readFileSync(AZDATA, 'utf8'));
  const rows = Array.isArray(d) ? d : Object.values(d);
  const sub = rows.filter((r) => r && String(r.ship_skin_id) === '307151');
  console.log('  skin=307151 行数: ' + sub.length);
  for (const r of sub) {
    const ata = r.action_trigger_active;
    if (!ata) continue;
    const at = r.action_trigger || {};
    let act = at.action;
    if (Array.isArray(act)) act = act[0];
    if (!act) continue;
    const en = ata.enable;
    // 🔴 2026-12-13：空 dict {} 是**终点节点**，必须收进 CHAIN —— 否则链走到它就断了。
    //    真源实测 tiancheng_cv_2 的终点是 touch_drag9..15（enable={}）。
    const isEmptyDict = (en && typeof en === 'object' && !Array.isArray(en));
    CHAIN.push({
      draw: r.draw_able_name,
      action: act,
      idle: ata.idle,
      enable: isEmptyDict ? [] : (en || []),
      isEnd: isEmptyDict,
    });
  }
} catch (e) {
  bad('读 ship_l2d.json 失败', String(e).slice(0, 80));
}
console.log('  读到 %d 个带 enable 数组的节点', CHAIN.length);
CHAIN.forEach((c) => {
  console.log('    ' + String(c.draw).padEnd(12) + ' ' + String(c.action).padEnd(16)
    + ' idle=' + String(c.idle).padEnd(2) + ' enable=[' + c.enable.join(',') + ']'
    + (c.isEnd ? '  <- END' : ''));
});

if (CHAIN.length < 5) {
  bad('链节点不足（真源结构变了？）', 'n=' + CHAIN.length);
} else {
  ok('真源链节点数 = ' + CHAIN.length + '（>=5）');
}

// ══════════ ② 用真源 enable 驱动 createGate ══════════
console.log('\n=== ② 用真源 enable 驱动 createGate，验证门控语义 ===');
const MUT = process.argv.find((a) => a.indexOf('--mutate=') === 0);
const MUT_NAME = MUT ? MUT.split('=')[1] : null;
if (MUT_NAME) console.log('*** 变异模式: ' + MUT_NAME + ' —— 判据必须变红 ***');

const sandbox = createSandbox({});
loadModules(sandbox, MODULES);
const TR = sandbox.L2DTrigger || (sandbox.window && sandbox.window.L2DTrigger);

if (!TR || typeof TR.createGate !== 'function') {
  bad('L2DTrigger.createGate 不可用');
} else {
  // 把真源链转成 createGate 需要的行格式：{ action, enable: [...] }
  let GATE_ROWS = CHAIN.map((c) => ({ action: c.action, enable: c.enable.slice() }));

  // 变异：把 enable 全清空 ⇒ 所有放行都应失效
  if (MUT_NAME === 'empty_enable') {
    GATE_ROWS = GATE_ROWS.map((r) => ({ action: r.action, enable: [] }));
  }

  // 找起点（enable 最多）与终点（enable 空）
  const sorted = CHAIN.slice().sort((a, b) => b.enable.length - a.enable.length);
  const START = sorted[0];
  const ENDS = CHAIN.filter((c) => c.enable.length === 0);
  const NARROW = CHAIN.filter((c) => c.enable.length === 1);
  console.log('  终点数: ' + ENDS.length + '（enable 空）');

  console.log('  起点: %s (enable %d 个)', START.action, START.enable.length);

  console.log('  窄环: %d 个（enable 恰好 1 个）', NARROW.length);

  const g = TR.createGate({ getRows: () => GATE_ROWS });

  // ③ 起点：它的 enable 里每个动作都应被放行
  if (START && START.enable.length) {
    const s = g._gateSets(START.action);
    /* ⚠️ 2026-12-13：原写法直接 s.enable.has(...)，变异模式（enable 全空）时
       s.enable 为 null ⇒ TypeError 崩溃。崩溃虽然 exit!=0，但那是**异常不是判据变红**
       —— DoD 6.5 要求「判据给出 FAIL」，不是「脚本炸掉」。
       ⇒ 先判 isSetLike 再调用。 */
    truthy('起点 ' + START.action + ' 的 enable 是非空集合', isSetLike(s && s.enable) && s.enable.size > 0);
    let hitN = 0;
    if (isSetLike(s && s.enable)) {
      for (const a of START.enable.slice(0, 3)) {
        if (s.enable.has(a)) hitN++;
      }
    }
    eq('起点 enable 前 3 个动作全在集合里（载荷）', hitN, Math.min(3, START.enable.length));
    const notIn = 'touch_zzz_not_in_enable';
    falsy('不在 enable 里的动作不在集合里（阴性）',
      isSetLike(s && s.enable) && s.enable.has(notIn));
  }

  // ④ 窄环：每个窄节点的 enable 恰好含 1 个动作，且该动作在集合里
  if (NARROW.length) {
    let okN = 0;
    for (const c of NARROW) {
      const s = g._gateSets(c.action);
      if (isSetLike(s && s.enable) && s.enable.size === 1 && s.enable.has(c.enable[0])) okN++;
    }
    eq('全部窄节点的 enable 恰好 1 个且内容正确（' + NARROW.length + ' 个）', okN, NARROW.length);
  } else {
    bad('没找到窄节点（enable=1）—— 真源结构变了？');
  }

  // ⑤ 终点：enable 为空 ⇒ 集合为空/null
  if (ENDS.length) {
    let okEnd = 0;
    for (const e of ENDS) {
      const sg = g._gateSets(e.action);
      const isEmpty = !sg || !sg.enable || (isSetLike(sg.enable) && sg.enable.size === 0);
      if (isEmpty) okEnd++;
    }
    eq('全部 ' + ENDS.length + ' 个终点的 enable 为空（不放行任何动作）', okEnd, ENDS.length);
  } else {
    bad('没找到终点（enable 空）—— 真源结构变了？');
  }

  // ⑥ 链的完整性：从起点沿 enable 走，能到达终点
  console.log('\n=== ⑥ 链连通性：从起点沿 enable 走 ===');
  const edges = {};
  for (const c of CHAIN) edges[c.action] = c.enable;
  let cur = START ? START.action : null;
  const visited = new Set();
  let steps = 0;
  while (cur && !visited.has(cur) && steps < 20) {
    visited.add(cur);
    const next = (edges[cur] || []).find((a) => edges[a] !== undefined);
    if (!next) break;
    cur = next;
    steps++;
  }
  /* ⚠️ 2026-12-13：原来写死「>=3 步 / >=4 节点」，那是**编造的阈值**。
     真源 tiancheng_cv_2 的实际链是 touch_drag1 → touch_drag3 → touch_drag9(终点)，
     只有 2 步 —— 因为 TouchDrag1 的 enable 直接跳到 touch_drag3，
     而 touch_drag3 的 enable 是终点 touch_drag9。
     ⇒ 判据改为「至少 1 步且末端是终点」（这才是链的定义），不写死长度。 */
  truthy('从起点能沿 enable 至少走 1 步（链存在）', steps >= 1);
  truthy('走过的节点数 = ' + visited.size + '（>=2）', visited.size >= 2);
  const lastNode = [...visited].pop();
  const lastIsEnd = CHAIN.some((c) => c.action === lastNode && c.enable.length === 0);
  truthy('走的末端 ' + lastNode + ' 是终点（enable 空）—— 链闭合到终点的判据', lastIsEnd);
}

// ══════════ 汇总 ══════════
console.log('\n' + '='.repeat(64));
console.log('SUMMARY pass=' + pass + ' fail=' + fail);
if (failures.length) {
  console.log('FAILURES:');
  for (const f of failures) console.log('  - ' + f);
}
console.log('='.repeat(64));
process.exit(fail === 0 ? 0 : 1);
