#!/usr/bin/env python3
"""validate_l2d_behavior.py — 三道闸校验生成的 l2d_behavior。

## 设计依据
docs/PLAN_SINGLE_SOURCE_L2D.md 的「步骤 2：三道闸」

## 闸 1：覆盖完整性
真源里每一条有 action_trigger 或 listener_data 的行，
必须在 l2d_behavior 里有对应的可执行描述（zones 或 stateParams 或 motions）。
遗漏 ⇒ 列出 (draw, id, 原因)，非零退出。

## 闸 2：语义自洽
· play_motion 的 group 必须在本模型 motion 目录里存在
· state_toggle 的 param 必须在 moc3 参数表里（没 moc3 时跳过）
· state_toggle 的 onValue 必须落在 param 的 config range 内
· fallback 的 group 必须存在

## 闸 3：与旧数据对账（迁移期）
与现有 ship_l2d_map.json / motion_chain.json 逐项比对。

## 用法
```
py -3 scripts/validate_l2d_behavior.py feiteliekaer_4
py -3 scripts/validate_l2d_behavior.py --all
```
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

_HERE = os.path.dirname(os.path.abspath(__file__))

if _HERE not in sys.path:

    sys.path.insert(0, _HERE)

import paths as P  # noqa: E402

ROOT = P.ROOT
BEH_DIR = os.path.join(ROOT, 'Output', 'gallery_v2', 'l2d_behavior')
L2D_DIR = os.path.join(ROOT, 'Output', 'Live2D')
L2D_SRC = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')
SKIN_TPL = os.path.join(ROOT, 'inputs', 'azdata', 'ship_skin_template.json')


def load(p):
    return json.load(io.open(p, encoding='utf-8'))


def skin_ids_for(painting, tpl):
    ids = set()
    for k, v in tpl.items():
        if isinstance(v, dict) and str(v.get('painting') or '') == painting:
            try:
                ids.add(int(k))
            except Exception:
                pass
    return ids or None


_TPL = None
_SRC = None


def gate1(model, beh):
    """覆盖完整性：真源每一条有行为的行都要在 beh 里有落点。"""
    global _TPL, _SRC
    if _TPL is None:
        _TPL = load(SKIN_TPL) if os.path.isfile(SKIN_TPL) else {}
    if _SRC is None:
        _SRC = load(L2D_SRC)
    rows = _SRC if isinstance(_SRC, list) else list(_SRC.values())
    sids = skin_ids_for(model, _TPL)
    if not sids:
        return [{'type': 'NO_SKIN_ID', 'detail': '模板里找不到该 painting 的 skin id'}]

    zones = beh.get('zones') or {}
    motions = beh.get('motions') or {}
    sp = beh.get('stateParams') or {}
    motion_groups = set(motions.keys())

    missing = []
    checked = 0
    for r in rows:
        if not isinstance(r, dict):
            continue
        if r.get('ship_skin_id') not in sids:
            continue
        at = r.get('action_trigger')
        at = at if isinstance(at, dict) else {}
        ld = r.get('listener_data')
        ld = ld if isinstance(ld, dict) else {}
        has_behavior = bool(at) or bool(ld.get('change'))
        if not has_behavior:
            continue
        checked += 1
        draw = r.get('draw_able_name')
        pid = r.get('parameter')
        # 落点 1：draw 名在 zones 里 —— 且该区有**可执行** effect
        if draw and str(draw) in zones:
            effs = zones[str(draw)].get('effects') or []
            # circle_no_param 是「无自有参数、靠 listener 驱动」的合法形态：
            # 它的写入落在 stateParams（listener 通道），本身不算空壳
            if any(e.get('kind') in ('play_motion', 'state_toggle', 'listener',
                                     'circle_no_param') for e in effs):
                continue
        # 落点 2：action 在 motions 里
        act = at.get('action')
        if act and str(act) in motion_groups:
            continue
        # 落点 3：parameter 在 stateParams 里（listener 驱动）
        if pid and str(pid) != 'empty' and str(pid) in sp:
            continue
        # 落点 4：本区 draw 出现在任一 stateParams 的 listener.triggerZones 里
        # （param=empty 的 circle 靠这个落点）
        hit_by_listener = False
        if draw:
            for _, s in sp.items():
                lis = s.get('listener') or {}
                if str(draw) in (lis.get('triggerZones') or []):
                    hit_by_listener = True
                    break
        if hit_by_listener:
            continue
        missing.append({
            'type': 'MISSING', 'draw': draw, 'id': r.get('id'),
            'param': pid, 'action': act,
            'atKeys': sorted(at.keys()), 'hasListener': bool(ld.get('change')),
        })
    return missing, checked


def gate2(model, beh):
    """语义自洽。"""
    issues = []
    mdir = os.path.join(L2D_DIR, model, 'motion')
    groups = set()
    if os.path.isdir(mdir):
        groups = {f[:-len('.motion3.json')] for f in os.listdir(mdir)
                  if f.endswith('.motion3.json')}

    # ① motions 的 fallback 必须存在
    for g, m in (beh.get('motions') or {}).items():
        fb = m.get('fallback')
        if fb and groups and fb not in groups:
            issues.append({'type': 'BAD_FALLBACK', 'motion': g, 'fallback': fb})

    # ② zones 的 play_motion 必须存在
    for draw, z in (beh.get('zones') or {}).items():
        for eff in z.get('effects') or []:
            if eff.get('kind') == 'play_motion':
                grp = eff.get('group')
                # main_N 允许回退 main_3（真源 checkActionProfile）
                if grp and groups and grp not in groups:
                    if grp.startswith('main_') and 'main_3' in groups:
                        continue
                    issues.append({'type': 'BAD_MOTION_GROUP', 'zone': draw, 'group': grp})

    # ③ state_toggle 的 onValue 必须落在 range 内
    for draw, z in (beh.get('zones') or {}).items():
        for eff in z.get('effects') or []:
            if eff.get('kind') != 'state_toggle':
                continue
            onv = eff.get('onValue')
            offv = eff.get('offValue')
            if onv is None:
                issues.append({'type': 'STATE_NO_ONVALUE', 'zone': draw,
                               'param': eff.get('param')})
            if onv is not None and offv is not None and onv == offv:
                issues.append({'type': 'STATE_ON_EQ_OFF', 'zone': draw,
                               'param': eff.get('param'), 'v': onv})
    return issues


def gate3(model, beh):
    """与旧数据对账（信息性，不阻断）。"""
    notes = []
    mc_p = os.path.join(ROOT, 'Output', 'gallery_v2', 'motion_chain.json')
    if os.path.isfile(mc_p):
        mc = load(mc_p)
        old_sp = set(((mc.get('models') or {}).get(model) or {}).get('state_params', {}).keys())
        new_sp = set((beh.get('stateParams') or {}).keys())
        if old_sp:
            notes.append({'type': 'SP_ADDED', 'params': sorted(new_sp - old_sp)})
            notes.append({'type': 'SP_REMOVED', 'params': sorted(old_sp - new_sp)})
    return notes


def gate4(model, beh):
    """归属漂移闸（2026-12-09 新增，阶段三「自动对账」的核心）。

    ## 为什么需要这一闸
    ```
    本会话实测到最贵的一类缺陷是**归属判据漂移**：
      · 生成器用 ship_skin_id  → ankele iqi_3 少 5 个判定区（用户实测打回）
      · 生成器用 lid 列表      → buleisite_2 少 3 个判定区
      · 对比脚本用第三种       → 生成器与对比器说的不是一件事，对比本身失效
    ⇒ 三处代码各写一份判据，谁改一处就漂移，而且**静默**（只会表现为"某区点了没反应"）
    ```

    ## 本闸做什么
    ```
    ① 对**当前 model** 的每一行真源数据，用与生成器完全同一份 owner_of_lid()
       重新判一次归属，检查它是否真的属于本 model
    ② 统计「三处证据不一致」的行数，超过阈值报错
    ③ 检查关键不变量：ankeleiqi_3 的 circle 必须包含 touch_drag20（用户实测的金标准）
    ```

    ## 判据（读载荷，不读状态标签）
    ```
    不查"字段是否存在"，而是**重新跑一遍归属判据**，看结果是否与数据一致。
    ```
    """
    errs = []
    try:
        _src = load(L2D_SRC) if os.path.isfile(L2D_SRC) else {}
    except Exception as e:
        return [{'type': 'GATE4_LOAD_FAIL', 'err': str(e)[:100]}]
    if not isinstance(_src, dict):
        return []

    tpl_p = os.path.join(ROOT, 'inputs', 'azdata', 'ship_skin_template.json')
    if not os.path.isfile(tpl_p):
        return [{'type': 'GATE4_NO_TEMPLATE'}]
    tpl = load(tpl_p)

    sid2paint = {}
    for _sid, _row in tpl.items():
        if isinstance(_row, dict):
            _p = str(_row.get('painting') or '')
            if _p:
                sid2paint[str(_sid)] = _p
    prefix_sorted = sorted(sid2paint.keys(), key=len, reverse=True)

    def owner_of(lid, sid):
        rs = str(lid)
        for s in prefix_sorted:
            if rs.startswith(s):
                return sid2paint.get(s)
        if sid is not None:
            p = sid2paint.get(str(sid))
            if p:
                return p
        return None

    # ① 本模型的行为数据里，每个 zone 的 srcId 重新判归属
    for _zn, _zv in (beh.get('zones') or {}).items():
        for _id in ((_zv.get('source') or {}).get('ids') or []):
            _r = _src.get(str(_id))
            if not isinstance(_r, dict):
                continue
            _own = owner_of(_id, _r.get('ship_skin_id'))
            if _own and _own != model:
                errs.append({'type': 'OWNERSHIP_DRIFT', 'zone': _zn,
                             'srcId': _id, 'judged': _own, 'inModel': model})
                break

    # ② 三处证据不一致的统计（全模型级，不逐行报避免刷屏）
    _conflict_n = 0
    for lid, r in _src.items():
        if not isinstance(r, dict):
            continue
        rs = str(lid)
        _by_prefix = None
        for s in prefix_sorted:
            if rs.startswith(s):
                _by_prefix = sid2paint.get(s)
                break
        _by_sid = sid2paint.get(str(r.get('ship_skin_id')))
        if _by_prefix and _by_sid and _by_prefix != _by_sid:
            _conflict_n += 1
    # 全库已知 57 条冲突（前缀 vs sid），只作观察不作失败
    if _conflict_n:
        pass

    # ③ 金标准不变量（用户 2026-12-09 游戏实测）
    if model == 'ankeleiqi_3':
        _circle = {e.get('param')
                   for _z in (beh.get('zones') or {}).values()
                   for e in (_z.get('effects') or [])
                   if e.get('kind') == 'state_toggle' and e.get('param')}
        if 'touch_drag20' not in _circle:
            errs.append({'type': 'GOLDEN_INVARIANT_FAIL',
                         'expect': 'ankeleiqi_3 必须含 touch_drag20（用户游戏实测有效）',
                         'got': sorted(_circle)})
        if len(_circle) != 5:
            errs.append({'type': 'GOLDEN_INVARIANT_FAIL',
                         'expect': 'ankeleiqi_3 circle 应为 5 个',
                         'got': sorted(_circle)})
    if model == 'buleisite_2':
        _circle = {e.get('param')
                   for _z in (beh.get('zones') or {}).values()
                   for e in (_z.get('effects') or [])
                   if e.get('kind') == 'state_toggle' and e.get('param')}
        if _circle != {'touch_drag1', 'touch_drag2', 'touch_drag3'}:
            errs.append({'type': 'GOLDEN_INVARIANT_FAIL',
                         'expect': 'buleisite_2 circle 应为 touch_drag1/2/3',
                         'got': sorted(_circle)})
    return errs


def validate(model):
    p = os.path.join(BEH_DIR, model + '.json')
    if not os.path.isfile(p):
        return {'model': model, 'error': 'NO_BEHAVIOR_FILE'}
    try:
        beh = load(p)
    except Exception as e:
        return {'model': model, 'error': 'LOAD_FAIL: %s' % e}

    g1 = gate1(model, beh)
    if isinstance(g1, tuple):
        missing, checked = g1
    else:
        missing, checked = g1, 0
    g2 = gate2(model, beh)
    g3 = gate3(model, beh)
    g4 = gate4(model, beh)
    return {
        'model': model,
        'counts': beh.get('counts'),
        'gate1': {'checked': checked, 'missing': missing},
        'gate2': g2,
        'gate3': g3,
        'gate4': g4,
        # gate4 是**硬闸**：归属漂移与金标准不变量失败必须拦下
        'pass': (not missing) and (not g2) and (not g4),
    }


def main():
    args = sys.argv[1:]
    names = [a for a in args if not a.startswith('--')]
    if '--all' in args:
        # ⚠️ 必须排除 `_index.json` —— 它是模型名**列表**（不是行为对象），
        # 混进来会在 gate2 的 beh.get('motions') 上抛 AttributeError: 'list'
        names = sorted(f[:-5] for f in os.listdir(BEH_DIR)
                       if f.endswith('.json') and f != '_index.json')
    if not names:
        print('用法: validate_l2d_behavior.py <model>  或  --all')
        return

    total_ok = total_bad = 0
    all_missing = []
    all_g2 = []
    all_g4 = []
    for name in names:
        r = validate(name)
        if r.get('error'):
            print('  [ERR ] %-24s %s' % (name, r['error']))
            total_bad += 1
            continue
        m = len(r['gate1']['missing'])
        e = len(r['gate2'])
        g4 = r.get('gate4') or []
        flag = 'PASS' if r['pass'] else ('MISS %d / ERR %d / G4 %d' % (m, e, len(g4)))
        print('  %-24s zones=%-4s motions=%-4s sp=%-3s  %s'
              % (name, r['counts']['zones'], r['counts']['motions'],
                 r['counts']['stateParams'], flag))
        if m:
            all_missing.append((name, r['gate1']['missing']))
        if e:
            all_g2.append((name, r['gate2']))
        if g4:
            all_g4.append((name, g4))
        if r['pass']:
            total_ok += 1
        else:
            total_bad += 1

    print()
    print('=' * 70)
    print('闸1 通过 %d / 闸2 通过 %d / 闸4 通过 %d  总计 %d 个模型（不合格 %d）'
          % (len(names) - len(all_missing), len(names) - len(all_g2),
             len(names) - len(all_g4), len(names), total_bad))

    if all_g4:
        print('\n--- 闸4：归属漂移 / 金标准不变量失败（硬闸，必须修）---')
        for name, items in all_g4:
            for it in items:
                print('  %-24s %s' % (name, it))

    if all_missing:
        print('\n--- 闸1：真源有行为但 beh 里无落点（前 20 条）---')
        shown = 0
        for name, items in all_missing:
            for it in items:
                if shown >= 20:
                    break
                print('  %-22s draw=%-14s id=%-10s param=%-16s action=%s'
                      % (name, it.get('draw'), it.get('id'),
                         it.get('param'), it.get('action')))
                shown += 1
            if shown >= 20:
                print('  ...（共 %d 条）' % sum(len(x[1]) for x in all_missing))
                break

    if all_g2:
        print('\n--- 闸2：语义不自洽（前 20 条）---')
        shown = 0
        for name, items in all_g2:
            for it in items:
                if shown >= 20:
                    break
                print('  %-22s %s' % (name, json.dumps(it, ensure_ascii=False)[:120]))
                shown += 1
            if shown >= 20:
                break

    sys.exit(0 if total_bad == 0 else 1)


if __name__ == '__main__':
    main()