// 检测方法的自检：证明「不在 moc3」这个判定本身可信
//
// ## 为什么要先验方法
// 我用「扫可打印 ASCII 序列 >= 3 字符」提取 moc3 里的名字。
// 若 moc3 的 artMesh 名用 UTF-8 / 带前缀 / 长度 == 2 等情形，会**漏判**
// ⇒ 把"其实存在"的名字误报成"不在" ⇒ 修错方向。
//
// ## 自检设计（阳性 + 阴性）
// 阳性：取一批**已知应该存在**的名字（如已在 HitAreas 里、或其它模型同名），
//       它们必须被判为"在"。
// 阴性：手工造一批形如 'Zzz_NOT_EXIST_9999' 的名字，必须被判为"不在"。
// 若阳性有漏 ⇒ 方法不可靠，不能用来指导修复。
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

function hitAreas(skin) {
  const p = path.join(L2D_DIR, skin, skin + '.model3.json');
  if (!fs.existsSync(p)) return null;
  try {
    const m = JSON.parse(fs.readFileSync(p, 'utf8'));
    return new Set((m.HitAreas || []).map(h => h && h.Id).filter(Boolean));
  } catch (e) { return null; }
}

// ── 阳性：model3.HitAreas 里的名字，必须能在 moc3 里找到
console.log('=== 阳性对照：HitAreas 中的名字应全部存在于 moc3 ===\n');
const skins = fs.readdirSync(L2D_DIR).filter(d =>
  fs.existsSync(path.join(L2D_DIR, d, d + '.moc3')) &&
  fs.existsSync(path.join(L2D_DIR, d, d + '.model3.json'))
).slice(0, 40);

let posTotal = 0, posHit = 0, posMiss = [];
for (const sk of skins) {
  const mn = moc3Names(sk), ha = hitAreas(sk);
  if (!mn || !ha) continue;
  for (const h of ha) {
    posTotal++;
    if (mn.has(h)) posHit++;
    else posMiss.push(`${sk}/${h}`);
  }
}
console.log(`  检查 ${posTotal} 个 HitAreas 名字，命中 ${posHit}，未命中 ${posMiss.length}`);
if (posMiss.length) {
  console.log('  未命中样例（前 10）:', posMiss.slice(0, 10).join(', '));
}
const posRate = posTotal ? (posHit / posTotal) : 0;
console.log(`  命中率: ${(posRate * 100).toFixed(2)}%`);
console.log(`  判定: ${posRate > 0.95 ? '✅ 方法可信（HitAreas 名字几乎都能在 moc3 里找到）'
                                   : '❌ 方法**不可信**（大量 HitAreas 名字找不到 ⇒ 扫描漏判）'}`);

// ── 阴性：造不存在的名字，必须判为不在
console.log('\n=== 阴性对照：伪造名字应全部判为「不在」===\n');
const fakes = ['ZzzNotExistA9999', 'XxYyZz12345678', 'QQQQ_FAKE_0001'];
let negOk = 0;
for (const sk of skins.slice(0, 5)) {
  const mn = moc3Names(sk);
  if (!mn) continue;
  for (const f of fakes) {
    if (!mn.has(f)) negOk++;
  }
}
console.log(`  伪造名字检查，正确判为「不在」: ${negOk} / ${fakes.length * Math.min(5, skins.length)}`);

// ── 结论
const methodOk = posRate > 0.95;
console.log('\n=== 结论 ===');
console.log(methodOk
  ? '检测方法可信 ⇒ 那 24 行的「不在 moc3」判定成立'
  : '检测方法不可信 ⇒ 先修方法，不要动产品代码');
process.exit(methodOk ? 0 : 1);