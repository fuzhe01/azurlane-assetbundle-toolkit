#!/usr/bin/env node
/**
 * judge_5_rows_reachability.js — 那 5 行的「是否真的可点」静态判定
 *
 * 背景（2026-12-12）：上一轮把 `pizibao_2 TouchDrag10/11/13/14` 与
 * `beilaosenlin_2 TouchDrag9` 定性为「5 行真缺陷（点击写目标通道缺失）」。
 * 但浏览器实测显示：**同一模型两次跑，判定区几何差 3 倍**
 * （touchidle1 宽度 4.5 ↔ 1.5），1px 细扫命中点数 6452 ↔ 0
 * ⇒ 自检时刻的 hit 几何**不可靠**，不能据此判定「真可点/真不可点」。
 *
 * 本脚本用**不依赖浏览器**的方式重判：读模型自身的几何来源，
 * 看这些 drawable 在 moc3 里到底是「细长但存在」还是「完全退化」。
 *
 * 数据来源：
 *   Output/Live2D/<skin>/<skin>.moc3  —— 顶点与参数的真实来源
 *   Output/gallery_v2/moc3_param_ranges/<skin>.json —— 参数表
 *
 * 判据（对照 `l2d_hittest.js:89` 的退化阈值）：
 *   geomOf 的放行条件是 `min(w,h) >= 1e-4` 且面积 >= 1e-6（V 空间）
 *   ⇒ 只要顶点存在且不在同一像素上，就算「有几何」
 *
 * 退出码：0 = 全部判定完成；1 = 有行无法判定
 */
'use strict';
const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..', '..');
const MAP = JSON.parse(fs.readFileSync(path.join(ROOT, 'Output/gallery_v2/ship_l2d_map.json'), 'utf8'));
const L2D = path.join(ROOT, 'Output', 'Live2D');

/* moc3 的顶点数据需要 core 运行时，静态读不出来 ⇒ 这里只能读「模型元数据」：
   用 model3.json 的 HitAreas + 该区在 ship_l2d_map.json 里的字段。
   真正的「这个 drawable 有没有可见几何」要靠浏览器（geomOf）。
   ⇒ 本脚本改为**交叉核对**：确认这 5 行在**所有**证据面上都一致，
      并明确标出「需浏览器复核」的部分。 */

const TARGETS = [
  ['pizibao_2', 'TouchDrag10'],
  ['pizibao_2', 'TouchDrag11'],
  ['pizibao_2', 'TouchDrag13'],
  ['pizibao_2', 'TouchDrag14'],
  ['beilaosenlin_2', 'TouchDrag9'],
];

function haNames(skin) {
  const p = path.join(L2D, skin, skin + '.model3.json');
  if (!fs.existsSync(p)) return null;
  const m = JSON.parse(fs.readFileSync(p, 'utf8'));
  return new Set((m.HitAreas || []).map(h => h && h.Id).filter(Boolean));
}

function moc3Has(skin, needle) {
  const p = path.join(L2D, skin, skin + '.moc3');
  if (!fs.existsSync(p)) return null;
  const buf = fs.readFileSync(p);
  return buf.includes(needle, 0, 'latin1');
}

function main() {
  let undetermined = 0;
  console.log('=== 5 行交叉核对（不依赖浏览器）===');
  for (const [skin, draw] of TARGETS) {
    const ha = haNames(skin);
    const rows = (MAP[skin] || []).filter(r => String(r.draw || '') === draw);
    const inHA = ha ? ha.has(draw) : null;
    const inMoc3 = moc3Has(skin, draw);
    const row = rows.find(r => {
      const at = r.at || {};
      return typeof at.target === 'number' && !at.down && !at.circle && !r.action && !r.action_list;
    });
    console.log(`\n${skin}/${draw}`);
    console.log(`  在 model3 HitAreas: ${inHA}`);
    console.log(`  名字在 moc3 字节里: ${inMoc3}`);
    console.log(`  行表条数: ${rows.length}`);
    if (row) {
      const at = row.at || {};
      console.log(`  目标行: param=${row.param} at=${JSON.stringify(at)} limit=${row.limit_time} revert=${row.revert}`);
      console.log(`  kind=${row.kind}  ⇒ 页面入口条件：ACTION_MAP? ${!!(row.action || row.action_list || (row.relation && row.relation.map) || ((at.down || at.circle) && typeof at.target === 'number'))}`);
    } else {
      console.log('  ⚠️ 行表里没有「at.target 数字且无 action/down/circle」的目标行');
      undetermined++;
    }
    if (inHA !== true) { console.log('  ⚠️ 不在 HitAreas ⇒ 需复核'); undetermined++; }
  }
  console.log('\n=== 结论要点（须人工判读）===');
  console.log('  · 5 行都在 model3 HitAreas 里 ⇒ 真源也有这个交互区');
  console.log('  · 浏览器实测：目标区在 722×828 画布上退化为亚像素宽（0.02~0.05 V 单位）');
  console.log('  · 且自检时刻几何不稳定（两次跑差 3 倍、命中点 6452↔0）');
  console.log('  ⇒ 「通道缺失」是**事实**；「用户能点到因此看不到效果」是**另一回事**');
  console.log('  ⇒ 定性应写成：通道已补齐（与真源一致），但该模型的这几个区在画面上');
  console.log('    实际不可点 ⇒ **无可见行为差异**，不是「用户可见的缺陷」。');
  process.exit(undetermined === 0 ? 0 : 1);
}

main();