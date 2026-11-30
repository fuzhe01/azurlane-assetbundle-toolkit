#!/usr/bin/env python3
"""解 l2dui* prefab → atlas 贴图的映射，产出 Output/gallery_v2/l2dui_icons.json。

原理：prefab 里 Material 的 m_SavedProperties.m_TexEnvs 指向 atlas 的 Texture2D（外部 PPtr），
pathID 可在 l2dui_atlas 里解析回具体贴图名。
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
import UnityPy
from UnityPy import config

config.FALLBACK_UNITY_VERSION = '2022.3.62f3'
ROOT = r'D:\azurlane-assetbundle-toolkit'
UI = os.path.join(ROOT, 'files', 'AssetBundles', 'ui')
OUT = os.path.join(ROOT, 'Output', 'gallery_v2', 'l2dui_icons.json')

# 1. atlas: pathID → (name, w, h)
atlas = UnityPy.load(os.path.join(UI, 'l2dui_atlas'))
tex = {}
for o in atlas.objects:
    if o.type.name == 'Texture2D':
        d = o.read()
        tex[o.path_id] = {'name': d.m_Name, 'w': d.m_Width, 'h': d.m_Height}

# 2. 每个 l2dui* prefab 的材质贴图引用
result = {}
for name in ['l2dui', 'l2dui_2', 'l2dui_3', 'l2dui_4', 'l2dui_5', 'l2dui_6']:
    p = os.path.join(UI, name)
    if not os.path.exists(p):
        continue
    env = UnityPy.load(p)
    refs = []
    for o in env.objects:
        if o.type.name != 'Material':
            continue
        d = o.read()
        try:
            for k, v in (d.m_SavedProperties.m_TexEnvs or []):
                pid = v.m_Texture.m_PathID
                if pid and pid in tex:
                    refs.append({'material': d.m_Name, 'tex': tex[pid]['name'],
                                 'w': tex[pid]['w'], 'h': tex[pid]['h']})
        except Exception:
            pass
    result[name] = refs
    print(name, '→', [(r['tex'], '%dx%d' % (r['w'], r['h'])) for r in refs])

os.makedirs(os.path.dirname(OUT), exist_ok=True)
json.dump({'atlas': tex, 'prefabs': result}, open(OUT, 'w', encoding='utf-8'),
          ensure_ascii=False, indent=1)
print('\n产物:', OUT, os.path.getsize(OUT), 'B')
