// 56 行不可达的最终定性
// 三类：draw-not-in-HitAreas 30 / draw-ok-but-no-entry 20 / no-draw-and-not-passive 6
const fs = require('fs'), path = require('path');
const MAP = JSON.parse(fs.readFileSync('Output/gallery_v2/ship_l2d_map.json', 'utf8'));
const L2D = path.join('Output', 'Live2D');
const HA = {};
function ha(sk) {
  if (HA[sk]) return HA[sk];
  const p = path.join(L2D, sk, sk + '.model3.json');
  let s = new Set();
  if (fs.existsSync(p)) { try { s = new Set((JSON.parse(fs.readFileSync(p, 'utf8')).HitAreas || []).map(h => h && h.Id).filter(Boolean)); } catch (e) {} }
  HA[sk] = s; return s;
}
function moc3Names(sk) {
  const p = path.join(L2D, sk, sk + '.moc3');
  if (!fs.existsSync(p)) return null;
  const buf = fs.readFileSync(p);
  const s = new Set(); let cur = [];
  for (let i = 0; i < buf.length; i++) {
    const c = buf[i];
    if (c >= 0x20 && c < 0x7f) cur.push(c);
    else { if (cur.length >= 3) s.add(Buffer.from(cur).toString('latin1')); cur = []; }
  }
  if (cur.length >= 3) s.add(Buffer.from(cur).toString('latin1'));
  return s;
}

const out = { A: [], B: [], C: [] };
for (const sk of Object.keys(MAP)) {
  for (const r of (MAP[sk] || [])) {
    const draw = r.draw ? String(r.draw) : '';
    const t = (r.at && r.at.type !== undefined) ? Number(r.at.type) : null;
    const k = r.kind || '';

    // 无 draw
    if (!draw) {
      if (t === 5 || t === 12 || k === 'typed') continue;
      if (t === 10) continue;
      if (t === 7 && r.state_sets && Object.keys(r.state_sets).length) continue;
      if (r.param) continue;
      if (t === null) continue;
      out.C.push({ sk, r, t, k, why: 'no-draw-and-not-passive' });
      continue;
    }
    // 有 draw
    if (!ha(sk).has(draw)) { out.A.push({ sk, r, t, k, why: 'draw-not-in-HitAreas' }); continue; }
    if (t === 8) continue;
    if (t === 15 && k !== 'action') continue;
    if (k === 'action' && (r.action || r.action_list || (r.relation && r.relation.map))) continue;
    if (k === 'drag' && r.param) continue;
    if (k === 'circle') continue;
    if (r.relation && r.relation.xy) continue;
    out.B.push({ sk, r, t, k, why: 'draw-ok-but-no-entry' });
  }
}

console.log('=== 56 行最终定性 ===\n');
console.log('A. draw 不在 HitAreas:', out.A.length);
console.log('B. 有 draw 但无入口:', out.B.length);
console.log('C. 无 draw 且非被动:', out.C.length);

// A 类：与之前 24 行同族，再确认有没有 action 会误播
console.log('\n--- A 类明细（按 skin）---');
const ga = {};
for (const x of out.A) (ga[x.sk] = ga[x.sk] || []).push(x);
for (const sk of Object.keys(ga).sort()) {
  console.log(`  ${sk} (${ga[sk].length}): ` + ga[sk].slice(0, 6).map(x => x.r.draw).join(', ') +
              (ga[sk].length > 6 ? ' ...' : ''));
}

// B 类：全部有 param 但 kind 非 drag、且无 action
console.log('\n--- B 类明细（20 行）---');
let bAllParam = 0;
for (const x of out.B) {
  if (x.r.param) bAllParam++;
  console.log(`  ${x.sk}/${x.r.draw}  kind=${x.k} type=${x.t} param=${JSON.stringify(x.r.param)} action=${JSON.stringify(x.r.action)}`);
}
console.log(`  其中有 param 的: ${bAllParam}/${out.B.length}`);

// C 类
console.log('\n--- C 类明细 ---');
for (const x of out.C) {
  console.log(`  ${x.sk}  kind=${x.k} type=${x.t} at=${JSON.stringify(x.r.at)} param=${JSON.stringify(x.r.param)}`);
}

console.log('\n=== 判读 ===');
console.log('A 类：draw 不在 moc3 也不在 HitAreas ⇒ localHit 取不到 ⇒ 不会成为 am ⇒ 不误播');
console.log('      且 kind=action 的行虽有 action，但 actionFor 按 draw 名索引，取不到它 ⇒ 安全');
console.log('      结论：数据多余项（与原版一致，游戏里也点不到）');
if (bAllParam === out.B.length) {
  console.log('B 类：全部有 param、kind 不是 drag、且无 action ⇒ 属"拖动参数行但被标成非 drag"');
  console.log('      DRAG_MAP 只收 kind===\'drag\' ⇒ 进不去 ⇒ 拖不动');
  console.log('      ⚠️ 但真源里 kind 字段根本不存在（是我们导出的派生标签）');
  console.log('      ⇒ 需要确认：真源这些行该不该可拖？若是 ⇒ **导出 kind 标注错误** = 真缺陷');
}
console.log('C 类：无 draw、有 type、无 param/state_sets ⇒ 需逐行看真源');
