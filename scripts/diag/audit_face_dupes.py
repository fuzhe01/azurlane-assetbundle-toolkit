"""审计：表情差分贴片是否存在重复产出。

用户疑问：
> 「这些脚本在产出表情差分时有没有重复」

三种重复要分开判：
① **跨皮肤重复**：不同 `<key>_faceN.png` 内容完全相同（像素级）
   —— 这是真浪费，说明某些皮肤共享同一张脸
② **同皮肤内重复**：`<key>_face1.png` 与 `<key>_face2.png` 相同
   —— 说明源包里有重复 Sprite，或裁切错位
③ **贴片与原图重复**：贴片内容其实是原图的一块（正常，不算问题）

判据用像素哈希（RGB→md5），不用文件 md5（PNG 压缩参数不同会让文件 md5 不同但内容相同）。
"""
import hashlib
import io
import json
import os
import re
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
PV = os.path.join(ROOT, 'Output', 'Paintings_v2')

try:
    from PIL import Image
except ImportError:
    print('缺 PIL')
    sys.exit(1)

# 收集全部贴片
items = []
for f in os.listdir(PV):
    m = re.match(r'^(.+?)_face(\d+)\.png$', f)
    if m:
        items.append((m.group(1), int(m.group(2)), f))
items.sort()
print(f'贴片总数: {len(items)}   涉及皮肤: {len(set(i[0] for i in items))}')
print()

# 像素哈希
def px_hash(path):
    try:
        im = Image.open(path)
        im.load()
        return hashlib.md5(im.tobytes()).hexdigest()
    except Exception as e:
        return 'ERR:' + str(e)[:40]

by_hash = defaultdict(list)
by_skin = defaultdict(list)
errs = 0
for key, n, f in items:
    h = px_hash(os.path.join(PV, f))
    if h.startswith('ERR:'):
        errs += 1
        continue
    by_hash[h].append((key, n))
    by_skin[key].append((n, h))

print(f'像素哈希分组: {len(by_hash)} 个唯一内容（{errs} 个读失败）')
dupes = {h: v for h, v in by_hash.items() if len(v) > 1}
print(f'有重复的组: {len(dupes)}')
print()

# ① 跨皮肤重复
cross = {h: v for h, v in dupes.items() if len(set(x[0] for x in v)) > 1}
print(f'=== ① 跨皮肤重复（不同皮肤同内容）: {len(cross)} 组 ===')
for h, v in list(cross.items())[:8]:
    print(f'  {h[:10]}: {v[:6]}')
    if len(v) > 6:
        print(f'      ...共 {len(v)} 个')
if not cross:
    print('  无')
print()

# ② 同皮肤内重复
same = {h: v for h, v in dupes.items() if len(set(x[0] for x in v)) == 1}
print(f'=== ② 同皮肤内重复: {len(same)} 组 ===')
for h, v in list(same.items())[:8]:
    print(f'  {h[:10]}: {v}')
if not same:
    print('  无')
print()

# 统计：每个皮肤的贴片里有多少唯一内容
print('=== 每个皮肤的「贴片数 vs 唯一内容数」（只列有差异的）===')
bad = 0
for key, lst in sorted(by_skin.items()):
    uniq = len(set(h for _, h in lst))
    if uniq < len(lst):
        bad += 1
        if bad <= 10:
            print(f'  {key:28s} 贴片 {len(lst)} / 唯一 {uniq}')
print(f'  同皮肤内有重复的皮肤数: {bad}')
