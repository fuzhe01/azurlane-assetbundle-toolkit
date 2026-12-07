"""第5条 - 6：核实 33 条真缺转场对应的动作组在画廊里存在吗。

判据：
· 如果画廊根本没有该动作组 ⇒ 缺 fades 无害（永不播）
· 如果画廊有该动作组但没 fades ⇒ 真缺陷（转场时长会用 default 0.25 而非声明的 0.5/0）
"""
import glob
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
SIR = os.path.join(ROOT, '.diag', 'ref_siren', 'SIREN-main', 'models',
                   'feiteliekaer', 'feiteliekaer_4')
GV = os.path.join(ROOT, 'Output', 'gallery_v2')
L2D = os.path.join(ROOT, 'Output', 'Live2D', 'feiteliekaer_4')
KEY = 'feiteliekaer_4'


def load(p):
    try:
        return json.load(io.open(p, encoding='utf-8'))
    except Exception:
        return None


st = ((load(os.path.join(SIR, f'{KEY}.fades.json')) or {}).get('transitions')) or {}
gt = (((load(os.path.join(GV, 'anim_state.json')) or {}).get(KEY) or {})
      .get('fades') or {}).get('transitions') or {}
sdef = (load(os.path.join(SIR, f'{KEY}.fades.json')) or {}).get('default')

real = [k for k in st if k not in gt
        and '_hx' not in k and '_shop' not in k
        and abs(float(st[k]) - float(sdef)) > 1e-6]

# 画廊盘上实际有哪些 motion3
motions = set()
for p in glob.glob(os.path.join(L2D, '*.motion3.json')):
    motions.add(os.path.basename(p).replace('.motion3.json', ''))
# 也看 model3 里登记的组
m3 = load(os.path.join(L2D, f'{KEY}.model3.json')) or {}
groups = list(((m3.get('FileReferences') or {}).get('Motions')) or {})

print(f'画廊盘上 motion3 文件: {len(motions)}')
print(f'画廊 model3 登记的组: {len(groups)} → {groups}')
print()
print(f'{"fades 键":22s} {"声明值":>6s} {"盘上有motion":>12s} {"model3登记":>10s} {"判定"}')
print('-' * 76)
have_missing_fade = []
for k in sorted(real):
    has_file = k in motions
    has_grp = k in groups
    if has_file or has_grp:
        verdict = '⚠️ 真缺陷（有动作无转场）'
        have_missing_fade.append(k)
    else:
        verdict = '✅ 无害（该动作不存在）'
    print(f'{k:22s} {st[k]:>6} {str(has_file):>12s} {str(has_grp):>10s} {verdict}')

print()
print(f'⇒ 有动作但缺转场的（真缺陷）: {len(have_missing_fade)}')
if have_missing_fade:
    print('  ', have_missing_fade)
