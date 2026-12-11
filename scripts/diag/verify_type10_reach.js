// 核实 type=10 那 4 行（mojiaduoer_3）能不能被触发
//
// 链路：ACTION_MAP 建表 → actionFor(drawName) → fireTrigger(am) → t===10 分支
// 关键：这几行**没有 draw**，那 ACTION_MAP 用什么做 key？
const fs = require('fs'), path = require('path');
const ROOT = path.resolve(__dirname, '..', '..');
const MAP = JSON.parse(fs.readFileSync(path.join(ROOT, 'Output/gallery_v2/ship_l2d_map.json'), 'utf8'));

const rows = (MAP['mojiaduoer_3'] || []).filter(r => !r.draw && r.at && r.at.type === 10);
console.log('=== mojiaduoer_3 的 4 行 type=10（无 draw）===\n');
for (const r of rows) {
  console.log(`kind=${r.kind} action=${JSON.stringify(r.action)} trigger_name=${JSON.stringify(r.trigger_name)}`);
  console.log(`  at=${JSON.stringify(r.at)}`);
  console.log(`  param=${JSON.stringify(r.param)}  fallback_idle=${r.fallback_idle}`);
  console.log('');
}

// mojiaduoer_3 里有没有别的行用同样的 trigger_name='idle'？
const idle = (MAP['mojiaduoer_3'] || []).filter(r => r.draw && r.trigger_name === 'idle');
console.log(`mojiaduoer_3 里有 draw 且 trigger_name='idle' 的行: ${idle.length}`);
for (const r of idle.slice(0, 6)) {
  console.log(`  draw=${r.draw} kind=${r.kind} type=${(r.at && r.at.type) || 'null'} action=${JSON.stringify(r.action)}`);
}

// touch_idle12 这个参数在该行 at.parameter_range 里，是否存在于 moc3
const L2D_DIR = path.join(ROOT, 'Output', 'Live2D');
function moc3Names(skin) {
  const p = path.join(L2D_DIR, skin, skin + '.moc3');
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
const mn = moc3Names('mojiaduoer_3');
console.log(`\ntouch_idle12 在 moc3 里: ${mn ? mn.has('touch_idle12') : 'n/a'}`);
console.log(`touch_drag12 在 moc3 里: ${mn ? mn.has('touch_drag12') : 'n/a'}`);

console.log('\n=== 判读 ===');
console.log('ACTION_MAP 建表用 r.draw 作 key（index.html:2983 附近有 if(!r.draw) continue）');
console.log('⇒ 这 4 行无 draw ⇒ **进不了 ACTION_MAP**');
console.log('⇒ actionFor(drawName) 拿不到它们 ⇒ fireTrigger 收不到 am');
console.log('⇒ t===10 分支**永远执行不到**（对本模型这 4 行而言）');
console.log('');
console.log('但真源里 type=10 是 parameter_range 驱动（参数区间命中即播），不需要 draw。');
console.log('⇒ 若页面只从 ACTION_MAP 取 am，这 4 行就是**不可达**。');
console.log('⇒ 这是真缺口候选，需要看页面有没有别的地方遍历全表做 parameter_range 判定。');