#!/usr/bin/env python3
"""恢复真源 `Raycastables` 顺序 → 产出 `hitarea_order.json`。

## 依据（§248-§249）
真源裁决 = `Live2dChar.GetDragPart` 取 **RaycastHit 数组下标最大**者，
而那个下标序 = `CubismRaycaster.Raycastables` 的数组序
= `GetComponentsInChildren<CubismRaycastable>()` 的返回序
= **UnityPy 里 `for o in env.objects` 的遍历序**（`extract_hitareas.py:77`）。

`extract_hitareas.py` 的 `_order_areas` 为了「`HitAreas[0]` 必须是头部」这个契约，
把顺序换成了**字典序** ⇒ 真源优先级信息被丢弃。

## 本脚本
**只读**源包，按 `env.objects` 的原始遍历序，为每个 CubismRaycastable 记录 `order` 下标，
落盘 `Output/gallery_v2/hitarea_order.json`：
```json
{ "ougen_8": { "TouchDrag17": 7, "TouchDrag1": 21, ... } }
```

⚠️ 不改 `model3.json` 的 `HitAreas` 数组（那是既有契约，改了会破坏前端下拉与探针）。
   只**新增**一份顺序表供裁决用。

用法：
  py -3 scripts/diag/extract_raycast_order.py            # 全库
  py -3 scripts/diag/extract_raycast_order.py ougen_8    # 单模型（先验证）
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))

import paths as P

DST = os.path.join(P.OUT, 'gallery_v2', 'hitarea_order.json')


def order_of(bundle_dir):
    """返回 [(gameObject名, 原始遍历下标)] —— 按 `env.objects` 的真实顺序。"""
    import UnityPy

    env = UnityPy.load(bundle_dir)

    # 脚本索引（复用 extract_hitareas 的做法：靠 MonoScript 类名识别，不按字段猜）
    scripts = {}
    for o in env.objects:
        if o.type.name == 'MonoScript':
            try:
                d = o.read()
                pass
            except Exception:
                pass
    # 上面的键口径可能不一致，改用「读 MonoBehaviour 的 m_Script.path_id → MonoScript 对象」直接比对
    script_by_pid = {}
    for o in env.objects:
        if o.type.name != 'MonoScript':
            continue
        try:
            d = o.read()
            script_by_pid[o.path_id] = getattr(d, 'm_ClassName', '') or ''
        except Exception:
            continue

    gb = {}
    for o in env.objects:
        if o.type.name != 'GameObject':
            continue
        try:
            gb[o.path_id] = o.read().m_Name
        except Exception:
            continue

    out = []
    idx = 0                     # ★ 全对象遍历下标（真源枚举序）
    for o in env.objects:
        try:
            if o.type.name != 'MonoBehaviour':
                idx += 1
                continue
            d = o.read()
            sp = d.m_Script.m_PathID
            if script_by_pid.get(sp) == 'CubismRaycastable':
                name = gb.get(d.m_GameObject.m_PathID, '')
                if name:
                    out.append((name, idx))
        except Exception:
            pass
        idx += 1
        idx += 1
    return out


def main():
    仅 = sys.argv[1] if len(sys.argv) > 1 else None

    ab = os.path.join(P.AB, 'live2d')
    if not os.path.isdir(ab):
        print(f'✗ 源包目录不存在: {ab}')
        return 1

    keys = sorted(os.listdir(ab))
    if 仅:
        keys = [k for k in keys if k == 仅]
        if not keys:
            print(f'✗ 源包里没有 {仅}')
            return 1

    print('=' * 88)
    print(f'恢复真源 Raycastables 顺序（{len(keys)} 个模型）')
    print('=' * 88)
    print(f'  源包: {ab}')

    result = {}
    for k in keys:
        p = os.path.join(ab, k)
        # ⚠️ 源包里每个模型是**一个文件**（不是目录）—— 我曾写 os.path.isdir 过滤，
        #    把所有模型都跳过了，表现为「没有产出任何顺序」。
        if not os.path.exists(p):
            continue
        try:
            rows = order_of(p)
        except Exception as e:
            print(f'  {k}: 读取失败 {e}')
            continue
        if not rows:
            continue
        d = {}
        for name, i in rows:
            if name not in d:          # 同名保留第一个（多次挂载罕见）
                d[name] = i
        result[k] = d
        print(f'  {k:<24} {len(d)} 区  首三个: '
              + ', '.join(f'{n}@{o}' for n, o in list(d.items())[:3]))

    if not result:
        print('\n✗ 没有产出任何顺序')
        return 1

    os.makedirs(os.path.dirname(DST), exist_ok=True)
    with open(DST, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    print(f'\n产物: {DST} ({os.path.getsize(DST)//1024} KB)')
    print(f'模型数: {len(result)}')

    # 自验证：与 model3 的 HitAreas 对比，确认「顺序确实不同」
    print('\n【自验证：与既有 HitAreas 字典序对比】')
    m = 'ougen_8'
    if m in result:
        mp3 = os.path.join(P.OUT, 'Live2D', m, f'{m}.model3.json')
        if os.path.isfile(mp3):
            ha = [x.get('Name') for x in (json.load(open(mp3, encoding='utf-8'))
                                          .get('HitAreas') or [])]
            mine = list(result[m].keys())
            print(f'  model3 HitAreas 前 6: {ha[:6]}')
            print(f'  真源枚举序   前 6: {mine[:6]}')
            diff = [i for i in range(min(len(ha), len(mine)) if False else 0, 0)]
            same_pos = sum(1 for i, n in enumerate(mine) if i < len(ha) and ha[i] == n)
            print(f'  同位置相同: {same_pos}/{len(mine)}'
                  + ('  ⇒ **顺序确实不同**（正是被排序丢弃的那份信息）' if same_pos < len(mine)
                     else '  ⇒ 顺序恰好相同'))
        # 打印 TouchDrag17 的相对位置
        o17 = result[m].get('TouchDrag17')
        o1 = result[m].get('TouchDrag1')
        print(f'  真源序 TouchDrag17=@{o17}  TouchDrag1=@{o1}'
              + ('  ⇒ **TouchDrag17 优先于 TouchDrag1**' if (o17 is not None and o1 is not None and o17 < o1)
                 else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main())
