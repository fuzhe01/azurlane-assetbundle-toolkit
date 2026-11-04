#!/usr/bin/env python3
"""从源包提取 Groups 真源（EyeBlink / LipSync 的参数名单）。

## 为什么需要它（本轮查出的全局性缺陷）

`fix_model3.py` 生成 model3 `Groups` 一直是**猜的**：在 moc3 字节流里搜
`ParamEyeLOpen`/`ParamEyeROpen`/`ParamMouthOpenY`（Cubism 通用约定）。
全量 264 模型核对（`scripts/diag/p1_groups_verify.py`）后实测出错：

| 模型 | 真源 MouthParameter | 我们（硬编码猜） |
|---|---|---|
| `bola_2` | `MouthOpen` | `[]`（完全没建） |
| `yilishabai_6` | `ParamELMouthOpenAuto` | `[]` |
| `chuixue_3` | `ParamMouthOpenY1` | `ParamMouthOpenY` |
| `huonululu_5` | `ParamMouthKaiBiwawa` | `ParamMouthOpenY` |
| `nengdai_2` | `zidongkoukaibi` | `ParamMouthOpenY` |
| `xukufu_2` | `ParamZ22` | `ParamMouthOpenY` |
| `chuyue_2` | `ParamMouthOpenYSD` | `ParamMouthOpenY` |
| `kalangshitade_2` | `ParamMouthOpenAuto` | `[]` |
| `kewi_6` | `ParamMouthForm2` | `[]` |
| `ougen_5` | `ParamMouthForm` + `ParamMouthOpenY` | `ParamMouthOpenY` |

以及在 EyeBlink 上漏参数：`chicheng_5` 真源有 4 个（含 `Param186`/`Param197`），我们只有 2 个。

⇒ **这些模型的口型接错参数，嘴不动或动错部件。**

## 真源在哪（已实测确认）

`CubismEyeBlinkParameter` / `CubismMouthParameter` 是**纯标记组件**：
```json
{"m_GameObject": {...}, "m_Enabled": 1, "m_Script": {...}, "m_Name": ""}
```
**组件自身 m_Name 为空，其宿主 `GameObject.m_Name` 就是参数名。**
与 `CubismRaycastable`（宿主名 = 区名）、`CubismDisplayInfo*`（宿主名 = 参数名）完全同构。

覆盖率：`CubismEyeBlinkParameter` 39/264、`CubismMouthParameter` 155/264。
`CubismEyeBlinkController` 的 `BlendMode=2 / EyeOpening=1.0` 在 39/39 全同（常量），
web 端没有这层，**不导出**。

## 产物
`.diag/group_truth.json`
```json
{ "<模型名>": { "EyeBlink": ["ParamEyeLOpen","ParamEyeROpen"], "LipSync": ["ParamMouthOpenY"] } }
```
只登记**真源确实存在**的项；缺失的模型不出现该 key（由 fix_model3 回退 moc3 探测）。

用法:
  py -3 scripts/extract_group_truth.py            # 全量 → .diag/group_truth.json
  py -3 scripts/extract_group_truth.py --probe k  # 单模型打印
  py -3 scripts/extract_group_truth.py --check    # 与现有 model3 对比，非零退出表示漂移
"""
import os
import sys
import json
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')

OUT_PATH = os.path.join(P.ROOT, '.diag', 'group_truth.json')


def l2d_root():
    root = P.archive_root()
    if not root:
        raise SystemExit('✗ 找不到资产根目录（设 AL_ARCHIVE_ROOT）')
    return os.path.join(root, 'files', 'AssetBundles', 'live2d')


def _scripts_map(env):
    out = {}
    for o in env.objects:
        if o.type.name != 'MonoScript':
            continue
        try:
            d = o.read()
            out[o.path_id] = getattr(d, 'm_ClassName', '') or getattr(d, 'm_Name', '')
        except Exception:
            pass
    return out


def _go_names(env):
    out = {}
    for o in env.objects:
        if o.type.name != 'GameObject':
            continue
        try:
            out[o.path_id] = o.read().m_Name
        except Exception:
            pass
    return out


def extract_one(bundle_path):
    """读单个源包 → {'EyeBlink': [...], 'LipSync': [...]}（只含真源存在的项）。"""
    import UnityPy
    UnityPy.config.FALLBACK_UNITY_VERSION = '2022.3.62f3'
    env = UnityPy.load(bundle_path)
    scripts = _scripts_map(env)
    gb = _go_names(env)

    eye, mouth = [], []
    for o in env.objects:
        if o.type.name != 'MonoBehaviour':
            continue
        try:
            d = o.read()
            cn = scripts.get(d.m_Script.path_id, '')
        except Exception:
            continue
        if cn not in ('CubismEyeBlinkParameter', 'CubismMouthParameter'):
            continue
        # 关键：组件自身 m_Name 为空，真名在宿主 GameObject 上
        try:
            gname = gb.get(d.m_GameObject.path_id, '')
        except Exception:
            gname = ''
        if not gname:
            continue
        if cn == 'CubismEyeBlinkParameter':
            eye.append(gname)
        else:
            mouth.append(gname)
    res = {}
    if eye:
        res['EyeBlink'] = sorted(set(eye))
    if mouth:
        res['LipSync'] = sorted(set(mouth))
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--probe', default=None)
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--out', default=OUT_PATH)
    a = ap.parse_args()

    root = l2d_root()
    if a.probe:
        bp = os.path.join(root, a.probe)
        if not os.path.isfile(bp):
            raise SystemExit(f'✗ 包不存在: {bp}')
        print(f'{a.probe}: {json.dumps(extract_one(bp), ensure_ascii=False)}')
        return 0

    models = sorted(os.listdir(root))
    print(f'live2d 根 = {root}')
    print(f'模型数 = {len(models)}')

    truth = {}
    n_eye = n_lip = 0
    for i, mk in enumerate(models, 1):
        bp = os.path.join(root, mk)
        if not os.path.isfile(bp):
            continue
        try:
            r = extract_one(bp)
        except Exception as e:
            print(f'  ✗ {mk}: {e}')
            continue
        if r:
            truth[mk] = r
            if 'EyeBlink' in r:
                n_eye += 1
            if 'LipSync' in r:
                n_lip += 1
        if i % 40 == 0 or i == len(models):
            print(f'  [{i}/{len(models)}] 累计 有真源 {len(truth)}')

    print(f'\n有 EyeBlink 真源的模型: {n_eye}')
    print(f'有 LipSync 真源的模型: {n_lip}')
    print(f'总计登记: {len(truth)}')

    # 参数名分布（便于人眼复核「是不是大多数还是 ParamMouthOpenY」）
    import collections
    c = collections.Counter()
    for v in truth.values():
        for p in v.get('LipSync') or []:
            c[p] += 1
    print('\nLipSync 参数名分布:')
    for k, v in c.most_common():
        print(f'  {k}: {v}')

    if a.check:
        # 与现有 model3 对比，漂移即非零退出
        drift = []
        for mk, v in truth.items():
            m3 = os.path.join(P.OUT, 'Live2D', mk, mk + '.model3.json')
            if not os.path.isfile(m3):
                continue
            try:
                with open(m3, encoding='utf-8') as f:
                    d3 = json.load(f)
                groups = {g.get('Name'): sorted(g.get('Ids') or [])
                          for g in (d3.get('Groups') or [])}
            except Exception:
                continue
            for name, ids in v.items():
                if groups.get(name) != sorted(ids):
                    drift.append((mk, name, sorted(ids), groups.get(name)))
        print(f'\n=== 与现有 model3 漂移检查 ===')
        print(f'  漂移 {len(drift)} 处')
        for mk, name, want, got in drift[:15]:
            print(f'    {mk}.{name}: 真源 {want} ≠ 产物 {got}')
        if drift:
            print('  ⇒ 非零退出：需重跑 fix_model3.py')
            return 1
        print('  ⇒ 全部一致')

    with open(a.out, 'w', encoding='utf-8') as f:
        json.dump(truth, f, ensure_ascii=False, indent=1)
    print(f'\n已写入 {a.out}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
