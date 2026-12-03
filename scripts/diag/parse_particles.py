#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""解析 l2dui prefab 的 ParticleSystem 完整配置（大写模块字段名）。

字段：InitialModule / EmissionModule / ShapeModule / ColorModule /
      SizeModule / RotationModule / VelocityModule / UVModule / lengthInSec / looping
MinMaxCurve: {m_Mode, maxCurve:{m_Curve:[Keyframe(time,value,...)]}, scalar}
"""
import json
import os
import UnityPy
from UnityPy import config
config.FALLBACK_UNITY_VERSION = '2022.3.62f3'

ROOT = r'D:\azurlane-assetbundle-toolkit'
UI = os.path.join(ROOT, 'files', 'AssetBundles', 'ui')
OUT = os.path.join(ROOT, '.diag', 'l2dui_particles.json')


def curve(mm):
    """MinMaxCurve -> {mode, scalar, keys}"""
    if mm is None:
        return None
    out = {'mode': getattr(mm, 'm_Mode', None),
           'scalar': round(float(getattr(mm, 'scalar', 0)), 3)}
    mc = getattr(mm, 'maxCurve', None)
    keys = []
    if mc is not None:
        for k in (getattr(mc, 'm_Curve', []) or []):
            keys.append([round(float(getattr(k, 'time', 0)), 3),
                         round(float(getattr(k, 'value', 0)), 3)])
    out['keys'] = keys[:14]
    return out


def gradient(g):
    if g is None:
        return None
    out = {}
    for side in ['maxColor', 'minColor']:
        c = getattr(g, side, None)
        if c is not None:
            out[side] = [round(float(getattr(c, x, 0)), 3) for x in ['r', 'g', 'b', 'a']]
    mk = getattr(g, 'm_ColorMaxGradient', None)
    if mk is not None:
        out['keys'] = [[round(float(getattr(k, 'time', 0)), 3),
                        round(float(getattr(k, 'color', None).a if getattr(k, 'color', None) else 0), 3)]
                       for k in (getattr(mk, 'm_Curve', []) or [])][:14]
    return out


def parse_ps(ps):
    out = {
        'lengthInSec': round(float(getattr(ps, 'lengthInSec', 0)), 3),
        'looping': getattr(ps, 'looping', None),
        'playOnAwake': getattr(ps, 'playOnAwake', None),
        'prewarm': getattr(ps, 'prewarm', None),
        'simulationSpeed': getattr(ps, 'simulationSpeed', None),
    }
    im = getattr(ps, 'InitialModule', None)
    if im is not None:
        out['initial'] = {
            'startLifetime': curve(getattr(im, 'startLifetime', None)),
            'startSpeed': curve(getattr(im, 'startSpeed', None)),
            'startSize': curve(getattr(im, 'startSize', None)),
            'startRotation': curve(getattr(im, 'startRotation', None)),
            'startColor': gradient(getattr(im, 'startColor', None)),
            'maxParticles': getattr(im, 'maxParticles', None),
        }
    em = getattr(ps, 'EmissionModule', None)
    if em is not None:
        out['emission'] = {
            'enabled': getattr(em, 'enabled', None),
            'rateOverTime': curve(getattr(em, 'rateOverTime', None)),
            'rateOverDistance': curve(getattr(em, 'rateOverDistance', None)),
            'burstCount': getattr(em, 'm_BurstCount', None),
        }
    sh = getattr(ps, 'ShapeModule', None)
    if sh is not None:
        _rad = getattr(sh, 'radius', None)
        _rad = getattr(_rad, 'value', _rad)   # MultiModeParameter -> value
        try:
            _rad = round(float(_rad), 3)
        except Exception:
            _rad = str(_rad)[:40]
        out['shape'] = {
            'enabled': getattr(sh, 'enabled', None),
            'type': getattr(sh, 'type', None),
            'radius': _rad,
            'angle': round(float(getattr(sh, 'angle', 0)), 3),
        }
    cm = getattr(ps, 'ColorModule', None)
    if cm is not None:
        out['colorOverLifetime'] = gradient(getattr(cm, 'gradient', None))
    sm = getattr(ps, 'SizeModule', None)
    if sm is not None:
        out['sizeOverLifetime'] = curve(getattr(sm, 'curve', None))
    rm = getattr(ps, 'RotationModule', None)
    if rm is not None:
        out['rotationOverLifetime'] = curve(getattr(rm, 'curve', None))
    return out


def main():
    res = {}
    for name in ['l2dui', 'l2dui_2', 'l2dui_5', 'l2dui_6']:
        p = os.path.join(UI, name)
        if not os.path.exists(p):
            continue
        env = UnityPy.load(p)
        ps_list = []
        for o in env.objects:
            if o.type.name == 'ParticleSystem':
                try:
                    ps_list.append(parse_ps(o.read()))
                except Exception as ex:
                    ps_list.append({'err': str(ex)[:120]})
        res[name] = ps_list
        print('\n====', name, '粒子数:', len(ps_list))
        for i, ps in enumerate(ps_list[:2]):
            ini = ps.get('initial', {})
            print(' [%d] len=%s loop=%s lifetime=%s speed=%s size=%s maxP=%s'
                  % (i, ps.get('lengthInSec'), ps.get('looping'),
                     ini.get('startLifetime'), ini.get('startSpeed'),
                     ini.get('startSize'), ini.get('maxParticles')))
            print('     emission=%s' % ps.get('emission'))
            print('     shape=%s' % ps.get('shape'))
            print('     color=%s' % str(ps.get('colorOverLifetime'))[:180])
            print('     size=%s' % str(ps.get('sizeOverLifetime'))[:180])

    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print('\n已写:', OUT, os.path.getsize(OUT) // 1024, 'KB')


if __name__ == '__main__':
    main()