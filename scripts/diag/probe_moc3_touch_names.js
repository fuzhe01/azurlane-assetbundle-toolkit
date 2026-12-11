// 查看指定模型 moc3 里实际有哪些 Touch* 名字（判断是"完全没提取到"还是"名字不同"）
const fs = require('fs'), path = require('path');
const ROOT = path.resolve(__dirname, '..', '..');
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

const targets = ['buleisite_2', 'bunao_3', 'gaoxiong_7', 'gezi_2', 'guanghui_7',
                 'mingji_2', 'nabulesi_2', 'sailimiye_2', 'tianlangxing_5'];

for (const sk of targets) {
  const mn = moc3Names(sk);
  if (!mn) { console.log(`${sk}: moc3 不存在`); continue; }
  const touch = [...mn].filter(n => /^touch/i.test(n)).sort();
  const idle = [...mn].filter(n => /^TouchIdle/i.test(n)).sort();
  console.log(`\n${sk}  (moc3 共 ${mn.size} 个名字)`);
  console.log(`  Touch* 类: ${touch.length ? touch.join(', ') : '(无)'}`);
  if (idle.length) console.log(`  TouchIdle*: ${idle.join(', ')}`);
}

// 同时看 model3.json 的 HitAreas
console.log('\n=== model3.json HitAreas ===');
for (const sk of targets) {
  const p = path.join(L2D_DIR, sk, sk + '.model3.json');
  if (!fs.existsSync(p)) continue;
  try {
    const m = JSON.parse(fs.readFileSync(p, 'utf8'));
    const ids = (m.HitAreas || []).map(h => h && h.Id).filter(Boolean);
    console.log(`  ${sk}: ${ids.length ? ids.join(', ') : '(无)'}`);
  } catch (e) { console.log(`  ${sk}: 解析失败`); }
}