// A 组里那 10 行不带 state_sets 的逐行核实
//
// 构成：type=10 的 4 行（mojiaduoer_3，有 action）+ type=2 的 5 行（circle，有 target）+ 1 行
// 关键问题：**无 draw 但有 action/target** ⇒ 会不会被误触发？还是根本不可达？
const fs = require('fs'), path = require('path');
const ROOT = path.resolve(__dirname, '..', '..');
const MAP = JSON.parse(fs.readFileSync(path.join(ROOT, 'Output/gallery_v2/ship_l2d_map.json'), 'utf8'));
const L2D_DIR = path.join(ROOT, 'Output', 'Live2D');

function moc3Names(skin) {
  const p = path.join(L2D_DIR, skin, skin + '.moc3');
  if (!fs.existsSync(p)) return null;
  const buf = fs.readFileSync(p);
  const names = new Set();
  let cur = [];
  for (let i = 0; i < buf.length; i++) {
    const c = buf[i];
    if (c >= 0x20 && c < 0x7f) cur.push(c);
    else { if (cur.length >= 3) names.add(Buffer.from(cur).toString('latin1')); cur = []; }
  }
  if (cur.length >= 3) names.add(Buffer.from(cur).toString('latin1'));
  return names;
}

const out = [];
for (const sk of Object.keys(MAP)) {
  for (const r of (MAP[sk] || [])) {
    if (r.draw) continue;
    const t = r.at && r.at.type;
    if (t === 5 || t === 12 || r.kind === 'typed') continue;
    if (t === undefined) continue;
    const ss = r.state_sets && Object.keys(r.state_sets).length;
    if (ss) continue;                         // 只看不带 state_sets 的
    out.push({ sk, r, t });
  }
}

console.log(`=== A 组中不带 state_sets 的行：${out.length} 行 ===\n`);
for (const { sk, r, t } of out) {
  const mn = moc3Names(sk);
  const act = r.action ? String(r.action) : null;
  const actInMoc3 = act && mn ? mn.has(act) : null;
  console.log(`${sk}  type=${t}  kind=${r.kind}`);
  console.log(`  action=${JSON.stringify(r.action)}  action在moc3动作名里=${actInMoc3}`);
  console.log(`  at=${JSON.stringify(r.at)}`);
  console.log(`  circle=${JSON.stringify(r.circle)}  target=${JSON.stringify(r.target)}`);
  console.log(`  fallback_idle=${JSON.stringify(r.fallback_idle)}  trigger_name=${JSON.stringify(r.trigger_name)}`);
  console.log('');
}

console.log('=== 判读 ===');
console.log('· type=10（DRAG_ANIMATION_PLAY）：真源 :1215-1250 由「参数到达阈值」触发播动作，');
console.log('  不靠点击。无 draw 是正常的（它是参数监听型）。但需确认页面是否有对应实现路径。');
console.log('· type=2 + circle：circle 是圆形区，无 draw 时靠 at.circle 的坐标判定，');
console.log('  而页面 localHit 只从 hitAreas 取名字 ⇒ 这类无 draw 的 circle 行靠什么触发？需查。');