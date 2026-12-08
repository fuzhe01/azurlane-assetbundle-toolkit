"""查 feiteliekaer_4 interaction 里的 touch_drag27/26 与电视相关配置。"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
p = os.path.join(ROOT, 'Output', 'gallery_v2', 'interaction',
                 'feiteliekaer_4.interaction.json')
d = json.load(io.open(p, encoding='utf-8'))
clips = d.get('clips') or {}
print(f'clips: {len(clips)} 组')
for k in list(clips)[:15]:
    print('  ', k)

print()
print('=== 含 touch_drag27 / drag23 / drag24 的组 ===')
for k, v in clips.items():
    s = json.dumps(v, ensure_ascii=False)
    if 'touch_drag27' in s or 'TouchDrag23' in s or 'TouchDrag24' in s:
        print(f'  {k}:')
        print('    ', s[:500])

print()
print('=== 含 Param68 / Param200 的组（电视特效）===')
n = 0
for k, v in clips.items():
    s = json.dumps(v, ensure_ascii=False)
    if 'Param68' in s or 'Param200' in s:
        n += 1
        if n <= 5:
            print(f'  {k}: {s[:400]}')
print(f'  共 {n} 组')
