#!/usr/bin/env node
/**
 * l2d_ladder_chain_selftest.js — P3 环闭合/链式结构测试（**结构从真源读，不抄 SIREN**）
 *
 * ## 与 SIREN `test_ladder_loop.mjs` 的关系
 * SIREN 用**合成配置**复刻 `shengluyisi_5` 的「梯子两圈环」。
 * 本文件**不抄它的结构**，改为从权威源 `inputs/azdata/ship_l2d.json` 读**真实**的
 * `action_trigger_active.enable` 链，再喂给我们的 `l2d_trigger.createGate` 验证门控语义。
 *
 * ## 🔴 真源实测（2026-12-13 审核后修正数字）
 * ```
 * 有 enable 键的皮肤 110 个 / 节点 2345 个
 * 全图环（去重后）：2-环 1723 / 3-环 12681  —— 但**全是宽 enable**
 * 窄子图（|enable| <= N）的 2-环：
 *   th<=1..7 → 0 个     ← 关键：窄链**无环**
 *   th<=8    → 9 个     （到 8 才开始出现）
 * skin=101511 的真实结构：14 节点，11 个 enable=[29 项]，3 个 enable=[]
 *   （不是「全量放行」那么极端，但 29 项仍是宽放行）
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
  /* 🔴 2026-12-13 审核指出：变异只清 GATE_ROWS 不清 CHAIN ⇒ ⑥ 连通性在变异下恒绿。
     ⇒ 变异必须**同时**作用于 CHAIN，让连通性断言也能响应。 */
  if (MUT_NAME === "empty_enable") {
    for (const c of CHAIN) c.enable = [];
    for (const c of CHAIN) c.isEnd = true;
  }
  const GATE_ROWS = CHAIN.map((c) => ({ action: c.action, enable: c.enable.slice() }));

  /* 🔴 2026-12-13 审核指出「判据自证」（关键缺陷）：
     原来 START/ENDS/NARROW 都从被变异的 CHAIN 派生 ⇒ 变异改了 CHAIN，
     期望值跟着漂移 ⇒ 断言恒绿（实测：把 touch_drag3 的 enable 改成 2 元素、
     把起点 7 降到 3，都仍 pass=9 fail=0）。
     ⇒ 期望值改为**写死常量**（真源实测值），变异后必须变红。
     真源实测（tiancheng_cv_2 / skin=307151，2026-12-13）：
       节点 14 个；起点 touch_drag1 的 enable = 7 项；
       窄节点（enable 恰好 1 项）6 个；终点（enable 空）7 个。 */
  const EXPECT = { nodes: 14, startEnable: 7, narrow: 6, ends: 7, startAction: "touch_drag1" };
  
  const sorted = CHAIN.slice().sort((a, b) => b.enable.length - a.enable.length);
  const START = sorted[0];
  const ENDS = CHAIN.filter((c) => c.enable.length === 0);
  const NARROW = CHAIN.filter((c) => c.enable.length === 1);
  
  // ★ 结构断言：全部对比**写死常量**（变异后必红）
  eq('真源链节点数 = ' + EXPECT.nodes, CHAIN.length, EXPECT.nodes);
  eq('起点是 ' + EXPECT.startAction, START && START.action, EXPECT.startAction);
  eq('起点 enable 项数 = ' + EXPECT.startEnable, START && START.enable.length, EXPECT.startEnable);
  eq('窄节点（enable 恰好 1）数 = ' + EXPECT.narrow, NARROW.length, EXPECT.narrow);
  eq('终点（enable 空）数 = ' + EXPECT.ends, ENDS.length, EXPECT.ends);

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

  /* 🔴 2026-12-13 审核指出：全程只调 _gateSets，**从未调 _gateBlocked**
     ⇒ 标题写的「放行/拦下」实际只验了集合内容，没验**裁决**。
     这里补真调 _gateBlocked(target) 的断言（读放行/拦下，不是集合大小）。
     依赖：getGateEnable/getGateIgnore 注入（l2d_trigger.js:123-124）。 */
  console.log('\n=== ⑤b _gateBlocked 真实裁决（放行/拦下）===');
  {
    let curEnable = null, curIgnore = null;
    const g2 = TR.createGate({
      getRows: () => GATE_ROWS,
      getGateEnable: () => curEnable,
      getGateIgnore: () => curIgnore,
    });
    const gStart = CHAIN.find((c) => c.action === EXPECT.startAction);
    const startEn = gStart ? gStart.enable : [];
    const narrowNode = CHAIN.find((c) => c.enable.length === 1);

    // ① 白名单放行：enable 含目标 ⇒ 不拦
    if (startEn.length) {
      curEnable = new Set(startEn); curIgnore = null;
      falsy('白名单含目标 ⇒ 放行（_gateBlocked=false）', g2._gateBlocked(startEn[0]));
      // ② 白名单外 ⇒ 拦
      truthy('白名单不含目标 ⇒ 拦下（_gateBlocked=true）', g2._gateBlocked('touch_zzz_not_in'));
    }
    // ③ 黑名单：ignore 含目标 ⇒ 拦
    curEnable = null; curIgnore = new Set(['touch_blocked_x']);
    truthy('黑名单含目标 ⇒ 拦下（_gateBlocked=true）', g2._gateBlocked('touch_blocked_x'));
    falsy('黑名单不含目标 ⇒ 放行', g2._gateBlocked('touch_other_y'));
    // ④ 两个都空 ⇒ 不拦（阴性对照）
    curEnable = null; curIgnore = null;
    falsy('enable/ignore 都空 ⇒ 不拦（阴性对照）', g2._gateBlocked('touch_anything'));
    // ⑤ 窄节点：它的 enable 只放行 1 个，其它都该拦
    if (narrowNode) {
      curEnable = new Set(narrowNode.enable); curIgnore = null;
      falsy('窄节点放行它的下一步', g2._gateBlocked(narrowNode.enable[0]));
      truthy('窄节点拦下其它动作', g2._gateBlocked('touch_drag999'));
    }
  }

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
