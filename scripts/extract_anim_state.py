#!/usr/bin/env python3
"""从 AnimatorController 的 m_Controller 解析真实动画状态机，产出回落表。

## 为什么需要它（2026-11-02）

游戏资产里有一套**真实的动画状态机**（Unity AnimatorController），
它比我们自建的 `motion_chain.json`（靠「动作→最衔接待机」启发式打分）权威得多：

  · `m_StateMachineConstant.m_DefaultState` = **每个层的默认状态**（真正的"待机"）
  · `m_StateConstant.m_Loop` = **每条 clip 是否循环**（不用再猜）
  · `m_TransitionConstantArray` + `m_ConditionConstantArray` = **什么时候切到哪**
  · `m_TOS` = 全状态全转移的平铺清单（快速对照用）

产物 `Output/gallery_v2/anim_state.json`，结构：
    { "<模型key>": {
        "default": "<默认状态名>",           # 层 0 的 m_DefaultState
        "loops": ["idle", ...],              # m_Loop=True 的 clip 名
        "states": ["idle1", ...],            # 全部状态名
        "transitions": [
            {"from": "<状态或 Entry/AnyState>", "to": "<目标状态>"},
            ...
        ] } }

## 已知边界

- `m_TOS` 里的 `3416296236(Base Layer.touch_idle_list.touch_idle21)` 这种
  「哈希+路径」二元组是 Unity 内部的 (fullPathHash, pathString)，**哈希不可逆**，
  只能用路径串。路径里的 `Base Layer.` 前缀要剥掉。
- 状态名以 `m_TOS` 的短名（如 `idle9`、`touch_drag30`）为准；
  `m_StateConstant` 里只有 `m_NameID` 哈希，**拿不到可读名**，所以两者的名字要
  靠 `m_PathID`/`m_FullPathID` 对齐（同名状态在不同层可能有不同 hash）。

用法：
    py -3 scripts/extract_anim_state.py --name ougen_8      # 单模型
    py -3 scripts/extract_anim_state.py --all               # 全库
"""
import os
import sys
import json
import glob
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')

OUT_PATH = os.path.join(P.OUT, 'gallery_v2', 'anim_state.json')


def _load_controller(bundle):
    """读 bundle 里的 AnimatorController，返回 (controller_obj, clip_name_by_pathid)。"""
    import UnityPy
    UnityPy.config.FALLBACK_UNITY_VERSION = '2022.3.62f3'
    env = UnityPy.load(bundle)
    ctrl = None
    clips = {}
    for o in env.objects:
        if o.type.name == 'AnimatorController' and ctrl is None:
            ctrl = o.read()
        elif o.type.name == 'AnimationClip':
            try:
                d = o.read()
                clips[o.path_id] = d.m_Name
            except Exception:
                pass
    return ctrl, clips


def _strip_layer(s):
    """剥掉 `Base Layer.` / `xxx Layer.` 这类前缀，只留状态短名。"""
    if ' -> ' in s:
        return s  # 转移串原样保留（含 Entry/AnyState）
    for marker in ('.', ' -> '):
        pass
    # 路径形如 "Base Layer.touch_idle_list.touch_idle21" / "touch_drag.touch_drag30"
    if '.' in s:
        return s.split('.')[-1]
    return s


def _split_tos(tos):
    """把 `m_TOS` 拆成 (参数名表, 状态路径表)，键都是 fullPathHash。

    ⚠️ 两类条目混在同一个 list 里（2026-11-02 实测 ougen_8：351 路径 + 199 名字）：
      · 含 `.` 的是**状态路径**：`Base Layer.touch_idle_list.touch_idle25`
      · 不含 `.` 的是**Animator 参数名**：`ActionId` / `Trigger` / `idle`
    早期版本把两类都当状态名塞进 `states`，导致 `states` 里混着 `ActionId`、
    `GravityWeight` 这类参数名。参数名才是读转移条件的前提。
    """
    names, paths = {}, {}
    for h, s in (tos or []):
        if not s or ' -> ' in s:
            continue
        (paths if '.' in s else names)[h] = s
    return names, paths


def _build_dispatch(ctrl, c, clips):
    """从 AnimatorController 抽出**状态机调度真源** → 前端可直接执行。

    2026-11-02 实测结论（ougen_8，193 条状态 / 193 条 AnyState 转移 / 2 层）：
      · **每个 state 自身的 `m_TransitionConstantArray` 全为空**（193/193 都是 0）。
        所以「动作播完沿出边回落」这件事在这套控制器里**根本不存在**，
        全部切状态都是 `AnyState -> X` 的**参数触发**。
      · 193 条 AnyState 转移只用到 2 个 condition mode：
          mode 6 → Equals（用 51 个互斥 idle 阈值证明：idle/idle1..idle50 每个值唯一）
          mode 1 → If（Trigger 参数，长度恒 0）
      · 条件只涉及 3 个参数：`ActionId`(Int) / `Trigger`(Trigger) / `idle`(Int)。
         冗余度极高：`ActionId=1` + `idle=N` 选第 N 号待机；`ActionId=101..151` 选
         `touch_drag..touch_drag50`；`201..251` 选 `touch_idle..touch_idle50`。

    ⇒ 导出成可直接执行的调度表，前端不需要任何「回落查表 / 末帧打分」：
        dispatch[actionId] = [{"idle": N, "state": "idleN"}, ...]

    回落语义（这才是用户要的那张表）：
        某动作播完该回哪个待机 = 它自己的 `ActionId=1` 时 `idle` 参数的取值。
        而这个取值来自配置表 `ship_l2d.json` 的 `action_trigger.target`
        （实测 456 条：target=0 回 idle，target=1 回 idle1，target=10 回 idle10…）
        ——落在那张表里，不在控制器里。控制器只负责「按 (ActionId, idle) 选状态」。
    """
    names, paths = _split_tos(ctrl.m_TOS)

    out = {'actionid': {}, 'params': [], 'target_default': None}
    try:
        vals = c.m_Values.data.m_ValueArray
        for vref in vals:
            v = vref.data if hasattr(vref, 'data') else vref
            nm = names.get(getattr(v, 'm_ID', None))
            if nm:
                out['params'].append({'name': nm, 'type': getattr(v, 'm_Type', None)})
    except Exception:
        pass

    if not c.m_StateMachineArray:
        return out
    sm = c.m_StateMachineArray[0].data
    states = sm.m_StateConstantArray

    for tref in (sm.m_AnyStateTransitionConstantArray or []):
        t = tref.data
        dest = t.m_DestinationState
        if not (0 <= dest < len(states)):
            continue
        st = states[dest].data
        nm = paths.get(st.m_FullPathID, '')
        nm = nm.split('.')[-1] if nm else ''
        if not nm:
            continue
        aid = idle = None
        for cref in (t.m_ConditionConstantArray or []):
            cc = cref.data
            p = names.get(getattr(cc, 'm_EventID', None))
            # mode 6 = Equals（见上面的互斥阈值证明）；其它 mode 暂不参与调度
            if getattr(cc, 'm_ConditionMode', None) != 6:
                continue
            if p == 'ActionId':
                aid = getattr(cc, 'm_EventThreshold', None)
            elif p == 'idle':
                idle = getattr(cc, 'm_EventThreshold', None)
        if aid is None:
            continue
        key = str(int(aid))
        ent = {'state': nm}
        if idle is not None:
            ent['idle'] = int(idle)
        out['actionid'].setdefault(key, []).append(ent)
    # 稳定的遍历顺序：有 idle 的按 idle 排前面，其余按名字
    for k in out['actionid']:
        out['actionid'][k].sort(key=lambda e: (e.get('idle') is None, e.get('idle', 0)))
    return out


def _build_fades(ctrl, c, clips):
    """从 Animator 的 AnyState 转移提取**逐动作转场时长**（真源，SIREN fades.json 同源）。

    游戏把 fade 放在 AnimatorController 的 `m_TransitionDuration`，不在 motion3.json——
    这解释了为什么官方 motion3 的 FadeInTime 恒 0 却不是硬切（我们此前据此全局写死 0，
    见 extract_motions.py L585 注释）。

    m_HasFixedDuration=True ⇒ 绝对秒；False 且非 0 ⇒ 归一化比例，无法折秒 ⇒ 跳过。
    同一 clip 多条转移时长冲突时保留先值（与 SIREN animatorFades 一致）。
    返回 {"default": 众数秒, "transitions": {clip: 秒}}。
    """
    import collections
    out = {'default': None, 'transitions': {}}
    if not c.m_StateMachineArray:
        return out
    sm = c.m_StateMachineArray[0].data
    states = sm.m_StateConstantArray

    def clip_name_of(state):
        try:
            if not state.m_BlendTreeConstantArray:
                return None
            nodes = state.m_BlendTreeConstantArray[0].data.m_NodeArray
            if not nodes:
                return None
            cid = nodes[0].data.m_ClipID
            cl = ctrl.m_AnimationClips
            if cid is None or not (0 <= cid < len(cl)):
                return None
            return clips.get(cl[cid].path_id)
        except Exception:
            return None

    durations = []
    for tref in (sm.m_AnyStateTransitionConstantArray or []):
        t = tref.data
        dest = t.m_DestinationState
        if not (0 <= dest < len(states)):
            continue
        name = clip_name_of(states[dest].data)
        if not name:
            continue
        d = float(getattr(t, 'm_TransitionDuration', 0))
        fixed = getattr(t, 'm_HasFixedDuration', True)
        if not fixed and d != 0:
            continue  # 归一化比例，无法折秒
        durations.append(d)
        out['transitions'].setdefault(name, round(d, 3))

    if durations:
        out['default'] = round(collections.Counter(durations).most_common(1)[0][0], 3)
    return out


def parse_model(bundle_path):
    ctrl, clips = _load_controller(bundle_path)
    if ctrl is None:
        return None
    c = ctrl.m_Controller
    out = {'default': None, 'loops': [], 'states': [], 'transitions': []}

    # 1) m_TOS：全状态 + 全转移的平铺清单（名字最可靠）
    #    ⚠️ 同一 list 里混着参数名（不含 `.`，如 `ActionId`/`Trigger`/`idle`），
    #    它们**不是状态**。早期把两类一起塞进 states，导致 199 个「状态」里有 199-148
    #    个是参数名。用 `_split_tos` 分拣：只有含 `.` 的才是状态路径。
    tos = ctrl.m_TOS or []
    _names, _paths = _split_tos(tos)
    states, trans = set(), []
    for _h, path in tos:
        if not path:
            continue
        if ' -> ' in path:
            trans.append(path)
        elif path in _paths.values():
            nm = _strip_layer(path)
            if nm:
                states.add(nm)

    # 2) m_StateMachineArray：层 0 的默认状态 + 每条状态的 m_Loop
    #    ⚠️ 属性名是 `m_StateMachineArray`（不是 `m_StateMachineConstantArray`）——
    #    2026-11-02 实测：写错名会 AttributeError，而 UnityPy 只在 dir() 里才看得到。
    #    `m_StateConstant` 只有 hash（m_NameID/m_FullPathID）没有可读名，
    #    所以状态名 → clip 名要靠 `m_BlendTreeConstantArray[0].m_NodeArray[0].m_ClipID`
    #    去 controller 的 `m_AnimationClips` 里取 path_id，再查 clip 名表。
    loops = []
    try:
        sm = c.m_StateMachineArray[0].data
        for sref in sm.m_StateConstantArray:
            s = sref.data
            if not getattr(s, 'm_Loop', False):
                continue
            if not s.m_BlendTreeConstantArray:
                continue
            nodes = s.m_BlendTreeConstantArray[0].data.m_NodeArray
            if not nodes:
                continue
            cid = nodes[0].data.m_ClipID
            cl = ctrl.m_AnimationClips
            if cid is not None and 0 <= cid < len(cl):
                nm = clips.get(cl[cid].path_id)
                if nm:
                    loops.append(nm)
        # 默认状态：层 0 默认 state 的 FullPathID 与 m_TOS 里同 hash 的状态名对齐。
        # ⚠️ 不能用 clips 表反查（2026-11-02 实测）：默认 state 的 PathID 是 **state 的**
        # 内部 id，不是 clip 的 path_id ⇒ 在 clips 表里必然查不到，得到 None。
        # m_TOS 的 hash 就是 m_FullPathID，直接对上即可。
        di = sm.m_DefaultState
        if 0 <= di < len(sm.m_StateConstantArray):
            st = sm.m_StateConstantArray[di].data
            fp = st.m_FullPathID
            for h, path in tos:
                if h == fp and ' -> ' not in path:
                    out['default'] = _strip_layer(path)
                    break
            out['default_pid'] = st.m_PathID
    except Exception as e:
        out['err'] = str(e)[:80]

    out['states'] = sorted(states)
    out['loops'] = sorted(set(loops))
    out['transitions'] = trans
    out['dispatch'] = _build_dispatch(ctrl, c, clips)
    out['fades'] = _build_fades(ctrl, c, clips)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--name')
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--out', default=OUT_PATH)
    args = ap.parse_args()

    bundles = sorted(glob.glob(os.path.join(P.AB, 'live2d', '*')))
    if args.name:
        bundles = [b for b in bundles if os.path.basename(b) == args.name]
    elif not args.all:
        sys.exit('必须给 --name 或 --all')

    result = {}
    for b in bundles:
        key = os.path.basename(b)
        try:
            r = parse_model(b)
        except Exception as e:
            print(f'  !! {key}: {e}')
            continue
        if not r:
            print(f'  -- {key}: 无 AnimatorController')
            continue
        result[key] = r
        print(f'  {key}: 状态 {len(r["states"])} / 转移 {len(r["transitions"])} / '
              f'循环 {len(r["loops"])} / 默认 {r.get("default")}')

    if not result:
        sys.exit('没有解析出任何模型')

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, separators=(',', ':'))
    print(f'\n产物: {args.out} ({os.path.getsize(args.out)/1024:.1f} KB / {len(result)} 模型)')


if __name__ == '__main__':
    main()
