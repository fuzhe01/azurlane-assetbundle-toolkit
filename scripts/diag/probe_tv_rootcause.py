"""定位 feiteliekaer_4 idle1 电视 1-2-3-1-1-1 的根因。

## 用户实测
右切序列：1-2-3-1-1-1（第4次后画面卡在1）
期望：1-2-3-1-2-3 循环

## 关键假设（来自 SKILL §43）
- touch_drag27 (p) moc3 档位是 [0,3] 四档，3 个画面
- 画面 = moc3 关键帧对 p 的插值，0 与 3 落在同一画面
- p 无限增长 ⇒ moc3 曲线在 p=3 之后 clamp 在末档 ⇒ 画面卡住
- ⇒ 需要 p mod 3 映射回 0/1/2

## 本脚本
1. 读 feiteliekaer_4 的 model3.json / motion3.json，找 p 相关的曲线档位
2. 看页面里 touch_drag27 是怎么写回的（是否 p%3）
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
L2D = os.path.join(ROOT, 'Output', 'Live2D', 'feiteliekaer_4')

print('=== feiteliekaer_4 Live2D 目录 ===')
for root, dirs, files in os.walk(L2D):
    d = root.replace(L2D, '')
    fs = [f for f in files if f.endswith('.json')]
    if fs:
        print(f'  {d or "/"}: {len(fs)} 个 json')
        if 'motions' in d.lower():
            print('    ', fs[:8])
    if root.count(os.sep) - L2D.count(os.sep) > 2:
        dirs[:] = []

# 找 touch_drag27 相关曲线
print()
print('=== 找含 touch_drag27 / Param? 的 motion3 ===')
for root, dirs, files in os.walk(L2D):
    for f in files:
        if not f.endswith('.motion3.json'):
            continue
        p = os.path.join(root, f)
        try:
            d = json.load(io.open(p, encoding='utf-8'))
        except Exception:
            continue
        s = json.dumps(d, ensure_ascii=False)
        if 'touch_drag27' in s or 'Param28' in s or ('feeling' in s and 'drag' in s):
            ids = set()
            for c in d.get('Curves') or []:
                cid = c.get('Id')
                if isinstance(cid, dict):
                    cid = cid.get('string')
                if cid:
                    ids.add(cid)
            hit = [x for x in ids if 'drag27' in x.lower() or x in ('Param28', 'Param68', 'Param200')]
            if hit:
                print(f'  {os.path.relpath(p, L2D)}: 命中 {hit}')
                # 打印这些曲线的关键帧
                for c in d.get('Curves') or []:
                    cid = c.get('Id')
                    if isinstance(cid, dict):
                        cid = cid.get('string')
                    if cid in hit:
                        print(f'      {cid} target={c.get("Target")} keys={c.get("Keys")}')

# 页面驱动逻辑
print()
print('=== 页面里 touch_drag27/26 的驱动 ===')
src = io.open(os.path.join(ROOT, 'gallery_src', 'index.html'), encoding='utf-8').read()
lines = src.split('\n')
for i, ln in enumerate(lines, 1):
    if 'touch_drag27' in ln or 'touch_drag26' in ln or 'l2Drag27' in ln:
        print(f'  L{i}: {ln.strip()[:130]}')
