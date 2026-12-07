"""验证审核指出的 ①② 两项修复是否真的生效（不能只看闸门 PASS）。

① st_meta 留快照 → derive 只读 → mo≠mn
② meta_blessed_ship 改用 _meta_of_base → 键能命中
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))

import importlib.util
spec = importlib.util.spec_from_file_location(
    'gic', os.path.join(ROOT, 'scripts', 'diag', 'gallery_index_diff_check.py'))
gic = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gic)

meta = json.load(io.open(os.path.join(ROOT, 'Output', 'ship_meta.json'), encoding='utf-8'))

print('=== ② meta_blessed_ship 键命中率（修复前实测 279 个命中 0 个）===')
ids = ['haerbin', 'lingbo', 'lafei', 'kubo', 'feiteliekaer', 'aogusite']
for sid in ids:
    hit = gic._meta_of_base(sid, meta)
    print(f'  {sid:16s} -> {"命中" if hit else "未命中"}  '
          f'cn={hit.get("cn")!r} faction={hit.get("faction")!r}')

# 统计全库命中率
idx = json.load(io.open(os.path.join(ROOT, 'Output', 'gallery_v2', 'index.json'),
                        encoding='utf-8'))
allids = [s['id'] for s in idx.get('ships') or []]
hit_n = sum(1 for i in allids if gic._meta_of_base(i, meta))
print(f'  全库命中率: {hit_n}/{len(allids)}')

print()
print('=== ② 端到端：meta 真有 faction 变化时能否放行 ===')
# 构造：old meta 把 haerbin 的 faction 清空，new 是真实值
sid = next((i for i in allids if gic._meta_of_base(i, meta).get('faction')), None)
print(f'  测试船: {sid}')
real = gic._meta_of_base(sid, meta)
mo = {k: (dict(v) if isinstance(v, dict) else v) for k, v in meta.items()}
mn = {k: (dict(v) if isinstance(v, dict) else v) for k, v in meta.items()}
# 把 old 的那个键的 faction 清空
for k in mo:
    if k == sid or gic.VAR_TAIL.sub('', k.lower()).replace('_' + k.split('_')[-1], '') == sid:
        pass
# 直接粗暴：把同 base 所有键的 faction 清空
for k in mo:
    kk = gic.VAR_TAIL.sub('', k.lower())
    import re as _re
    kk = _re.sub(r'_\d+$', '', kk)
    if kk == sid.lower():
        mo[k] = dict(mo[k])
        mo[k]['faction'] = ''
old_f = gic._meta_of_base(sid, mo).get('faction')
new_f = gic._meta_of_base(sid, mn).get('faction')
print(f'  old.faction={old_f!r}  new.faction={new_f!r}')
a = {'faction': old_f or ''}
b = {'faction': new_f or ''}
r = gic.meta_blessed_ship(sid, 'faction', a, b, mo, mn)
print(f'  meta_blessed_ship -> {r}  (期望 True)')

print()
print('=== ① 检查 st_meta 是否真的留快照、derive 是否只读 ===')
pipe = io.open(os.path.join(ROOT, 'scripts', 'update_pipeline.py'), encoding='utf-8').read()
print('  st_meta 里有 copy2 到 index.prev.meta.json:', 
      'index.prev.meta.json' in pipe.split('def st_meta')[1].split('def ')[0])
d = pipe.split('def st_derive')[1]
print('  derive 里不再 copy（只读）:', 'shutil.copy2(_meta_src' not in d)
print('  derive 里引用 old_meta_p:', 'old_meta_p' in d)
