#!/usr/bin/env python3
"""解析 PTR_ONLY 类的 PPtr 到底指向什么对象（本包内 ScriptableObject？外部文件？）。

## 为什么这是「直接落实真源」的最后一块拼图

`truth_missing_dump3.py` 判出三个类是 `PTR_ONLY`：
```
CubismExpressionController.ExpressionsList   → PPtr
CubismFadeController.CubismFadeMotionList     → PPtr
CubismMaskController._maskTexture             → PPtr
```
而 `truth_textasset_inventory.py` 证明**源包里只有 physics3 一个 TextAsset**。

⇒ 载荷不可能在 TextAsset 里。那只剩三种可能：
1. **本包内的 ScriptableObject**（`CubismExpressionList` / `CubismFadeMotionList` 这类）
   ⇒ **可以提取**，这就是真源
2. **外部 AssetBundle**（`m_FileID != 0` 且是另一个文件）
   ⇒ 需找依赖包，可能不在我们已下的资产里
3. **运行时才创建**（`m_PathID = 0`）
   ⇒ 资产里确实没有，属已知缺口

## 判据
对每个 PPtr：
- `m_FileID == 0` ⇒ 同文件（本 bundle）
  - `m_PathID == 0` ⇒ **空引用**（运行时空）
  - `m_PathID != 0` ⇒ 解析该 path_id 的对象类型 + 名字 + 字段
- `m_FileID != 0` ⇒ 外部文件（查外部引用表 `externals`，打印文件名）

## 三种结局对应三种处置
- 结局 1 ⇒ 立即提取（一次性把表情/淡入淡出/遮罩全部落实）
- 结局 2 ⇒ 记「需要额外资产包」
- 结局 3 ⇒ 记「资产里没有」，闸门放行

用法:
  py -3 scripts/diag/truth_pptr_resolve.py
  py -3 scripts/diag/truth_pptr_resolve.py --class CubismExpressionController
"""
import os
import sys
import json
import argparse
import collections

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')

# 待解析的 (类名, PPtr 字段名)
CASES = [
    ('CubismExpressionController', 'ExpressionsList'),
    ('CubismFadeController', 'CubismFadeMotionList'),
    ('CubismMaskController', '_maskTexture'),
]
SAMPLES = 4
OUT = os.path.join(P.ROOT, '.diag', 'truth_pptr_resolve.json')


def l2d_root():
    root = P.archive_root()
    if not root:
        raise SystemExit('✗ 找不到资产根目录')
    return os.path.join(root, 'files', 'AssetBundles', 'live2d')


def resolve_model(bp, cls, field):
    """读某模型里 cls 组件的 field，解析其 PPtr 指向。"""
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

    # 建 path_id → (obj, 类型) 索引
    by_id = {}
    for o in env.objects:
        by_id[o.path_id] = o

    # externals（外部引用表）
    externals = []
    for f in getattr(env, 'files', {}) or {}:
        externals.append(str(f))

    found = []
    for o in env.objects:
        if o.type.name != 'MonoBehaviour':
            continue
        try:
            cn = scripts.get(o.read().m_Script.path_id, '')
        except Exception:
            continue
        if cn != cls:
            continue
        try:
            tt = o.read_typetree()
        except Exception:
            continue
        ptr = tt.get(field)
        if ptr is None:
            continue
        rec = {'ptr': ptr}
        if isinstance(ptr, dict):
            fid = ptr.get('m_FileID')
            pid = ptr.get('m_PathID')
            rec['file_id'] = fid
            rec['path_id'] = pid
            if fid == 0 and pid and pid in by_id:
                tgt = by_id[pid]
                rec['target_type'] = tgt.type.name
                try:
                    t = tgt.read()
                    rec['target_name'] = getattr(t, 'm_Name', '') or ''
                except Exception:
                    pass
                try:
                    rec['target_typetree'] = tgt.read_typetree()
                except Exception as e:
                    rec['target_typetree_err'] = repr(e)
            elif fid == 0 and pid == 0:
                rec['verdict'] = 'EMPTY_REF'
            elif fid != 0:
                rec['verdict'] = 'EXTERNAL_FILE'
        found.append(rec)
        if len(found) >= SAMPLES:
            break
    return found


def summarize(name, recs):
    """对一组解析结果给结论。"""
    if not recs:
        return 'NOT_FOUND', ''
    gates = collections.Counter()
    for r in recs:
        if r.get('file_id') == 0 and r.get('path_id'):
            gates[f'本包内 {r.get("target_type","?")}'] += 1
        elif r.get('file_id') == 0 and r.get('path_id') == 0:
            gates['EMPTY_REF(path_id=0)'] += 1
        else:
            gates[f'外部文件 file_id={r.get("file_id")}'] += 1
    return ' ; '.join(f'{k}×{v}' for k, v in gates.items()), ''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--class', dest='fcls', default=None)
    a = ap.parse_args()

    with open(os.path.join(P.ROOT, '.diag', 'truth_class_matrix.json'), encoding='utf-8') as f:
        models_all = json.load(f)['models']
    root = l2d_root()

    print('=' * 92)
    print('PTR_ONLY 类的 PPtr 指向解析')
    print('=' * 92)

    all_out = {}
    for cls, field in CASES:
        if a.fcls and a.fcls != cls:
            continue
        having = [mk for mk, cs in models_all.items() if cs.get(cls, 0) > 0]
        print(f'\n▌{cls}.{field}   有实例 {len(having)} 模型')
        recs_all = []
        for mk in having[:SAMPLES]:
            bp = os.path.join(root, mk)
            if not os.path.isfile(bp):
                continue
            try:
                recs = resolve_model(bp, cls, field)
            except Exception as e:
                print(f'   {mk}: 读包失败 {e}')
                continue
            for r in recs:
                r['model'] = mk
                recs_all.append(r)
            print(f'   {mk}: {len(recs)} 个 PPtr')
            for r in recs[:2]:
                print(f'      {json.dumps(r.get("ptr") or r, ensure_ascii=False, default=str)[:200]}')
                if r.get('target_type'):
                    print(f'      ⇒ 本包内 {r["target_type"]} name={r.get("target_name")!r}')
                    if r.get('target_typetree'):
                        s = json.dumps(r['target_typetree'], ensure_ascii=False, default=str)
                        print(f'      目标字段: {s[:300]}')
                elif r.get('verdict') == 'EMPTY_REF':
                    print(f'      ⇒ 空引用（path_id=0）')
                elif r.get('verdict') == 'EXTERNAL_FILE':
                    print(f'      ⇒ 外部文件 file_id={r.get("file_id")}')

        verdict, _ = summarize(cls, recs_all)
        print(f'   ★ 汇总判定: {verdict}')
        all_out[cls] = {'field': field, 'verdict': verdict,
                        'recs': [{k: v for k, v in r.items() if k != 'target_typetree'}
                                 for r in recs_all]}

    print('\n' + '=' * 92)
    print('结论与处置')
    for cls, info in all_out.items():
        v = info['verdict']
        if '本包内' in v:
            print(f'  {cls}: {v}')
            print(f'     ⇒ ★ 可提取！载荷确实是本包里的 ScriptableObject')
        elif 'EMPTY_REF' in v:
            print(f'  {cls}: {v}')
            print(f'     ⇒ 资产里没有载荷（运行时空引用）⇒ 记已知缺口，闸门放行')
        elif '外部文件' in v:
            print(f'  {cls}: {v}')
            print(f'     ⇒ 需额外下载依赖 AssetBundle')
        else:
            print(f'  {cls}: {v}')

    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(all_out, f, ensure_ascii=False, indent=1)
    print(f'\n已写入 {OUT}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
