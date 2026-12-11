#!/usr/bin/env node
/**
 * verify_11_rows_valuechain.js — 剩余 11 行不可达的取值链 + 库级候选面（DoD 6.6）
 *
 * ## 为什么先写这个
 * AGENTS.md 6.6：任何要消费某份数据的新逻辑，落笔写页面代码之前，先写纯静态脚本
 * 把取值链跑通并打印每一级的实际值。本脚本就是那条链的长期回归判据。
 *
 * ## 回答三个问题
 * A. 那 11 行逐行：字段链各级取到什么 → 按真源判「真可达 / 真源无效 / 已有实现」
 * B. 库级：`at.target` 数字但无 action/action_list 的行有多少？分别落在
 *    {有 down} / {有 circle} / {两者都无} —— 后者就是页面 ACTION_MAP 漏掉的集合
 * C. 既有缺陷候选：`_applyDownTarget` 对 `revert<=0` 的行仍按 150ms 回弹，
 *    而真源 `checkReset:928` 只在 setParameterRevert(:283 `revert>0`) 设过
 *    parameterToStart 时才回弹 ⇒ 统计受影响的 `down+target` 行数
 *
 * ## 真源锚点
 *   live2ddrag.lua:470-509   `elseif not actionTrigger.action` → setTargetValue(target)
 *   live2ddrag.lua:499-509   `if slot7 then setTargetValue(slot7) ...`
 *   live2ddrag.lua:1401-1440 checkClickAction：无 down ⇒ 松开且位移<30 且 <0.5s
 *   live2ddrag.lua:1332-1352 isActionTriggerAble：type==nil ⇒ false
 *   live2ddrag.lua:688-712  updateDrag：无 offsetX/Y ⇒ 直接 return（不写参数）
 *   live2ddrag.lua:662-663  updateParameterUpdateFlag 的 else ⇒ _parameterUpdateFlag=false
 *   live2ddrag.lua:283-287  setParameterRevert：revert>0 才设 parameterToStart
 *   live2ddrag.lua:927-955  checkReset：无 parameterToStart 则永不回弹
 *   live2dpainting.lua:44-59 DRAG_* 常量（2=CLICK_ACTION 7=LISTENER 13=WITH_PARAMETER_MOVE 15=XIAQI）
 *
 * 退出码：0 = 全部判定与真源一致（无未知项）；1 = 有行落不进任何类别。
 */
'use strict';
const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..', '..');
const MAP = JSON.parse(fs.readFileSync(path.join(ROOT, 'Output/gallery_v2/ship_l2d_map.json'), 'utf8'));

/* ── 那 11 行（由 dump_11_unreachable.js 得出）── */
const ELEVEN = [
  ['beilaosenlin_2', 'TouchDrag9',  'draw-ok-but-no-entry'],
  ['beilaosenlin_2', 'TouchDrag11', 'draw-ok-but-no-entry'],
  ['guandao_2',      'TouchDrag1',  'draw-ok-but-no-entry'],
  ['ougen_8',        '',            'no-draw-and-not-passive'],
  ['pizibao_2',      'TouchDrag10', 'draw-ok-but-no-entry'],
  ['pizibao_2',      'TouchDrag11', 'draw-ok-but-no-entry'],
  ['pizibao_2',      'TouchDrag13', 'draw-ok-but-no-entry'],
  ['pizibao_2',      'TouchDrag14', 'draw-ok-but-no-entry'],
  ['xiafei_4',       'TouchDrag9',  'draw-ok-but-no-entry'],
  ['yuekechengii_3', 'TouchDrag6',  'draw-ok-but-no-entry'],
  ['yuekechengii_3', 'TouchDrag7',  'draw-ok-but-no-entry'],
];

const num = (v) => (typeof v === 'number' && isFinite(v)) ? v : null;

/* 逐行按真源判（每一类的依据都写在 anchor 里） */
function judgeTrueSource(r) {
  const at = r.at || {};
  const type = num(at.type);
  const hasAction = !!r.action;
  const hasList = !!r.action_list;
  const hasTarget = num(at.target) !== null;
  const hasDown = !!at.down;
  const hasCircle = !!at.circle;
  const hasOff = num(r.offset_x) !== null || num(r.offset_y) !== null
                 || num(r['offset_x']) !== null;
  const hi = (k) => Object.prototype.hasOwnProperty.call(r, k);

  // 1) type==nil ⇒ isActionTriggerAble 恒 false（:1332-1335）
  if (type === null) {
    // 且无 offset ⇒ updateDrag 早退（:689）；且 flag=false（:662-663）
    if (!hi('offset_x') && !hi('offset_y')) {
      return { verdict: 'true-source-inert', anchor: 'live2ddrag.lua:1333 + :689 + :663',
               note: 'type==nil ⇒ 动作不可触发；无 offset ⇒ 拖动早退；flag=false ⇒ 不写参' };
    }
    return { verdict: 'unknown', anchor: 'type==nil 但有 offset', note: '' };
  }

  // 2) 无 action 且无 action_list ⇒ :470 分支：有 target 就在 APPLY 时 setTargetValue
  if (!hasAction && !hasList && hasTarget) {
    // 到达 APPLY 需要该 type 的触发条件。type=2 走 checkClickAction（:1022-1027）
    if (type === 2) {
      return {
        verdict: 'real-gap',
        anchor: 'live2ddrag.lua:470-509 + :1022-1027 + :1401-1440',
        note: hasDown ? '按下即写 target' : '松开且位移<30px、<0.5s 才写 target',
      };
    }
    return { verdict: 'real-gap-ish(type-dep)', anchor: 'live2ddrag.lua:470-509',
             note: 'type=' + type + ' 的触发条件需单独核' };
  }

  // 3) type=7 LISTENER ⇒ 由参数/事件变化驱动，:1109-1112 不看 _active
  if (type === 7) {
    const hasSs = !!(r.state_sets && Object.keys(r.state_sets).length);
    const hasLd = !!(r.listener_data && r.listener_data.change);
    if (hasSs || hasLd) {
      return { verdict: 'already-implemented', anchor: 'live2ddrag.lua:1109-1112 + index.html:5276-5310 / :5594',
               note: 'listener 由 ' + (hasSs ? 'state_sets' : 'listener_data') + ' 驱动，不看 draw' };
    }
    return { verdict: 'unknown', anchor: 'type=7 但既无 state_sets 又无 listener_data', note: '' };
  }

  // 4) type=13 WITH_PARAMETER_MOVE ⇒ 跟随另一参数（:1179-1206），无需自身入口
  if (type === 13) {
    return { verdict: 'already-implemented', anchor: 'live2ddrag.lua:1179-1206',
             note: 'type13 是「按 rate 跟随 at.parameter」的从动行；可达性由同 draw 的 drag 行提供' };
  }

  return { verdict: 'unknown', anchor: 'type=' + type, note: '未归类' };
}

/* ── A. 11 行逐行 ── */
console.log('=== A. 剩余 11 行取值链 ===');
let unknown = 0;
for (const [sk, draw, why] of ELEVEN) {
  const rows = (MAP[sk] || []).filter(r => String(r.draw || '') === draw);
  console.log(`\n${sk} / ${draw || '(空 draw)'}  [audit why=${why}]  recs=${rows.length}`);
  if (!rows.length) { console.log('  ⚠️ 行表里找不到 —— 需要复核'); unknown++; continue; }
  let anyVerdict = null;
  for (let i = 0; i < rows.length; i++) {
    const r = rows[i];
    const at = r.at || {};
    const chain = {
      kind: r.kind, type: num(at.type),
      'has(at.action)': Object.prototype.hasOwnProperty.call(at, 'action'),
      'r.action': r.action, 'r.action_list': r.action_list ? 'yes' : undefined,
      'at.down': at.down, 'at.circle': at.circle,
      'at.target': num(at.target), 'at.target_focus': at.target_focus,
      'at.parameter': at.parameter,
      param: r.param, revert: r.revert,
      'has(offset_x)': Object.prototype.hasOwnProperty.call(r, 'offset_x'),
      'has(offset_y)': Object.prototype.hasOwnProperty.call(r, 'offset_y'),
      state_sets: r.state_sets, listener_type: r.listener_data && r.listener_data.type,
    };
    console.log('  rec#' + i + ' 链 = ' + JSON.stringify(chain));
    const v = judgeTrueSource(r);
    console.log('    ⇒ ' + v.verdict + '  [' + v.anchor + ']  ' + v.note);
    if (v.verdict === 'unknown') unknown++;
    if (!anyVerdict || v.verdict === 'real-gap') anyVerdict = v;
  }
  console.log('  ⇒ 该行最终归类: ' + (anyVerdict ? anyVerdict.verdict : 'already-implemented'));
}

/* ── B. 库级：at.target 数字 且 无 action/action_list ── */
console.log('\n=== B. 库级候选面（at.target 数字 + 无 action/action_list）===');
const buckets = { down: 0, circle: 0, neither: 0, both: 0 };
const detail = { neither: [], tp: {} };
let scanned = 0;
for (const sk of Object.keys(MAP)) {
  for (const r of (MAP[sk] || [])) {
    scanned++;
    const at = r.at || {};
    if (num(at.target) === null) continue;
    if (r.action || r.action_list) continue;
    const d = !!at.down, c = !!at.circle;
    const k = d && c ? 'both' : d ? 'down' : c ? 'circle' : 'neither';
    buckets[k]++;
    if (k === 'neither') {
      detail.neither.push({ sk, draw: r.draw, type: num(at.type), kind: r.kind, param: r.param, revert: r.revert, limit_time: r.limit_time });
      const t = num(at.type);
      detail.tp[t] = (detail.tp[t] || 0) + 1;
    }
  }
}
console.log('扫描行数 =', scanned);
console.log('分布 =', JSON.stringify(buckets));
console.log('  neither 的 type 分布 =', JSON.stringify(detail.tp));
console.log('  neither 明细：');
for (const x of detail.neither) console.log('    ' + JSON.stringify(x));

/* ── C. 既有缺陷候选：down+target 行的 revert<=0 ── */
console.log('\n=== C. 既有实现核对：down+target 行里 revert<=0 的（真源不回弹）===');
const C = [];
for (const sk of Object.keys(MAP)) {
  for (const r of (MAP[sk] || [])) {
    const at = r.at || {};
    if (num(at.target) === null) continue;
    if (!at.down) continue;
    if (r.action || r.action_list) continue;
    const rev = num(r.revert);
    if (rev === null || rev <= 0) C.push({ sk, draw: r.draw, revert: r.revert, target: at.target, param: r.param });
  }
}
console.log('数量 =', C.length);
for (const x of C) console.log('  ' + JSON.stringify(x));

console.log('\nVERDICT:', unknown === 0 ? 'A 全部归类完成' : `A 仍有 ${unknown} 个 unknown`);
process.exit(unknown === 0 ? 0 : 1);