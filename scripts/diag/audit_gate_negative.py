"""闸门体检（阴性对照）：故意造假，闸门必须报红。

## 为什么必须做
AGENTS.md §6.5：「判据必须对**已知阳性样本**给出 PASS、对**已知阴性样本**给出 FAIL，
两条缺一 ⇒ 判据没有区分力。」

我本轮给闸门加了 npc 白名单和 `--expect` 声明机制。若这两处写得过宽，
闸门会变成「永远绿」——必须用造假样本验证它仍能抓错。

## 三组造假
① 改一个**不在 expect 里**的 label         ⇒ 必须报「皮肤标量回退」
② 删一个**非 npc** 的皮肤                  ⇒ 必须报「皮肤掉出索引」
③ 删一个**非 npc** 的船                    ⇒ 必须报「船掉出索引」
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
OLD = os.path.join(ROOT, 'Output', 'gallery_v2', 'index.json')
EXPECT = os.path.join(ROOT, '.diag', 'expect_skin_label.json')
CHECK = os.path.join(ROOT, 'scripts', 'diag', 'gallery_index_diff_check.py')


def run_gate(newp):
    cmd = [sys.executable, CHECK, OLD, newp,
           '--meta-old', os.path.join(ROOT, 'Output', 'ship_meta.json'),
           '--meta-new', os.path.join(ROOT, 'Output', 'ship_meta.json')]
    if os.path.isfile(EXPECT):
        cmd += ['--expect', EXPECT]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8',
                       errors='replace', cwd=ROOT)
    return r.returncode, r.stdout + r.stderr


base = json.load(io.open(OLD, encoding='utf-8'))
tmpd = tempfile.mkdtemp(prefix='gate_neg_')
print(f'临时目录: {tmpd}')
print()

cases = []


def make_case(name, mutate):
    d = json.loads(json.dumps(base))     # 深拷贝
    mutate(d)
    p = os.path.join(tmpd, name + '.json')
    io.open(p, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(d, ensure_ascii=False))
    return name, p


# ① 改一个不在 expect 里的 label
exp = {}
if os.path.isfile(EXPECT):
    exp = json.load(io.open(EXPECT, encoding='utf-8'))


def mut_label(d):
    for s in d.get('ships') or []:
        for sk in (s.get('skins') or []):
            k = sk.get('key')
            if k and k not in exp and sk.get('label'):
                sk['label'] = str(sk['label']) + '__FAKE__'
                print(f'  改 label: {k} → {sk["label"]}')
                return
    print('  ⚠️ 找不到可改的 label')


# ② 删一个非 npc 皮肤
def mut_del_skin(d):
    for s in d['ships']:
        if str(s.get('name') or '').lower().startswith('npc'):
            continue
        sks = s.get('skins') or []
        if len(sks) >= 2:
            gone = sks.pop()
            print(f'  删皮肤: {gone.get("key")}')
            return


# ③ 删一个非 npc 船
def mut_del_ship(d):
    for i, s in enumerate(d['ships']):
        if str(s.get('name') or '').lower().startswith('npc'):
            continue
        if s.get('skins'):
            gone = d['ships'].pop(i)
            print(f'  删船: {gone.get("key") or gone.get("name")} '
                  f'({len(gone.get("skins") or [])} 皮肤)')
            return


for nm, fn in (('fake_label', mut_label),
               ('del_skin', mut_del_skin),
               ('del_ship', mut_del_ship)):
    print(f'=== 造假: {nm} ===')
    name, p = make_case(nm, fn)
    rc, out = run_gate(p)
    caught = rc != 0
    # 找报错行
    bads = [l.strip() for l in out.splitlines() if l.strip().startswith('- ')]
    print(f'  rc={rc}  {"✅ 抓到" if caught else "❌ 漏了！"}')
    for b in bads[:4]:
        print(f'    {b}')
    cases.append((nm, caught))

print()
print('=' * 62)
print('闸门体检结果：')
allok = True
for nm, caught in cases:
    print(f'  {nm:12s} {"✅ 抓到" if caught else "❌ 漏检"}')
    if not caught:
        allok = False
print()
if allok:
    print('✅ 三组造假全部被抓 ⇒ 闸门有区分力')
else:
    print('❌ 有漏检 ⇒ 闸门被削弱，必须修')

shutil.rmtree(tmpd, ignore_errors=True)
sys.exit(0 if allok else 1)