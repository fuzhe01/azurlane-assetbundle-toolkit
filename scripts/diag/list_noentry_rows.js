const fs = require('fs'), path = require('path');
const MAP = JSON.parse(fs.readFileSync('Output/gallery_v2/ship_l2d_map.json', 'utf8'));
const L2D = path.join('Output', 'Live2D');
const HA = {};
function ha(sk) {
  if (HA[sk]) return HA[sk];
  const p = path.join(L2D, sk, sk + '.model3.json');
  let s = new Set();
  if (fs.existsSync(p)) {
    try { s = new Set((JSON.parse(fs.readFileSync(p, 'utf8')).HitAreas || []).map(h => h && h.Id).filter(Boolean)); } catch (e) {}
  }
  HA[sk] = s; return s;
}
let n = 0;
for (const sk of Object.keys(MAP)) {
  for (const r of (MAP[sk] || [])) {
    if (!r.draw) continue;
    if (!ha(sk).has(r.draw)) continue;
    const t = (r.at && r.at.type !== undefined) ? Number(r.at.type) : null;
    const k = r.kind || '';
    if (t === 8) continue;
    if (t === 15 && k !== 'action') continue;
    if (k === 'action' && (r.action || r.action_list || (r.relation && r.relation.map))) continue;
    if (k === 'drag' && r.param) continue;
    if (k === 'circle') continue;
    if (r.relation && r.relation.xy) continue;
    n++;
    console.log('  ' + sk + '/' + r.draw + '  kind=' + k + ' type=' + t +
                ' action=' + JSON.stringify(r.action) +
                ' param=' + JSON.stringify(r.param) +
                ' target=' + JSON.stringify(r.target) +
                ' circle=' + JSON.stringify(r.circle));
  }
}
console.log('total', n);