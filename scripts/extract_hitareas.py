#!/usr/bin/env python3
"""从 live2d 源包里提取**游戏真实交互区**（CubismRaycastable），产出 model3 的 HitAreas 真源。

为什么要它（2026-11-01 根因）：前端一直用 `Touch<X>` drawable 字符串去猜判定区，
而游戏真正用的是官方 Cubism SDK 的射线机制 —— `Live2D.Cubism.Framework.Raycasting.CubismRaycastable`
（MonoBehaviour 组件，挂在 GameObject 上）。证据：

  * `global-metadata.dat` 里有 CubismRaycastable / CubismRaycaster / CubismRaycastHit 三个类；
  * `live2d/abeikelongbi_3` 里 MonoBehaviour 共 1401 个，其中 CubismRaycastable **正好 3 个**，
    宿主 GameObject 名 = TouchHead / TouchBody / TouchSpecial；
  * `aersasi_3` 有 67 个（TouchIdle1..47 / TouchDrag1..18 / TouchHead/Body/Special）。

猜法实测结果：262 个模型**无一与真实定义一致**，共漏登记 928 个区（21.4%）——
点名点不动、动作放错，都属于这条。

用法:
  py -3 scripts/extract_hitareas.py              # 全量提取到 .diag/hitareas_truth.json
  py -3 scripts/extract_hitareas.py --probe k    # 只查单个模型并打印
  py -3 scripts/extract_hitareas.py --check      # 与现有 model3 对比，非零退出表示有漂移

产物（`HitAreas` 真源，被 fix_model3.py 读取）：
  { "<模型名>": {"areas": ["TouchHead", ...], "groups": {"TouchIdle6": "idle6", ...}} }

`groups` 是「交互区 → 动作组」的映射，来源优先级：
  ① GameObject 上挂着 CubismMotionController 的动画列表（尚未接，留空）；
  ② 该区同名/近名的动作组（`touch_idle6` / `idle6`）；
  ③ 空 ⇒ 前端按「进入动作前的 idle」回落（既有语义，不再猜编号）。
"""
import os
import sys
import json
import glob
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths as P  # 仓库根与外部工具位置：见 scripts/paths.py（AL_ASSETS_ROOT 可覆盖）

sys.stdout.reconfigure(encoding='utf-8')

TRUTH_PATH = os.path.join(P.ROOT, '.diag', 'hitareas_truth.json')


def _class_names(env):
    """MonoScript 索引：path_id -> 类名。CubismRaycastable 靠它识别，不能按字段猜。"""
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


def _gameobject_names(env):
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
    """读单个 live2d 源包，返回 (区域名列表, 是否成功)。"""
    import UnityPy
    UnityPy.config.FALLBACK_UNITY_VERSION = '2022.3.62f3'
    env = UnityPy.load(bundle_path)
    scripts = _class_names(env)
    gb = _gameobject_names(env)
    areas = []
    for o in env.objects:
        if o.type.name != 'MonoBehaviour':
            continue
        try:
            d = o.read()
            sp = d.m_Script.path_id
        except Exception:
            continue
        if scripts.get(sp) != 'CubismRaycastable':
            continue
        try:
            name = gb.get(d.m_GameObject.path_id, '')
        except Exception:
            name = ''
        if name:
            areas.append(name)
    return areas, True


def _load_l2d_action_map():
    """读 `ship_l2d.json` 的 `draw_able_name → 该区驱动什么` 权威映射。

    🔴 2026-11-02 补上：真源此前只解决「**有哪些区**」，没解决「**每个区播什么**」——
    后者一直是同名猜测（`TouchIdle3 → touch_idle3`）。而权威表明确写着
    `TouchIdle3 → touch_idle4`、`TouchIdle9 → touch_idle3`（编号整体错位）。

    🔴 2026-11-03 关键修正：**一个区可能驱动「动作」也可能驱动「参数」，语义完全不同**。
    此前只收 `action_trigger.action`，于是「参数驱动区」被当作没有映射 ⇒ 退回同名猜测
    ⇒ 与真正的动作区**撞名**。实测 ougen_8（`.diag/diag_name_collision.py`）：
        TouchDrag1  → 参数 BondEyes     （circle 切档）
        TouchDrag6  → 动作 touch_drag1  （action 播动作）   ← 两个都映射成 touch_drag1
        TouchDrag2  → 参数 BondMouth  /  TouchDrag7  → 动作 touch_drag2
        TouchDrag3  → 参数 ChestMoney /  TouchDrag19 → 动作 touch_drag3
    后果（用户实测）：
        · model3 里三个 `Name` 各出现 2 次 ⇒ 判定区标签**画两个**（问题 3）
        · 动画到 idle9 时点 `TouchDrag3`，本该播 `touch_drag3`，却拿到 `ChestMoney`（问题 4）

    ⇒ 现在同时导出两类，各带 `kind`：
        kind='action' → 值为动作组名
        kind='param'  → 值为参数名（前端按 circle/drag 处理）

    返回 {skin_id: {draw 小写: {'kind':..., 'value':...}}}；表缺失时返回 {}。
    """
    p = os.path.join(P.ROOT, 'inputs', 'azdata', 'ship_l2d.json')
    try:
        with open(p, encoding='utf-8') as f:
            rows = json.load(f)
    except Exception:
        return {}
    out = {}
    for v in rows.values():
        if not isinstance(v, dict):
            continue
        draw = str(v.get('draw_able_name') or '').strip().lower()
        if not draw:
            continue
        at = v.get('action_trigger')
        if isinstance(at, dict) and at.get('action'):
            out.setdefault(v.get('ship_skin_id'), {})[draw] = {
                'kind': 'action', 'value': at['action']}
            continue
        param = v.get('parameter')
        if isinstance(param, str) and param and param != 'empty':
            out.setdefault(v.get('ship_skin_id'), {})[draw] = {
                'kind': 'param', 'value': param}
    return out


def _load_skin_to_model():
    """skin_id → 模型 key（painting）。"""
    p = os.path.join(P.ROOT, 'inputs', 'azdata', 'azdata_ship_skin_template.json')
    out = {}
    try:
        with open(p, encoding='utf-8') as f:
            skin = json.load(f)
        for k, v in skin.items():
            if isinstance(v, dict):
                try:
                    out[int(k)] = v.get('painting') or ''
                except (TypeError, ValueError):
                    pass
    except Exception:
        pass
    return out


def match_group(area, groups, authority=None):
    """把交互区名映射到该模型真实存在的**动作组**（只处理「动作驱动区」）。

    🔴 2026-11-03：`authority` 现在是 `{'kind','value'}` 结构。
       · `kind='param'` ⇒ 这个区**驱动参数、不播动作**，返回 None（不参与动作组映射）。
         ⚠️ 这一条是修「同名碰撞」的关键：若不返回 None，参数区会被同名猜测填成
         `touch_drag1`，与真正的动作区 `TouchDrag6 → touch_drag1` 撞名，
         导致 model3 里同一个 `Name` 出现两次（标签画两个 / 点到错目标）。
       · `kind='action'` ⇒ 用 `value` 做权威动作组。

    优先级：
      ① `authority.kind=='action'` —— 权威，编号错位也正确；
      ② 同名猜测 `touch_<x>` / `<x>` —— 真源缺该模型时的兜底；
      ③ None（交给前端轮转）。
    """
    if isinstance(authority, dict):
        if authority.get('kind') != 'action':
            return None                     # 参数驱动区：不是动作组，明确返回 None
        a = str(authority.get('value') or '').strip()
        if a and (not groups or a in groups):
            return a
    elif authority:                          # 兼容旧的纯字符串形态
        a = str(authority).strip()
        if a and (not groups or a in groups):
            return a
    if not groups:
        return None
    body = area[5:] if area.startswith('Touch') else area
    snake = ''
    for i, ch in enumerate(body):
        if ch.isupper() and i > 0 and body[i - 1].islower():
            snake += '_'
        snake += ch.lower()
    for cand in ('touch_' + snake, snake):
        if cand in groups:
            return cand
    return None


def _order_areas(areas):
    """把三个身体部位区固定的排在最前，其余按名字自然序。

    为什么必须定序：源包的 MonoBehaviour 枚举顺序是**散的**（aersasi_3 的第一个
    是 TouchDrag10、lafeiii_3 是 TouchDrag4），直接落盘会让 `HitAreas[0]` 每次含义不同——
    前端下拉/探针（interact_verify 的「点 Head 中心」断言取 hitAreas[0]）全都假定第一个是头部。
    这既是既有回归的契约，也是人看列表时的直觉顺序。
    """
    head = [a for a in areas if a in ('TouchHead', 'TouchBody', 'TouchSpecial')]
    head.sort(key=lambda a: ('TouchHead', 'TouchBody', 'TouchSpecial').index(a))
    rest = [a for a in areas if a not in ('TouchHead', 'TouchBody', 'TouchSpecial')]
    rest.sort()
    return head + rest


def collect(groups_by_model, limit=None):
    pats = sorted(glob.glob(os.path.join(P.AB, 'live2d', '*')))
    if limit:
        pats = pats[:limit]
    # 权威「区名→动作」映射：skin_id → {draw 小写: action}，再按模型 key 归并
    action_by_sid = _load_l2d_action_map()
    sid2model = _load_skin_to_model()
    authority = {}
    for sid, m in action_by_sid.items():
        key = (sid2model.get(sid) or '').lower()
        if key:
            authority.setdefault(key, {}).update(m)
    auth_hits = 0
    truth, failed = {}, []
    for i, p in enumerate(pats, 1):
        key = os.path.basename(p)
        try:
            areas, _ok = extract_one(p)
        except Exception as e:
            failed.append((key, str(e)[:60]))
            continue
        ordered = _order_areas(areas)
        auth = authority.get(key.lower(), {})
        groups_map = {}
        for a in ordered:
            g = match_group(a, groups_by_model.get(key, []), auth.get(a.lower()))
            if g and auth.get(a.lower()):
                auth_hits += 1
            groups_map[a] = g
        truth[key] = {'areas': ordered, 'groups': groups_map}
        if len(pats) <= 20 or i % 50 == 0 or i == len(pats):
            print(f'  [{i}/{len(pats)}] {key}: {len(areas)} 个交互区')
    if auth_hits:
        print(f'  （其中 {auth_hits} 个区的动作来自 ship_l2d 权威表）')
    return truth, failed


def model_groups(model3_path):
    try:
        with open(model3_path, encoding='utf-8') as f:
            d = json.load(f)
        return set((d.get('FileReferences') or {}).get('Motions', {}) or {})
    except Exception:
        return set()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--probe', help='只查一个模型，打印明细')
    ap.add_argument('--check', action='store_true', help='与现有 model3 对比，有漂移则非零退出')
    ap.add_argument('--limit', type=int, default=None)
    args = ap.parse_args()

    # 前置检查：仓库不含资产，clone 后 files/ 与 Output/Live2D 都不在（.gitignore 排除）。
    # 直接 os.listdir 会抛 WinError 3 而看不出「该先做什么」，这里给出可执行的提示。
    missing = [p for p in (P.AB, P.LIVE2D_OUT) if not os.path.isdir(p)]
    if missing:
        print('!! 缺目录，本工具需要「源包 + 已生成的 model3」才能跑：', file=sys.stderr)
        for m in missing:
            print(f'   {m}', file=sys.stderr)
        print('   ① 源包：把游戏 AssetBundles 放到 files/（或设 AL_ASSETS_ROOT）', file=sys.stderr)
        print('   ② 产物：先跑 reconstruct_live2d.py 生成 Output/Live2D', file=sys.stderr)
        return 2

    # 先扫出每个模型的动作组（映射用），来自已产出的 model3
    groups_by_model = {}
    for name in os.listdir(P.LIVE2D_OUT):
        d = os.path.join(P.LIVE2D_OUT, name)
        if not os.path.isdir(d):
            continue
        mp = os.path.join(d, f'{name}.model3.json')
        if os.path.isfile(mp):
            groups_by_model[name] = model_groups(mp)

    if args.probe:
        p = os.path.join(P.AB, 'live2d', args.probe)
        areas, _ = extract_one(p)
        upon = groups_by_model.get(args.probe, set())
        print(f'{args.probe}: {len(areas)} 个真实交互区')
        for a in areas:
            print(f'   {a:20} -> 动作组 {match_group(a, upon)}')
        return 0

    print(f'扫描 {P.AB}\\live2d ...')
    truth, failed = collect(groups_by_model, args.limit)

    os.makedirs(os.path.dirname(TRUTH_PATH), exist_ok=True)
    with open(TRUTH_PATH, 'w', encoding='utf-8') as f:
        json.dump(truth, f, ensure_ascii=False, indent=1)

    total = sum(len(v['areas']) for v in truth.values())
    zero = [k for k, v in truth.items() if not v['areas']]
    print(f'\n模型 {len(truth)} / 交互区 {total} / 解析失败 {len(failed)} / 零交互区 {len(zero)}')
    if failed:
        for k, e in failed[:10]:
            print(f'  !! {k}: {e}')
    if zero:
        print(f'  ⚠️ 零交互区模型（源包无 CubismRaycastable，需回落猜法）: {zero[:8]}{" ..." if len(zero) > 8 else ""}')
    print(f'产物: {TRUTH_PATH}')

    if args.check:
        drift = []
        for k, v in truth.items():
            mp = os.path.join(P.LIVE2D_OUT, k, f'{k}.model3.json')
            if not os.path.isfile(mp):
                continue
            with open(mp, encoding='utf-8') as f:
                d = json.load(f)
            ours = [h.get('Id') for h in (d.get('HitAreas') or [])]
            if ours != v['areas']:
                drift.append((k, len(ours), len(v['areas'])))
        if drift:
            print(f'\n✗ 漂移 {len(drift)} 个模型（现有 model3 与真实定义不一致）')
            for k, a, b in drift[:10]:
                print(f'   {k}: 我们 {a} / 真 {b}')
            return 1
        print('\n✓ 全部对齐')
    return 0 if not failed else 1


if __name__ == '__main__':
    sys.exit(main())
