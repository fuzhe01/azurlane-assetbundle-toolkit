#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""解析 l2dui* UI prefab 的完整结构：GameObject 名 / RectTransform / 组件 / 动画 / 粒子。

产出 .diag/l2dui_prefab_structure.json，用于还原图标的真实形态
（之前 build_l2dui_icons.py 只提取了贴图引用，丢了布局/动画/粒子）。
"""
import json
import os
import UnityPy
from UnityPy import config
config.FALLBACK_UNITY_VERSION = '2022.3.62f3'

ROOT = r'D:\azurlane-assetbundle-toolkit'
UI = os.path.join(ROOT, 'files', 'AssetBundles', 'ui')
OUT = os.path.join(ROOT, '.diag', 'l2dui_prefab_structure.json')


def vec(v):
    try:
        return [round(float(v.x), 2), round(float(v.y), 2), round(float(getattr(v, 'z', 0)), 2)]
    except Exception:
        return None


def read_prefab(name):
    p = os.path.join(UI, name)
    if not os.path.exists(p):
        return {'err': 'NO_FILE'}
    env = UnityPy.load(p)
    objs = {}
    for o in env.objects:
        try:
            objs[(o.type.name, o.path_id)] = o.read()
        except Exception:
            pass

    # GameObject 名 -> Transform / 组件
    result = {'name': name, 'gameobjects': [], 'animations': [], 'particles': []}
    for (typ, pid), data in objs.items():
        if typ != 'GameObject':
            continue
        go = data
        entry = {'name': getattr(go, 'm_Name', '?'), 'components': []}
        for comp in getattr(go, 'm_Component', []):
            cid = getattr(comp, 'component', None)
            if not cid:
                continue
            key = None
            for (t, p2) in objs:
                if p2 == cid.path_id:
                    key = (t, p2)
                    break
            if not key:
                continue
            t, p2 = key
            c = objs[key]
            info = {'type': t}
            if t == 'RectTransform':
                info.update({
                    'anchorMin': vec(getattr(c, 'm_AnchorMin', None)),
                    'anchorMax': vec(getattr(c, 'm_AnchorMax', None)),
                    'anchoredPosition': vec(getattr(c, 'm_AnchoredPosition', None)),
                    'sizeDelta': vec(getattr(c, 'm_SizeDelta', None)),
                    'localScale': vec(getattr(c, 'm_LocalScale', None)),
                    'localRotation': vec(getattr(c, 'm_LocalRotation', None)),
                })
            elif t == 'Material':
                info['name'] = getattr(c, 'm_Name', '?')
            elif t == 'MonoBehaviour':
                info['name'] = getattr(c, 'm_Name', '?')
            entry['components'].append(info)
        result['gameobjects'].append(entry)

    for (typ, pid), data in objs.items():
        if typ == 'AnimationClip':
            clip = data
            curves = []
            for b in getattr(clip, 'm_FloatCurves', []) or []:
                attr = getattr(b, 'attribute', '')
                keys = getattr(b, 'curve', None)
                ks = []
                if keys is not None:
                    try:
                        for k in getattr(keys, 'm_Curve', []) or []:
                            ks.append([round(float(getattr(k, 'time', 0)), 2),
                                       round(float(getattr(k, 'value', 0)), 2)])
                    except Exception:
                        pass
                curves.append({'attr': str(attr), 'keys': ks[:10]})
            result['animations'].append({
                'name': getattr(clip, 'm_Name', '?'),
                'length': round(float(getattr(clip, 'm_StopTime', 0)), 2),
                'curves': curves[:20],
            })
        elif typ == 'ParticleSystem':
            ps = data
            result['particles'].append({
                'name': getattr(ps, 'm_Name', '?'),
            })
    return result


def main():
    out = {}
    for name in ['l2dui', 'l2dui_2', 'l2dui_3', 'l2dui_4', 'l2dui_5', 'l2dui_6', 'l2dui_7']:
        out[name] = read_prefab(name)
        print(name, 'GameObject数:', len(out[name].get('gameobjects', [])),
              '动画:', len(out[name].get('animations', [])),
              '粒子:', len(out[name].get('particles', [])))
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print('已写:', OUT)


if __name__ == '__main__':
    main()