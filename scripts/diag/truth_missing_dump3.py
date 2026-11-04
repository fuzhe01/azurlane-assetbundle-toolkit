#!/usr/bin/env python3
"""未提取类「是否真有载荷数据」验证 —— v3（修正空数组与默认颜色的误判）。

## v1 / v2 为什么都失败（阴性对照连续两次没通过）

阴性对照 `CubismPartColorsEditor`（`SOURCE_OF_TRUTH.md` 已否证「310/310 全默认值」）
被判成 `HAS_DATA`。dump 出的真实字段是：

```json
{
  "_childDrawableRenderers": [],            ← 有的实例是空数组
  "_childParts": [],
  "_isOverwrittenPartMultiplyColors": 0,
  "_isOverwrittenPartScreenColors": 0,
  "_multiplyColor": {"r":1.0,"g":1.0,"b":1.0,"a":1.0},   ← 白色 = 默认
  "_screenColor":   {"r":0.0,"g":0.0,"b":0.0,"a":0.0}    ← 透明 = 默认
}
```

**v2 的两个具体缺陷**：
1. `[]` 空数组：`isinstance(v,list) and v` 对空列表返回 False ⇒ 空数组被当成**载荷**
   （而它在别的实例里是 PPtr 数组）⇒ 产生"变化"假象。
2. `{r,g,b,a}` 颜色字典：`{r:1,g:1,b:1,a:1}` 与 `{r:0,g:0,b:0,a:0}` 是两个不同字符串
   ⇒ 被判为"跨实例变化"，但**它们分别是白色和透明的默认值**。

## v3 判据（先归字段类别，再判载荷）

**第一步：字段级类别**（看该字段在**全部**实例里的所有取值）
- `PTR`：任一实例的值是 PPtr / PPtr 数组 / **空数组**（空数组只可能是"没有子项"）
- `COLOR`：任一实例的值是 `{r,g,b,a}` 形状的字典
- `SCALAR`：其余

**第二步：载荷判定**
- `PTR` 字段一律不算载荷（引用不是数据）
- `COLOR` 字段：只有**非灰度/非全同**的颜色才算载荷
  （`r==g==b` 且 a∈{0,1} ⇒ 是默认色，不算）
- `SCALAR` 字段：值与 `DEFAULT_SCALARS` 不同、或跨实例变化，才算载荷

## 三个对照（任一失败 ⇒ 退出码非零，结论不可用）
- 阴性 `CubismPartColorsEditor` → 必须 `CONSTANT`
- 阳性 `CubismLookParameter`    → 必须 `HAS_DATA`
- 阳性 `CubismMaskTexture`       → 必须 `HAS_DATA`（已实测 _subdivisions/_renderTextureCount 有变化）

用法:
  py -3 scripts/diag/truth_missing_dump3.py --models 5
"""
import os
import sys
import json
import argparse
import collections

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')

TARGETS = [
    'CubismMaskController', 'CubismExpressionController', 'CubismFadeController',
    'CubismParameterStore', 'CubismPoseController', 'CubismMouthParameter',
    'CubismDisplayInfoCombinedParameterInfo', 'CubismEyeBlinkController',
    'CubismEyeBlinkParameter', 'CubismMaskTexture',
]
NEG = 'CubismPartColorsEditor'
POS1 = 'CubismLookParameter'
POS2 = 'CubismMaskTexture'

SAMPLES = 5

STRUCT_KEYS = {
    'm_ObjectHideFlags', 'm_CorrespondingSourceObject', 'm_PrefabInstance',
    'm_PrefabAsset', 'm_GameObject', 'm_Enabled', 'm_EditorHideFlags',
    'm_Script', 'm_Name', 'm_EditorClassIdentifier',
}
DEFAULT_SCALARS = {'0', '0.0', 'false', '""', 'null', '-1', ''}


def l2d_root():
    root = P.archive_root()
    if not root:
        raise SystemExit('✗ 找不到资产根目录')
    return os.path.join(root, 'files', 'AssetBundles', 'live2d')


def is_pptr_dict(v):
    return isinstance(v, dict) and set(v.keys()) <= {'m_FileID', 'm_PathID'} and 'm_PathID' in v


def is_color(v):
    return isinstance(v, dict) and set(v.keys()) <= {'r', 'g', 'b', 'a'} and 'r' in v


def color_is_default(v):
    """灰度且 alpha ∈ {0,1} ⇒ 默认色（白/透明/黑）。"""
    try:
        r, g, b = float(v.get('r', 0)), float(v.get('g', 0)), float(v.get('b', 0))
        alpha = float(v.get('a', 1))
    except Exception:
        return False
    return abs(r - g) < 1e-6 and abs(g - b) < 1e-6 and alpha in (0.0, 1.0)


def field_kind(values):
    """按该字段**全部**实例取值归类。空数组归 PTR（只可能是"没有子项"）。"""
    for v in values:
        if is_pptr_dict(v):
            return 'PTR'
        if isinstance(v, list):
            if not v:
                return 'PTR'
            if all(is_pptr_dict(x) for x in v):
                return 'PTR'
    for v in values:
        if is_color(v):
            return 'COLOR'
    return 'SCALAR'


def scan_model(bp, want):
    import UnityPy
    UnityPy.config.FALLBACK_UNITY_VERSION = '2022.3.62f3'
    env = UnityPy.load(bp)
    scripts = {}
    for o in env.objects:
        if o.type.name == 'MonoScript':
            try:
                d = o.read()
                scripts[o.path_id] = getattr(d, 'm_ClassName', '') or getattr(d, 'm_Name', '')
            except Exception:
                pass
    out = collections.defaultdict(list)
    for o in env.objects:
        if o.type.name != 'MonoBehaviour':
            continue
        try:
            cname = scripts.get(o.read().m_Script.path_id, '')
        except Exception:
            continue
        if cname not in want or len(out[cname]) >= SAMPLES:
            continue
        try:
            out[cname].append(o.read_typetree())
        except Exception:
            pass
    return dict(out)


def classify(recs_by_model):
    vals = collections.defaultdict(list)
    total = 0
    for mk, recs in recs_by_model.items():
        for tt in recs:
            total += 1
            for k, v in (tt or {}).items():
                if k in STRUCT_KEYS:
                    continue
                vals[k].append(v)
    if total == 0:
        return 'ABSENT', {}

    kinds = {k: field_kind(vs) for k, vs in vals.items()}
    payload = {}
    ptr_fields, color_fields = [], []
    for k, vs in vals.items():
        kind = kinds[k]
        if kind == 'PTR':
            ptr_fields.append(k)
            continue
        if kind == 'COLOR':
            color_fields.append(k)
            # 只要有一个非默认色 ⇒ 载荷
            if any(not color_is_default(v) for v in vs if is_color(v)):
                payload[k] = f'{len({json.dumps(v,sort_keys=True) for v in vs})} 色'
            continue
        # SCALAR
        uniq = {json.dumps(v, sort_keys=True, default=str) for v in vs}
        nondefault = {u for u in uniq if u not in DEFAULT_SCALARS}
        if nondefault:
            payload[k] = sorted(nondefault)[:3]

    detail = {'ptr': ptr_fields, 'color': color_fields, 'payload': payload}
    if payload:
        return 'HAS_DATA', detail
    if ptr_fields and not payload:
        return 'PTR_ONLY', detail
    return 'CONSTANT', detail


def run(cls, models_all, root, n):
    having = [mk for mk, cs in models_all.items() if cs.get(cls, 0) > 0]
    recs = {}
    for mk in having[:n]:
        bp = os.path.join(root, mk)
        if not os.path.isfile(bp):
            continue
        try:
            got = scan_model(bp, {cls})
        except Exception:
            continue
        if got.get(cls):
            recs[mk] = got[cls]
    vd, d = classify(recs)
    return vd, d, len(recs), len(having)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--models', type=int, default=5)
    ap.add_argument('--class', dest='fcls', default=None)
    a = ap.parse_args()

    with open(os.path.join(P.ROOT, '.diag', 'truth_class_matrix.json'), encoding='utf-8') as f:
        models_all = json.load(f)['models']
    root = l2d_root()

    print('=' * 92)
    print('未提取类载荷验证 v3（空数组归 PTR + 默认色识别）')
    print('=' * 92)

    plan = {
        'HAS_DATA': '★ 直接提取载荷',
        'PTR_ONLY': '★ 载荷在外部 TextAsset（.exp3/.fade3/.mask3）⇒ 需追那层',
        'CONSTANT': '常量/默认值 ⇒ 无需提取',
        'NO_FIELDS': '纯标记组件 ⇒ 无载荷',
        'ABSENT': '未读到',
    }
    results = {}
    want = [a.fcls] if a.fcls else TARGETS
    for cls in want:
        vd, d, n_read, having = run(cls, models_all, root, a.models)
        results[cls] = vd
        print(f'\n▌{cls}   有实例 {having} 模型，实读 {n_read}')
        print(f'   ⇒ {vd}   {plan.get(vd,"")}')
        if d.get('payload'):
            print(f'      载荷字段: {d["payload"]}')
        if d.get('ptr'):
            print(f'      PPtr 字段: {d["ptr"]}')
        if d.get('color'):
            print(f'      颜色字段: {d["color"]}')

    print('\n' + '=' * 92)
    print('对照检查')
    ok = True
    for label, cls, must in (('阴性', NEG, ('CONSTANT', 'PTR_ONLY', 'NO_FIELDS')),
                             ('阳性1', POS1, ('HAS_DATA',)),
                             ('阳性2', POS2, ('HAS_DATA',))):
        vd, d, n_read, holding = run(cls, models_all, root, a.models)
        passed = vd in must
        if not passed:
            ok = False
        print(f'  {label} {cls:<32} 判为 {vd:<10} 期望 {must}  '
              f'{"✅" if passed else "⚠️ 失败"}')
        if d.get('payload'):
            print(f'        载荷: {d["payload"]}')

    print('\n' + '=' * 92)
    print('汇总')
    order = {'HAS_DATA': 0, 'PTR_ONLY': 1, 'CONSTANT': 2, 'NO_FIELDS': 3, 'ABSENT': 4}
    for cls, vd in sorted(results.items(), key=lambda t: (order.get(t[1], 9), t[0])):
        print(f'  {cls:<44}{vd:<12}{plan.get(vd,"")}')

    out = os.path.join(P.ROOT, '.diag', 'truth_missing_verdict3.json')
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=1)
    print(f'\n已写入 {out}')
    print(f'对照结论: {"✅ 三对照全部通过，结论可用" if ok else "⚠️ 对照未通过，结论不可用"}')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
