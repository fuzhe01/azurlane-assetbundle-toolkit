"""看 idle1.motion3.json 里 Param28/touch_drag27/Param68/Param200 的曲线数据。"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
p = os.path.join(ROOT, 'Output', 'Live2D', 'feiteliekaer_4', 'motion',
                 'idle1.motion3.json')
d = json.load(io.open(p, encoding='utf-8'))
print('顶层键:', list(d.keys()))
print('Meta:', json.dumps(d.get('Meta'), ensure_ascii=False))
curves = d.get('Curves') or []
print('曲线数:', len(curves))
if curves:
    print('样例曲线键:', list(curves[0].keys()))
    print('样例:', json.dumps(curves[0], ensure_ascii=False)[:260])

TARGETS = ('Param28', 'Param68', 'Param200', 'touch_drag27', 'touch_drag26')
print()
print('=== 电视相关曲线 ===')
for c in curves:
    cid = c.get('Id')
    if isinstance(cid, dict):
        cid = cid.get('string')
    if cid not in TARGETS:
        continue
    segs = c.get('Segments') or c.get('Keys')
    print(f'\n  {cid} target={c.get("Target")}')
    print(f'    段数={len(segs) if segs else 0}')
    if segs:
        print(f'    前20段: {segs[:20]}')
        print(f'    后20段: {segs[-20:]}')
