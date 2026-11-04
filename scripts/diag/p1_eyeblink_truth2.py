#!/usr/bin/env python3
"""P1 取证 v2：`CubismEyeBlinkParameter` / `CubismMouthParameter` 的宿主 GameObject 名 = 参数名。

## v1 为什么失败（必须记）

v1 假设 `CubismEyeBlinkController.Destinations` 会指向那些标记组件。实际 dump：
```json
{"m_GameObject": {...}, "m_Enabled": 1, "m_Script": {...}, "m_Name": "",
 "BlendMode": 2, "EyeOpening": 1.0}
```
**typetree 里根本没有 `Destinations`** —— 它是 `k__BackingField`（运行时属性），
资产不序列化。我把 `tt.get('Destinations') or []` 得到的 `None` 转成 `[]`，
于是报了「0 个目标」的假象。

## 真源在哪

`CubismEyeBlinkParameter` / `CubismMouthParameter` 是**纯标记组件**：
- 组件自身 `m_Name` = `""`
- **其宿主 `GameObject.m_Name` 就是参数名**（如 `ParamEyeLOpen`）

这与 `CubismDisplayInfoParameterName`、`CubismRaycastable` 完全同构：
**真名挂在 GameObject 上，组件只是"我被挂在这里"的标记。**

## 要产出
对每个模型：
  ① `CubismEyeBlinkParameter` 的宿主 GameObject 名清单
  ② `CubismMouthParameter` 的宿主 GameObject 名清单
  ③ 与 model3 的 `Groups.EyeBlink` / `Groups.LipSync` 对照（我们 fix_model3 硬编码的）
  ④ BlendMode / EyeOpening 分布

## 判据
- 真源名单 ≠ 硬编码 ⇒ **全局性问题**（该模型的眼睛/嘴动参数猜错了）
- 一致 ⇒ 硬编码侥幸正确

用法:
  py -3 scripts/diag/p1_eyeblink_truth2.py
  py -3 scripts/diag/p1_eyeblink_truth2.py --ship baerdimo_5 --ship ougen_8
"""
import os
import sys
import json
import argparse
import collections

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')

OUT = os.path.join(P.ROOT, '.diag', 'p1_eyeblink_truth2.json')


def l2d_root():
    root = P.archive_root()
    if not root:
        raise SystemExit('✗ 找不到资产根目录')
    return os.path.join(root, 'files', 'AssetBundles', 'live2d')


def our_groups(ship):
    """读我们产物 model3 的 Groups。"""
    m3 = os.path.join(P.OUT, 'Live2D', ship, 'model3.json')
    if not os.path.isfile(m3):
        return None
    try:
        with open(m3, encoding='utf-8') as f:
            d = json.load(f)
        return d.get('Groups') or {}
    except Exception:
        return None


def resolve(ship):
    import UnityPy
    UnityPy.config.FALLBACK_UNITY_VERSION = '2022.3.62f3'
    bp = os.path.join(l2d_root(), ship)
    if not os.path.isfile(bp):
        return None
    env = UnityPy.load(bp)

    scripts = {}
    for o in env.objects:
        if o.type.name == 'MonoScript':
            try:
                d = o.read()
                scripts[o.path_id] = getattr(d, 'm_ClassName', '') or getattr(d, 'm_Name', '')
            except Exception:
                pass
    gb = {}
    for o in env.objects:
        if o.type.name == 'GameObject':
            try:
                gb[o.path_id] = o.read().m_Name
            except Exception:
                pass

    eye_params, mouth_params = [], []
    ctl = []
    for o in env.objects:
        if o.type.name != 'MonoBehaviour':
            continue
        try:
            dd = o.read()
            cn = scripts.get(dd.m_Script.path_id, '')
        except Exception:
            continue
        if cn not in ('CubismEyeBlinkParameter', 'CubismMouthParameter',
                      'CubismEyeBlinkController'):
            continue
        gname = ''
        try:
            gname = gb.get(dd.m_GameObject.path_id, '')
        except Exception:
            pass
        if cn == 'CubismEyeBlinkParameter':
            eye_params.append(gname)
        elif cn == 'CubismMouthParameter':
            mouth_params.append(gname)
        else:
            try:
                tt = o.read_typetree()
            except Exception:
                tt = {}
            ctl.append({'go': gname, 'BlendMode': tt.get('BlendMode'),
                        'EyeOpening': tt.get('EyeOpening'),
                        'keys': list(tt.keys())})
    return {'eye': eye_params, 'mouth': mouth_params, 'ctl': ctl}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ship', action='append', default=None)
    ap.add_argument('--all', action='store_true')
    a = ap.parse_args()

    with open(os.path.join(P.ROOT, '.diag', 'truth_class_matrix.json'), encoding='utf-8') as f:
        models_all = json.load(f)['models']

    if a.ship:
        ships = a.ship
    elif a.all:
        ships = sorted(models_all)
    else:
        ships = [m for m, c in models_all.items()
                 if c.get('CubismEyeBlinkController', 0) > 0][:8]

    print('=' * 90)
    print(f'CubismEyeBlinkParameter / MouthParameter 宿主 GameObject 名（{len(ships)} 模型）')
    print('=' * 90)

    result = {}
    modes = collections.Counter()
    diff_eye, diff_mouth = [], []
    for mk in ships:
        r = resolve(mk)
        if not r:
            continue
        g = our_groups(mk)
        ours_eye = (g or {}).get('EyeBlink')
        ours_lip = (g or {}).get('LipSync')
        same_eye = (sorted(r['eye']) == sorted(ours_eye or [])) if ours_eye is not None else None
        same_mouth = (sorted(r['mouth']) == sorted(ours_lip or [])) if ours_lip is not None else None
        for c in r['ctl']:
            modes[(c['BlendMode'], c['EyeOpening'])] += 1
        result[mk] = {'eye': r['eye'], 'mouth': r['mouth'],
                      'ours_eye': ours_eye, 'ours_lip': ours_lip,
                      'same_eye': same_eye, 'same_mouth': same_mouth,
                      'ctl': r['ctl']}

        print(f'\n▌{mk}')
        print(f'   真源 EyeBlinkParameter({len(r["eye"])}): {r["eye"]}')
        if ours_eye is not None:
            m = {True: '✅', False: '⚠️', None: '—'}[same_eye]
            print(f'   我们 Groups.EyeBlink({len(ours_eye)}): {ours_eye}  {m}')
        if r['mouth']:
            print(f'   真源 MouthParameter({len(r["mouth"])}): {r["mouth"]}')
            if ours_lip is not None:
                m = {True: '✅', False: '⚠️', None: '—'}[same_mouth]
                print(f'   我们 Groups.LipSync({len(ours_lip)}): {ours_lip}  {m}')
        if r['ctl']:
            c = r['ctl'][0]
            print(f'   Controller BlendMode={c["BlendMode"]} EyeOpening={c["EyeOpening"]}'
                  f'  (typetree keys={c["keys"]})')
        if same_eye is False:
            diff_eye.append(mk)
        if same_mouth is False:
            diff_mouth.append(mk)

    print('\n' + '=' * 90)
    print('汇总')
    print(f'  BlendMode/EyeOpening 分布: {dict(modes)}')
    print(f'  EyeBlink 与硬编码不一致: {len(diff_eye)} / {len(result)}')
    if diff_eye:
        for mk in diff_eye[:10]:
            r = result[mk]
            print(f'    {mk}: 真源 {r["eye"]}  ≠ 我们 {r["ours_eye"]}')
    print(f'  LipSync 与硬编码不一致: {len(diff_mouth)} / {len(result)}')

    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    print(f'\n已写入 {OUT}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
