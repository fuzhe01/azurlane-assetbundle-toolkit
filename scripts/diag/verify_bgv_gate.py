"""闸门阴性对照：验证 `_n` 合并白名单没有削弱闸门。

## 三组用例
① 主皮肤 bgVariants 里的 image 清空 → 必须报红（白名单要求 image 非空）
② 删一个非 `_n` 皮肤 → 必须报红
③ 正常合并 → PASS（已知阳性）
"""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
OLD = os.path.join(ROOT, '.diag', 'idx_before_npc.json')
NEW = os.path.join(ROOT, 'Output', 'gallery_v2', 'index.json')
CHECK = os.path.join(ROOT, 'scripts', 'diag', 'gallery_index_diff_check.py')
EXPECT = os.path.join(ROOT, '.diag', 'expect_full_npc_and_names.json')
META = os.path.join(ROOT, 'Output', 'ship_meta.json')

base = json.load(io.open(NEW, encoding='utf-8'))
tmpd = tempfile.mkdtemp(prefix='bgv_gate_')


def run_gate(newp):
    cmd = [sys.executable, CHECK, OLD, newp, '--meta-old', META,
           '--meta-new', META, '--expect', EXPECT]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8',
                       errors='replace', cwd=ROOT)
    return r.returncode, r.stdout + r.stderr


results = []

# ① 清空一个主皮肤 bgVariants 的 image
d = json.loads(json.dumps(base))
cleared = None
for s in d['ships']:
    for sk in (s.get('skins') or []):
        bv = sk.get('bgVariants')
        if bv and bv[0].get('image'):
            cleared = bv[0]['key']
            bv[0]['image'] = ''
            break
    if cleared:
        break
p = os.path.join(tmpd, 'clear_image.json')
io.open(p, 'w', encoding='utf-8', newline='\n').write(json.dumps(d, ensure_ascii=False))
rc, out = run_gate(p)
caught = rc != 0
print(f'① 清空 bgVariant.image（{cleared}）: rc={rc} '
      f'{"✅ 抓到" if caught else "❌ 漏了"}')
for l in out.splitlines():
    if l.strip().startswith('- '):
        print('    ' + l.strip()[:110])
results.append(('清空image', caught))

# ② 删一个非 _n 皮肤
d = json.loads(json.dumps(base))
gone = None
for s in d['ships']:
    sks = s.get('skins') or []
    if len(sks) >= 2:
        gone = sks.pop(0)
        break
p = os.path.join(tmpd, 'del_skin.json')
io.open(p, 'w', encoding='utf-8', newline='\n').write(json.dumps(d, ensure_ascii=False))
rc, out = run_gate(p)
caught2 = rc != 0
print(f'② 删非 _n 皮肤（{gone.get("key") if gone else "?"}）: rc={rc} '
      f'{"✅ 抓到" if caught2 else "❌ 漏了"}')
for l in out.splitlines():
    if l.strip().startswith('- '):
        print('    ' + l.strip()[:110])
results.append(('删皮肤', caught2))

# ③ 正常合并阳性
rc, out = run_gate(NEW)
ok3 = rc == 0
print(f'③ 正常产物: rc={rc} {"✅ PASS" if ok3 else "❌ FAIL"}')
results.append(('正常产物', ok3))

print()
print('=' * 56)
allok = all(v for _, v in results)
for nm, v in results:
    print(f'  {nm:12s} {"✅" if v else "❌"}')
print('结论:', '✅ 白名单有区分力' if allok else '❌ 闸门被削弱')
shutil.rmtree(tmpd, ignore_errors=True)
sys.exit(0 if allok else 1)