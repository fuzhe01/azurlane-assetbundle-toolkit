#!/usr/bin/env python3
"""C4 真源：完整 dump `Live2dChar` 组件的**所有**序列化字段（不只之前那 4 个）。

背景（这一轮的关键突破）：
  用户一直说「游戏里肯定有 C4 相关设置」。之前我把 `Live2dChar` 只当成
  「拖拽手感参数容器」（`DragRateX/Y/DampingTime/ResponseClick`），
  于是 `extract_l2d_runtime_meta.py` 只提取这 4 个字段。

  但通过解析 `global-metadata.dat`（`scripts/diag/md_resolve_v31.py`，
  三把标尺校准：CubismRaycastable / CubismDisplayInfoParameterName / Live2dChar），
  读出 `Live2dChar` 实际有 **32 个字段**，其中这些**从未被读过**：

      touchParts       ← 触摸区列表
      DragParts        ← 拖拽区列表
      hitResults       ← 射线命中结果（运行时）
      raycaster        ← CubismRaycaster 引用
      react            / reactMotions / reactPos
      DragCheckRate    / ignoreReact
      FinishAction     / EventAction
      paraRanges       / phyCtrl / _CustomParameterDic

  ⇒ `touchParts` / `DragParts` 很可能就是 **C4 判据的载体**
    （"哪些区算触摸区 / 拖拽区"），比 `CubismRaycastable` 的 `{Precision}` 信息量大得多。

方法名（同样从 md 读出，供定位语义）：
  SetTouchParts / GetTouchPart / SetDragParts / GetDragPart /
  SetCenterPart / SetParaRange / FixedReactRange / IgonreReactPos

用法:
  py -3 scripts/diag/c4_live2dchar_dump.py --ship ougen_8
  py -3 scripts/diag/c4_live2dchar_dump.py --ship ougen_8 --full
  py -3 scripts/diag/c4_live2dchar_dump.py --survey 20      # 抽查 20 个模型统计字段非空率
"""
import os
import sys
import json
import argparse
import collections

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')

# md 里读出的 Live2dChar 字段顺序（用于标注哪些是已知、哪些是新增）
KNOWN_OLD = {'DragRateX', 'DragRateY', 'DampingTime', 'ResponseClick'}
NEW_INTEREST = ['touchParts', 'DragParts', 'hitResults', 'raycaster', 'react',
                'reactMotions', 'reactPos', 'DragCheckRate', 'ignoreReact',
                'FinishAction', 'EventAction', 'paraRanges', 'phyCtrl',
                '_CustomParameterDic', 'touchParts', 'mouseInputDown', 'mouseInputUp']


def l2d_root():
    root = P.archive_root()
    if not root:
        raise SystemExit('✗ 找不到资产根目录')
    return os.path.join(root, 'files', 'AssetBundles', 'live2d')


def bundle_path(root, ship):
    for c in (os.path.join(root, ship), os.path.join(root, ship + '.bundle')):
        if os.path.exists(c):
            return c
    return None


def dump_ship(root, ship, full=False):
    import UnityPy
    UnityPy.config.FALLBACK_UNITY_VERSION = '2022.3.62f3'
    bp = bundle_path(root, ship)
    if not bp:
        print(f'  ✗ {ship}: 包不存在')
        return None
    env = UnityPy.load(bp)

    scripts = {}
    for o in env.objects:
        if o.type.name != 'MonoScript':
            continue
        try:
            d = o.read()
            scripts[o.path_id] = getattr(d, 'm_ClassName', '') or getattr(d, 'm_Name', '')
        except Exception:
            pass
    gb = {}
    for o in env.objects:
        if o.type.name != 'GameObject':
            continue
        try:
            gb[o.path_id] = o.read().m_Name
        except Exception:
            pass

    found = []
    for o in env.objects:
        if o.type.name != 'MonoBehaviour':
            continue
        try:
            d = o.read()
            if scripts.get(d.m_Script.path_id) != 'Live2dChar':
                continue
        except Exception:
            continue
        gname = ''
        try:
            gname = gb.get(d.m_GameObject.path_id, '')
        except Exception:
            pass
        tt = None
        try:
            tt = o.read_typetree()
        except Exception as e:
            tt = {'_error': repr(e)}
        found.append((gname, tt))
    return {'ship': ship, 'chars': found}


def show(res, full=False):
    if not res:
        return
    print(f'\n=== {res["ship"]} : Live2dChar × {len(res["chars"])} ===')
    for gname, tt in res['chars']:
        print(f'  GO="{gname}"')
        if full:
            print(f'    全部字段: {json.dumps(tt, ensure_ascii=False, default=str)[:2500]}')
        else:
            for k, v in tt.items():
                if k.startswith('m_') and k not in ('m_Name',):
                    continue
                mark = ''
                if k in KNOWN_OLD:
                    mark = '  (已提取)'
                elif any(x in k for x in ('touch', 'Touch', 'Drag', 'hit', 'Hit', 'ray', 'react', 'React')):
                    mark = '  ★ 命中/交互相关'
                sval = json.dumps(v, ensure_ascii=False, default=str) if not isinstance(v, (int, float, str, bool, type(None))) else repr(v)
                if len(sval) > 160:
                    sval = sval[:160] + '…'
                print(f'    {k:24s} = {sval}{mark}')


def survey(root, n):
    ships = sorted(os.listdir(root))[:n]
    nonempty = collections.Counter()
    total = 0
    for s in ships:
        r = dump_ship(root, s)
        if not r or not r['chars']:
            continue
        total += 1
        for gname, tt in r['chars']:
            for k, v in tt.items():
                if k.startswith('m_') and k not in ('m_Name',):
                    continue
                if v not in (None, '', [], {}, 0, 0.0, False):
                    nonempty[k] += 1
    print(f'\n=== 抽查 {total} 个模型的 Live2dChar 字段非空率 ===')
    for k, c in nonempty.most_common(40):
        print(f'  {k:26s} {c}/{total}')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ship', action='append', default=None)
    ap.add_argument('--full', action='store_true')
    ap.add_argument('--survey', type=int, default=0)
    a = ap.parse_args()
    root = l2d_root()
    print(f'live2d 根 = {root}')

    if a.survey:
        survey(root, a.survey)
        return 0

    ships = a.ship or ['ougen_8', 'aersasi_3', 'yilishabai_6']
    for s in ships:
        show(dump_ship(root, s, a.full), a.full)
    return 0


if __name__ == '__main__':
    sys.exit(main())
