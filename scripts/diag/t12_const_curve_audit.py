#!/usr/bin/env python3
"""T12 判据（离线版）：找出「被动作曲线写死」的参数。

## 先纠正一个前提
`COSTUME_FOLLOW`（子参数镜像源参数）**在真源 Lua 里不存在** ——
`live2ddrag.lua` 只有 4 种 `relation_type`（drag_x / drag_y / action_index / idle），
没有任何「follow」语义。它纯粹是前端为了修 T1 发明的补丁。

⇒ **T12 的目标不该是「找出需要 FOLLOW 的参数对」**（那是为了维护一个自造物），
   而应该是「**找出哪些参数被动作曲线写死**」—— 这才是可判定的客观事实，
   它既能解释 T1，也能预测「玩家设置会被动作曲线覆盖」的所有位置。

## 判据（纯离线，不依赖运行时）
对每个模型的每个 motion3.json：
1. 对每条曲线，判断它是否**恒定为单一值**（所有 Segments 的值都相同）
2. 统计「被写死」的参数清单
3. 与「玩家可交互参数」（ship_l2d 的 drag/action 行）求交集

## 为什么要离线
97.1% 的机制正确性已经靠分派逻辑保证；这条判据要的是**全库规模**的统计，
运行时逐模型跑 842×310 会非常慢。离线读 motion3 的曲线段就够。

## 已知坑（§243 记录）
- 必须**读真实 Curve Id**，不要从旧记录抄名字
- 判断「恒定为常数」要看 **Segments 的实际值**，不是 Curve 数量
"""
import collections
import glob
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
L2D = os.path.join(ROOT, 'Output', 'Live2D')


def curve_is_const(curve):
    """判断一条 Cubism 曲线是否恒定为单一值。

    Segments 格式：`[t0, v0, t1, v1, t2, v2, ...]`（首段是「起点」）
    之后每段以 type 开头：0=Linear(2 值) 1=Bezier(6 值) 2=Stepped(2) 3=InverseStepped(2)
    ⇒ 「恒定」= 所有采样点的值都相同。
    """
    seg = curve.get('Segments') or []
    if not seg:
        return None, None
    # 首段：t0, v0
    if len(seg) < 2:
        return None, None
    v0 = seg[1]
    vals = [v0]
    i = 2
    while i < len(seg):
        t = seg[i]
        if t == 0 or t == 2 or t == 3:      # Linear / Stepped / InverseStepped: 2 个值
            if i + 2 > len(seg) - 1:
                break
            vals.append(seg[i + 1])
            vals.append(seg[i + 2])
            i += 3
        elif t == 1:                        # Bezier: 6 个值
            if i + 6 > len(seg) - 1:
                break
            vals.extend(seg[i + 1:i + 7])
            i += 7
        else:
            break
    lo, hi = min(vals), max(vals)
    is_const = (hi - lo) < 1e-6
    return is_const, (vals[0] if is_const else None)


def main():
    if not os.path.isdir(L2D):
        print(f'✗ 找不到 {L2D}')
        return 1

    models = sorted(d for d in os.listdir(L2D) if os.path.isdir(os.path.join(L2D, d)))
    print('=' * 96)
    print(f'T12 判据：找出「被动作曲线写死」的参数（{len(models)} 个模型）')
    print('=' * 96)

    # 每模型：被写死的参数清单（出现在多少个 motion、写死值 = 什么）
    per_model = {}
    for mk in models:
        mdir = os.path.join(L2D, mk, 'motion')
        if not os.path.isdir(mdir):
            continue
        files = glob.glob(os.path.join(mdir, '*.motion3.json'))
        const_hits = collections.defaultdict(list)     # param -> [(motion, value)]
        total_curves = 0
        for f in files:
            try:
                d = json.load(open(f, encoding='utf-8'))
            except Exception:
                continue
            mname = os.path.basename(f).replace('.motion3.json', '')
            for c in d.get('Curves') or []:
                pid = c.get('Id')
                if not pid:
                    continue
                total_curves += 1
                is_const, val = curve_is_const(c)
                if is_const:
                    const_hits[pid].append((mname, val))
        per_model[mk] = {'files': len(files), 'curves': total_curves,
                         'const': dict(const_hits)}

    # 汇总：哪些参数在「多数动作里被写死」
    print(f'\n【1】被写死参数最多的 20 个（跨模型计数）')
    agg = collections.Counter()
    for mk, v in per_model.items():
        for pid in v['const']:
            agg[pid] += 1
    for pid, n in agg.most_common(20):
        print(f'  {pid:<24} 出现在 {n:>3} 个模型')

    # 与「玩家可交互参数」求交集
    print(f'\n【2】被写死 且 是玩家可交互参数的（T12 核心候选）')
    src = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'),
                         encoding='utf-8'))
    rows = [v for v in src.values() if isinstance(v, dict)]
    interact = collections.defaultdict(set)
    for r in rows:
        p = r.get('parameter')
        if p and p != 'empty':
            sk = r.get('ship_skin_id')
            interact[sk].add(str(p).lower())
        at = r.get('action_trigger')
        if isinstance(at, dict):
            for k in ('parameter',):
                if isinstance(at.get(k), str):
                    interact[r.get('ship_skin_id')].add(at[k].lower())

    # 模型键 ← skin_id 映射
    skin = json.load(open(os.path.join(ROOT, 'inputs', 'azdata',
                                       'azdata_ship_skin_template.json'), encoding='utf-8'))
    id2paint = {}
    for k, v in skin.items():
        if isinstance(v, dict):
            try:
                id2paint[int(k)] = (v.get('painting') or '').lower()
            except (TypeError, ValueError):
                pass

    cand = []
    for mk, v in per_model.items():
        # 该模型对应的 skin_id
        myinter = set()
        for sid, paint in id2paint.items():
            if paint == mk.lower():
                myinter |= {x.lower() for x in interact.get(sid, set())}
        for pid, hits in v['const'].items():
            if pid.lower() in myinter:
                cand.append((mk, pid, len(hits),
                             hits[0][1] if hits else None,
                             [h[0] for h in hits[:3]]))

    cand.sort(key=lambda x: -x[2])
    for mk, pid, n, val, ex in cand[:20]:
        print(f'  {mk:<22} {pid:<22} 写死 {n:>2} 个动作  值={val}  例: {",".join(ex)}')

    print()
    print('=' * 96)
    print('【汇总】')
    print('=' * 96)
    print(f'  扫描模型 {len(per_model)} 个')
    print(f'  被写死参数（唯一名）{len(agg)} 个')
    print(f'  **「被写死 且 玩家可交互」的候选 {len(cand)} 条**')
    print()
    print('''  ⇒ 这批就是「玩家改设置后、播动作时会被曲线覆盖」的真实位置。
     它不是 `COSTUME_FOLLOW` 的候选（真源无 follow 语义），而是：
     **动作曲线写死的值，与玩家可控值冲突 —— 需要在前端「动作期间让路 or 保留玩家值」。**
''')

    # 落盘
    out = os.path.join(ROOT, '.diag', 't12_candidates.json')
    json.dump({'per_model_const': {k: list(v['const'].keys()) for k, v in per_model.items()},
               'candidates': cand}, open(out, 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print(f'  明细已落盘: {out}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
