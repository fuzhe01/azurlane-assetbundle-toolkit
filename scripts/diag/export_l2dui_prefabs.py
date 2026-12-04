#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""导出 l2dui* UI prefab 的完整结构 → Output/gallery_v2/l2dui_prefabs.json

供网页端数据驱动播放器使用（行为等价复刻游戏提示光球）。

包含：
  - 每个 prefab 的 GameObject 层级 + RectTransform（anchor/position/size/scale）
  - Image 组件的 Material → atlas 贴图映射（复用 l2dui_icons.json 的 atlas pathID→name）
  - AnimationClip 全部曲线（path + attribute + keyframe）
  - ParticleSystem 全部参数（duration/burst/size/color over lifetime）
"""
import json
import os
import UnityPy
from UnityPy import config
config.FALLBACK_UNITY_VERSION = '2022.3.62f3'

ROOT = r'D:\azurlane-assetbundle-toolkit'
UI = os.path.join(ROOT, 'files', 'AssetBundles', 'ui')
ICONS = os.path.join(ROOT, 'Output', 'gallery_v2', 'l2dui_icons.json')
OUT = os.path.join(ROOT, 'Output', 'gallery_v2', 'l2dui_prefabs.json')

PREFABS = ['l2dui', 'l2dui_2', 'l2dui_3', 'l2dui_4', 'l2dui_5', 'l2dui_6']


def f(v, default=0.0):
    try:
        return round(float(v), 4)
    except Exception:
        return default


def vec3(v):
    if v is None:
        return None
    return [f(getattr(v, 'x', 0)), f(getattr(v, 'y', 0)), f(getattr(v, 'z', 0))]


def vec4(v):
    if v is None:
        return None
    return [f(getattr(v, 'x', 0)), f(getattr(v, 'y', 0)),
            f(getattr(v, 'z', 0)), f(getattr(v, 'w', 1))]


def curve(mm):
    if mm is None:
        return None
    keys = []
    mc = getattr(mm, 'maxCurve', None)
    for k in (getattr(mc, 'm_Curve', []) or []):
        keys.append([f(getattr(k, 'time', 0)), f(getattr(k, 'value', 0))])
    return {'mode': getattr(mm, 'minMaxState', None),
            'scalar': f(getattr(mm, 'scalar', 0)),
            'keys': keys[:16]}


def gradient(g):
    if g is None:
        return None
    # 取 maxGradient 的 alpha/color keys
    mg = getattr(g, 'maxGradient', None)
    keys = []
    if mg is not None:
        n_c = getattr(mg, 'm_NumColorKeys', 0) or 0
        n_a = getattr(mg, 'm_NumAlphaKeys', 0) or 0
        for i in range(min(8, n_c)):
            c = getattr(mg, 'key%d' % i, None)
            t = getattr(mg, 'ctime%d' % i, 0)
            if c is not None:
                keys.append([f(t, 65535) / 65535.0, vec4(c)])
        alpha = []
        for i in range(min(8, n_a)):
            c = getattr(mg, 'key%d' % i, None)
            t = getattr(mg, 'atime%d' % i, 0)
            if c is not None:
                alpha.append([f(t, 65535) / 65535.0, f(getattr(c, 'a', 1))])
    return {'colorKeys': keys, 'alphaKeys': alpha}


def load_atlas_map():
    """返回两个映射：
       tex_by_name: 贴图名(A/D/H...) -> {name,w,h}（来自 l2dui_icons.json）
       sprite_name_by_pid: Sprite pathID -> Sprite m_Name（来自 l2dui_atlas AB）
       prefab 的 Image.m_Sprite 引用 Sprite pathID，
       而 Image 显示的贴图名 = Sprite m_Name（同名字对应 atlas 贴图）。
    """
    d = json.load(open(ICONS, encoding='utf-8'))
    tex = d.get('atlas') or {}
    tex_by_name = {}
    for v in tex.values():
        if v.get('name'):
            tex_by_name[v['name']] = v
    sprite_name_by_pid = {}
    atlas_path = os.path.join(UI, 'l2dui_atlas')
    if os.path.exists(atlas_path):
        env = UnityPy.load(atlas_path)
        for o in env.objects:
            if o.type.name == 'Sprite':
                try:
                    s = o.read()
                    sprite_name_by_pid[str(o.path_id)] = getattr(s, 'm_Name', '')
                except Exception:
                    pass
    return tex_by_name, sprite_name_by_pid


def parse_prefab(name, atlas, sprite_names):
    p = os.path.join(UI, name)
    if not os.path.exists(p):
        return None
    env = UnityPy.load(p)
    objs = {}
    for o in env.objects:
        try:
            objs[(o.type.name, o.path_id)] = o.read()
        except Exception:
            pass

    # pathID -> type
    type_by_pid = {pid: typ for (typ, pid) in objs}

    def comp(pid):
        t = type_by_pid.get(pid)
        if t is None:
            return None
        return (t, objs[(t, pid)])

    result = {'name': name, 'gameobjects': [], 'animations': [], 'particles': []}

    for (typ, pid), data in objs.items():
        if typ != 'GameObject':
            continue
        go = data
        gname = getattr(go, 'm_Name', '?')
        entry = {'name': gname, 'components': []}
        for cref in (getattr(go, 'm_Component', []) or []):
            cp = getattr(cref, 'component', None)
            if cp is None:
                continue
            got = comp(cp.path_id)
            if not got:
                continue
            t, c = got
            info = {'type': t}
            if t == 'RectTransform':
                info.update({
                    'anchorMin': vec3(getattr(c, 'm_AnchorMin', None)),
                    'anchorMax': vec3(getattr(c, 'm_AnchorMax', None)),
                    'anchoredPosition': vec3(getattr(c, 'm_AnchoredPosition', None)),
                    'sizeDelta': vec3(getattr(c, 'm_SizeDelta', None)),
                    'pivot': vec3(getattr(c, 'm_Pivot', None)),
                    'localScale': vec3(getattr(c, 'm_LocalScale', None)),
                })
            elif t == 'Material':
                mname = getattr(c, 'm_Name', '?')
                info['name'] = mname
                # 找 m_TexEnvs 里的贴图 PPtr
                texes = []
                sp = getattr(c, 'm_SavedProperties', None)
                if sp is not None:
                    for te in (getattr(sp, 'm_TexEnvs', []) or []):
                        val = getattr(te, 'second', None)
                        if val is None:
                            continue
                        pp = getattr(val, 'm_Texture', None)
                        if pp is not None and getattr(pp, 'm_PathID', 0):
                            tid = str(pp.m_PathID)
                            a = atlas.get(tid)
                            texes.append({'pathID': tid, 'name': a.get('name') if a else None,
                                          'w': a.get('w') if a else None,
                                          'h': a.get('h') if a else None})
                info['textures'] = texes
            elif t == 'MonoBehaviour' or t == 'CanvasGroup':
                info['name'] = getattr(c, 'm_Name', None)
                # Unity UI Image: m_Sprite 是外部 PPtr(fileID>=1 指向 atlas AB)
                # pathID 可在 l2dui_icons.json 的 atlas 里查到贴图名
                sp = getattr(c, 'm_Sprite', None)
                if sp is not None:
                    sid = getattr(sp, 'm_PathID', 0)
                    sname = sprite_names.get(str(sid))   # Sprite pathID -> Sprite m_Name
                    a = atlas.get(sname) if sname else None
                    info['sprite'] = {
                        'pathID': sid,
                        'name': sname,
                        'w': a.get('w') if a else None,
                        'h': a.get('h') if a else None,
                    }
                col = getattr(c, 'm_Color', None)
                if col is not None:
                    info['color'] = vec4(col)
            entry['components'].append(info)
        result['gameobjects'].append(entry)

    for (typ, pid), data in objs.items():
        if typ == 'AnimationClip':
            clip = data
            curves = []
            for fc in (getattr(clip, 'm_FloatCurves', []) or []):
                keys = []
                mc = getattr(fc, 'curve', None)
                for k in (getattr(mc, 'm_Curve', []) or []):
                    keys.append([f(getattr(k, 'time', 0)), f(getattr(k, 'value', 0))])
                curves.append({
                    'path': getattr(fc, 'path', ''),
                    'attr': str(getattr(fc, 'attribute', '')),
                    'classID': getattr(fc, 'classID', None),
                    'keys': keys[:20],
                })
            result['animations'].append({
                'name': getattr(clip, 'm_Name', '?'),
                'sampleRate': f(getattr(clip, 'm_SampleRate', 0)),
                'wrapMode': getattr(clip, 'm_WrapMode', None),
                'curves': curves,
            })
        elif typ == 'ParticleSystem':
            ps = data
            im = getattr(ps, 'InitialModule', None)
            em = getattr(ps, 'EmissionModule', None)
            sm = getattr(ps, 'SizeModule', None)
            cm = getattr(ps, 'ColorModule', None)
            # 粒子发射器所在的 GameObject + RectTransform（位置/名字）
            go_name = None
            emitter_pos = None
            gop = getattr(ps, 'm_GameObject', None)
            if gop is not None:
                go = objs.get(('GameObject', gop.path_id))
                if go is not None:
                    go_name = getattr(go, 'm_Name', None)
                    for cref in (getattr(go, 'm_Component', []) or []):
                        cp = getattr(cref, 'component', None)
                        if cp is None:
                            continue
                        t2 = type_by_pid.get(cp.path_id)
                        if t2 == 'RectTransform':
                            rt = objs.get((t2, cp.path_id))
                            emitter_pos = vec3(getattr(rt, 'm_AnchoredPosition', None))
                            break
            result['particles'].append({
                'go': go_name,
                'emitterPos': emitter_pos,
                'duration': f(getattr(ps, 'lengthInSec', 0)),
                'looping': bool(getattr(ps, 'looping', False)),
                'lifetime': curve(getattr(im, 'startLifetime', None)) if im else None,
                'speed': curve(getattr(im, 'startSpeed', None)) if im else None,
                'startSize': curve(getattr(im, 'startSize', None)) if im else None,
                'burstCount': getattr(em, 'm_BurstCount', 0) if em else 0,
                'sizeOverLifetime': curve(getattr(sm, 'curve', None)) if sm else None,
                'colorOverLifetime': gradient(getattr(cm, 'gradient', None)) if cm else None,
            })
    return result


def main():
    atlas, sprite_names = load_atlas_map()
    out = {}
    for name in PREFABS:
        r = parse_prefab(name, atlas, sprite_names)
        if r:
            out[name] = r
            print('%s: %d GO, %d anim, %d particles'
                  % (name, len(r['gameobjects']), len(r['animations']), len(r['particles'])))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print('已写:', OUT, round(os.path.getsize(OUT) / 1024, 1), 'KB')


if __name__ == '__main__':
    main()