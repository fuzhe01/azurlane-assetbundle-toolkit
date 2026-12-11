#!/usr/bin/env node
/**
 * probe_hit_coverage.js — 静态核对：目标 draw 在 HitAreas 里，且该行是否可达
 *
 * 目的（2026-12-12）：自检里 `__L2_SCREENOF` 对 `pizibao_2/TouchDrag10` 恒返回 null，
 * 而网格扫 `__l2LocalHitAll` 只覆盖 4~6 个区名（模型有 29 个 HitAreas）。
 * ⇒ 必须分清两种可能：
 *   (a) 该 draw 的几何在自检时刻不可用（仪器问题）
 *   (b) 该 draw 根本不在候选池（数据/HitAreas 问题）
 *
 * 本脚本只用**静态数据**回答「该 draw 在不在 HitAreas」，不碰浏览器。
 * 浏览器侧的证据由自检标题里的 allN/seenN 提供。
 *
 * 用法：node scripts/diag/probe_hit_coverage.js [skin]
 */
'use strict';
const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..', '..');
const L2D = path.join(ROOT, 'Output', 'Live2D');
const MAP = JSON.parse(fs.readFileSync(path.join(ROOT, 'Output/gallery_v2/ship_l2d_map.json'), 'utf8'));

const TARGETS = [
  ['pizibao_2', ['TouchDrag10', 'TouchDrag11', 'TouchDrag13', 'TouchDrag14']],
  ['beilaosenlin_2', ['TouchDrag9']],
];

function hitAreas(skin) {
  const p = path.join(L2D, skin, skin + '.model3.json');
  if (!fs.existsSync(p)) return null;
  const m = JSON.parse(fs.readFileSync(p, 'utf8'));
  return new Set((m.HitAreas || []).map(h => h && h.Id).filter(Boolean));
}

function main() {
  const only = process.argv[2] || null;
  let bad = 0;
  for (const [skin, draws] of TARGETS) {
    if (only && skin !== only) continue;
    const ha = hitAreas(skin);
    console.log(`\n### ${skin}  HitAreas=${ha ? ha.size : '缺失'}`);
    if (!ha) { bad++; continue; }
    for (const d of draws) {
      const inHA = ha.has(d);
      const rows = (MAP[skin] || []).filter(r => String(r.draw || '') === d);
      const tgt = rows.filter(r => {
        const at = r.at || {};
        return typeof at.target === 'number' && !at.down && !at.circle && !r.action && !r.action_list;
      });
      console.log(`  ${d}: inHitAreas=${inHA} rows=${rows.length} 目标行=${tgt.length}` +
                  (tgt.length ? ` param=${tgt[0].param} target=${tgt[0].at.target} limit=${tgt[0].limit_time}` : ''));
      if (!inHA) bad++;
    }
  }
  console.log('\nVERDICT:', bad === 0
    ? '全部目标 draw 均在 HitAreas 内 ⇒ 取不到点是**运行时几何**问题，不是数据问题'
    : `有 ${bad} 处不在 HitAreas`);
  process.exit(bad === 0 ? 0 : 1);
}

main();