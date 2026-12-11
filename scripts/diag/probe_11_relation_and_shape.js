#!/usr/bin/env node
/**
 * probe_11_relation_and_shape.js — 11 行的 relation / offset / 同 draw 兄弟行普查
 *
 * 目的：判「这行还有没有别的入口」。
 *   · relation.map / relation.xy ⇒ relDown 通道（index.html:202 判据）
 *   · offset_x / offset_y 非零   ⇒ DRAG_MAP 通道（kind=drag|dragable 且 param）
 *   · 同 draw 的其它行是否已占住某个入口
 *
 * 真源锚点：
 *   live2ddrag.lua:841-904 updateRelationValue —— relation 行按 drag_x/drag_y 读 offsetDragX
 *   live2ddrag.lua:1401-1440 checkClickAction —— type=2 无 down 时松开触发
 */
'use strict';
const fs = require('fs');
const path = require('path');
const ROOT = path.resolve(__dirname, '..', '..');
const MAP = JSON.parse(fs.readFileSync(path.join(ROOT, 'Output/gallery_v2/ship_l2d_map.json'), 'utf8'));

const ELEVEN = [
  ['beilaosenlin_2', 'TouchDrag9'], ['beilaosenlin_2', 'TouchDrag11'],
  ['guandao_2', 'TouchDrag1'], ['ougen_8', ''],
  ['pizibao_2', 'TouchDrag10'], ['pizibao_2', 'TouchDrag11'],
  ['pizibao_2', 'TouchDrag13'], ['pizibao_2', 'TouchDrag14'],
  ['xiafei_4', 'TouchDrag9'],
  ['yuekechengii_3', 'TouchDrag6'], ['yuekechengii_3', 'TouchDrag7'],
];

const has = (o, k) => Object.prototype.hasOwnProperty.call(o || {}, k);

for (const [sk, draw] of ELEVEN) {
  const rows = (MAP[sk] || []);
  const mine = rows.filter(r => String(r.draw || '') === draw);
  console.log(`\n### ${sk} / ${draw || '(空 draw)'}  同draw行=${mine.length}`);
  for (const r of mine) {
    const at = r.at || {};
    const ox = has(r, 'offset_x') ? r.offset_x : '(无)';
    const oy = has(r, 'offset_y') ? r.offset_y : '(无)';
    const rel = r.relation ? JSON.stringify(r.relation).slice(0, 120) : '(无)';
    console.log(`  kind=${r.kind} type=${at.type} offset_x=${ox} offset_y=${oy}`);
    console.log(`    relation=${rel}`);
    console.log(`    at=${JSON.stringify(at)}`);
  }
  // 该行是否已因 DRAG_MAP / STATE_TOGGLES / relDown 而可达
  const gates = mine.map(r => {
    const at = r.at || {};
    const ox = typeof r.offset_x === 'number' ? r.offset_x : 0;
    const oy = typeof r.offset_y === 'number' ? r.offset_y : 0;
    return {
      dragMap: (r.kind === 'drag' || r.dragable === true) && !!r.param && (ox !== 0 || oy !== 0),
      dragMapNoOffset: (r.kind === 'drag' || r.dragable === true) && !!r.param,
      stateToggles: r.kind === 'circle' && !!r.param,
      relDown: !!(r.relation && r.relation.xy),
      actionMap: !!r.action || !!r.action_list || !!(r.relation && r.relation.map)
                 || !!(at.down || at.circle) && typeof at.target === 'number',
    };
  });
  console.log('  已占住的入口：' + JSON.stringify(gates));
}

/* 库级：offset 非零的 drag 行里，有多少带 relation.map（说明「拖动→参数」是否靠 relation 落地） */
console.log('\n=== 库级：offset 非零行 × relation 覆盖 ===');
let offN = 0, offWithRel = 0, offNoRel = 0;
const noRelSample = [];
for (const sk of Object.keys(MAP)) {
  for (const r of (MAP[sk] || [])) {
    const ox = typeof r.offset_x === 'number' ? r.offset_x : 0;
    const oy = typeof r.offset_y === 'number' ? r.offset_y : 0;
    if (ox === 0 && oy === 0) continue;
    offN++;
    if (r.relation && r.relation.map) offWithRel++;
    else { offNoRel++; if (noRelSample.length < 5) noRelSample.push(`${sk}/${r.draw}`); }
  }
}
console.log(`offset 非零 = ${offN}；带 relation.map = ${offWithRel}；不带 = ${offNoRel}`);
console.log('不带 relation 的样例：', noRelSample.join(', '));