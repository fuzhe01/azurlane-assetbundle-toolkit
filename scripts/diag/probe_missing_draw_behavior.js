// 「draw 名不在模型」时的页面行为核实
//
// 目的：确认这些行会不会**误命中别的区**（比"点不到"更糟）。
// 若 localHit 返回 null 且页面静默跳过 ⇒ 表现只是"这块点不动"，与原版游戏一致（模型就没这个区）。
// 若 fallback 到别的 draw ⇒ 会误触发，那才是必须修的缺陷。
const fs = require('fs'), path = require('path');
const ROOT = path.resolve(__dirname, '..', '..');
const MAP = JSON.parse(fs.readFileSync(path.join(ROOT, 'Output/gallery_v2/ship_l2d_map.json'), 'utf8'));

// 复刻页面 localHit 的判据：从 hitAreas（model3 HitAreas + 补全的 TouchDrag* drawable）里找
const L2D_DIR = path.join(ROOT, 'Output', 'Live2D');

function hitAreaSet(skin) {
  const p = path.join(L2D_DIR, skin, skin + '.model3.json');
  if (!fs.existsSync(p)) return new Set();
  try {
    const m = JSON.parse(fs.readFileSync(p, 'utf8'));
    return new Set((m.HitAreas || []).map(h => h && h.Id).filter(Boolean));
  } catch (e) { return new Set(); }
}

const targets = [
  ['buleisite_2', 'TouchIdle1'], ['bunao_3', 'TouchDrag2'], ['gaoxiong_7', 'TouchDrag21'],
  ['gezi_2', 'TouchDrag9'], ['guanghui_7', 'TouchDrag8'], ['mingji_2', 'TouchDrag5'],
  ['nabulesi_2', 'TouchDrag10'], ['sailimiye_2', 'TouchDrag1'], ['tianlangxing_5', 'TouchDrag20'],
];

console.log('=== 这些行在页面上会怎样 ===\n');
for (const [sk, draw] of targets) {
  const ha = hitAreaSet(sk);
  const inHA = ha.has(draw);
  // 同 skin 里有没有"名字相近"的区（可能被 fallback 命中）
  const near = [...ha].filter(n => n !== draw && n.toLowerCase().startsWith(draw.toLowerCase().slice(0, 8)));
  const rows = (MAP[sk] || []).filter(r => r.draw === draw);
  console.log(`${sk}/${draw}`);
  console.log(`  在 HitAreas: ${inHA}`);
  console.log(`  近似名(前8字符相同): ${near.length ? near.join(', ') : '(无)'}`);
  console.log(`  该 draw 的行数: ${rows.length}`);
  for (const r of rows) {
    console.log(`    kind=${r.kind} type=${(r.at && r.at.type) || 'null'} ` +
                `action=${JSON.stringify(r.action)} param=${JSON.stringify(r.param)}`);
  }
  console.log('');
}

// 关键判断：这些行有没有 action（有 action 才可能通过 fireTrigger 误播）
console.log('=== 误触风险（有 action 且会被 ACTION_MAP 收录的）===');
let risk = 0;
for (const [sk, draw] of targets) {
  const rows = (MAP[sk] || []).filter(r => r.draw === draw);
  for (const r of rows) {
    const inMap = (r.kind === 'action') && (r.action || r.action_list);
    if (inMap) {
      risk++;
      console.log(`  ⚠️ ${sk}/${draw}  kind=action action=${r.action} ⇒ 若被别处触发会误播`);
    }
  }
}
console.log(`\n误触风险行数: ${risk}`);
console.log('  ⇒ 但 localHit 命中不到这个 draw 时，onDown/onUp 都不会拿它做 am，');
console.log('    只有"点击坐标落在别的区"才会用别的区的行 ⇒ 不会误播这些 action。');