"""用真实 motion3 数据验证 _segValueAt 曲线求值（P0 修复的核心判据）。

## 判据
```
1. 常量段：任何 t 都返回同一值
2. 线性段：端点端点值必须精确、中点必须是两端均值
3. 阴性：改 v1 必须让中点变
```
"""
import io
import json
import os
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
M3 = os.path.join(ROOT, 'Output', 'Live2D', 'aerbien_3', 'motion', 'idle.motion3.json')

if not os.path.isfile(M3):
    print('motion3 不存在')
    sys.exit(1)

d = json.load(io.open(M3, encoding='utf-8'))
curves = d.get('Curves') or []
print('motion3: %d 条曲线' % len(curves))

samples = []
kinds = {'const': 0, 'linear': 0, 'other': 0}
for c in curves:
    segs = c.get('Segments')
    if not segs:
        continue
    if len(segs) == 2:
        kinds['const'] += 1
        if len([s for s in samples if s['kind'] == 'const']) < 3:
            samples.append({'id': c['Id'], 'segs': segs, 'kind': 'const'})
    elif len(segs) >= 5 and segs[2] == 0:
        kinds['linear'] += 1
        if len([s for s in samples if s['kind'] == 'linear']) < 5:
            samples.append({'id': c['Id'], 'segs': segs, 'kind': 'linear'})
    else:
        kinds['other'] += 1

print('曲线类型: %s' % kinds)
print('采样 %d 条' % len(samples))
print()

# 写临时 JS
JS = r'''
const H = require('D:/azurlane-assetbundle-toolkit/gallery_src/l2d_hud_data.js');
const F = H._segValueAt;
const samples = require(process.env.SAMPLES_JSON);
let pass = 0, fail = 0;
function ok(n){ pass++; console.log('  ok   ' + n); }
function bad(n,d){ fail++; console.log('  FAIL ' + n + (d?'  '+d:'')); }
function near(n,g,w,e){ e=e||1e-6;
  if(Math.abs(g-w)<=e) ok(n); else bad(n,'got='+g+' want='+w); }

for (const s of samples) {
  const segs = s.segs;
  if (s.kind === 'const') {
    const v = segs[1];
    near('const '+s.id+' t=0', F(segs, 0), v, 1e-6);
    near('const '+s.id+' t=99', F(segs, 99), v, 1e-6);
  } else if (s.kind === 'linear') {
    const t0 = segs[0], v0 = segs[1], t1 = segs[3], v1 = segs[4];
    near('linear '+s.id+' t0', F(segs, t0), v0, 1e-3);
    if (t1 > t0) {
      near('linear '+s.id+' t1', F(segs, t1), v1, 1e-3);
      const mid = (t0 + t1) / 2;
      const want = v0 + (v1 - v0) * ((mid - t0) / (t1 - t0));
      near('linear '+s.id+' 中点', F(segs, mid), want, 1e-3);
      const segs2 = segs.slice(); segs2[4] = v1 + 10;
      if (Math.abs(F(segs2, mid) - F(segs, mid)) > 1e-6) {
        ok('阴性: '+s.id+' 改 v1 => 中点变');
      } else {
        bad('阴性: '+s.id+' 改 v1 => 中点没变');
      }
    }
  }
}
console.log('\n' + '='.repeat(50));
console.log('SUMMARY pass=' + pass + ' fail=' + fail);
process.exit(fail ? 1 : 0);
'''

tmp = os.path.join(ROOT, '.diag', '_curve_eval_run.js')
io.open(tmp, 'w', encoding='utf-8', newline='\n').write(JS)
sj = os.path.join(ROOT, '.diag', '_curve_samples.json')
io.open(sj, 'w', encoding='utf-8').write(json.dumps(samples, ensure_ascii=False))

env = dict(os.environ)
env['SAMPLES_JSON'] = sj
r = subprocess.run(['node', tmp], capture_output=True, text=True,
                   encoding='utf-8', errors='replace', cwd=ROOT, env=env)
print(r.stdout)
if r.stderr.strip():
    print('[stderr]', r.stderr.strip()[:300])

for f in (tmp, sj):
    try:
        os.remove(f)
    except OSError:
        pass
sys.exit(r.returncode)