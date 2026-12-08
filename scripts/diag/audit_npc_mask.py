"""复现审核员造的两个掩蔽用例，验证 npc 白名单的资源校验已生效。

## 审核的原话
> npc 白名单的判据只看 key 存在，不看 image 是否为真值。实测两个掩蔽用例：
> · M1：npc 船删除 + 本体皮肤 `image=''` → **rc=0 PASS**
> · M3：npc 船删除 + 本体只在 `variants` 且 `image=''` → **rc=0 PASS**

## 本脚本
基线用 `.diag/idx_before_npc.json`（改前，含 npc 卡），
新产物用「删掉 npc 船 + 把本体资源清空」的副本。
**修好后必须 rc=1（报红）** —— 因为此时 npc 的图是盘上唯一副本。
"""
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
OLD = os.path.join(ROOT, '.diag', 'idx_before_npc.json')   # 改前基线（含 npc 卡）
CHECK = os.path.join(ROOT, 'scripts', 'diag', 'gallery_index_diff_check.py')
META = os.path.join(ROOT, 'Output', 'ship_meta.json')

base = json.load(io.open(OLD, encoding='utf-8'))
tmpd = tempfile.mkdtemp(prefix='npc_mask_')


def run_gate(newp):
    cmd = [sys.executable, CHECK, OLD, newp,
           '--meta-old', META, '--meta-new', META]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8',
                       errors='replace', cwd=ROOT)
    return r.returncode, r.stdout + r.stderr


def find_npc_pair(d):
    """找一个 (npc 船对象, npc skin key, 去前缀后的本体 skin key)。"""
    n_k = {}
    for s in d.get('ships') or []:
        for sk in (s.get('skins') or []):
            if sk.get('key'):
                n_k[str(sk['key'])] = sk
    for s in d.get('ships') or []:
        sn = str(s.get('name') or '')
        if not sn.lower().startswith('npc'):
            continue
        for sk in (s.get('skins') or []):
            k = re.sub(r'^npc', '', str(sk.get('key') or ''), flags=re.I)
            if k in n_k:
                return s, str(sk['key']), k
    return None, None, None


results = []

# ── M1: npc 船删除 + 本体 skin 资源清空 ──
d = json.loads(json.dumps(base))
npc_s, npc_k, body_k = find_npc_pair(d)
print(f'M1: npc 船={npc_s.get("name") if npc_s else "?"}  '
      f'skin={npc_k}  本体={body_k}')
if npc_s and body_k:
    d['ships'] = [s for s in d['ships'] if s is not npc_s]
    hit = False
    for s in d['ships']:
        for sk in (s.get('skins') or []):
            if str(sk.get('key')) == body_k:
                for f in ('image', 'cg', 'spine', 'live2d'):
                    sk.pop(f, None)
                hit = True
                break
        if hit:
            break
    p = os.path.join(tmpd, 'm1.json')
    io.open(p, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(d, ensure_ascii=False))
    rc, out = run_gate(p)
    caught = rc != 0
    print(f'  rc={rc}  {"✅ 抓到（修好了）" if caught else "❌ 仍然漏"}')
    for l in out.splitlines():
        if l.strip().startswith('- '):
            print('    ' + l.strip()[:120])
    results.append(('M1', caught))
else:
    results.append(('M1', None))

# ── M3: npc 船删除 + 本体移到 variants 且资源清空 ──
d = json.loads(json.dumps(base))
npc_s2, npc_k2, body_k2 = find_npc_pair(d)
print()
print(f'M3: npc 船={npc_s2.get("name") if npc_s2 else "?"}  '
      f'skin={npc_k2}  本体={body_k2}')
if npc_s2 and body_k2:
    moved = None
    for s in d['ships']:
        sks = s.get('skins') or []
        for i, sk in enumerate(sks):
            if str(sk.get('key')) == body_k2:
                moved = sks.pop(i)
                break
        if moved:
            break
    if moved:
        for f in ('image', 'cg', 'spine', 'live2d'):
            moved.pop(f, None)
        d.setdefault('variants', []).append(moved)
        d['ships'] = [s for s in d['ships'] if s is not npc_s2]
        p = os.path.join(tmpd, 'm3.json')
        io.open(p, 'w', encoding='utf-8', newline='\n').write(
            json.dumps(d, ensure_ascii=False))
        rc, out = run_gate(p)
        caught3 = rc != 0
        print(f'  rc={rc}  {"✅ 抓到（修好了）" if caught3 else "❌ 仍然漏"}')
        for l in out.splitlines():
            if l.strip().startswith('- '):
                print('    ' + l.strip()[:120])
        results.append(('M3', caught3))
    else:
        results.append(('M3', None))
else:
    results.append(('M3', None))

print()
print('=' * 60)
ok = all(v is True for _, v in results)
for nm, v in results:
    print(f'  {nm}: {v}')
print('结论:', '✅ 掩蔽用例都被抓到 ⇒ 资源校验已生效' if ok
      else '❌ 仍有漏检')
shutil.rmtree(tmpd, ignore_errors=True)
sys.exit(0 if ok else 1)