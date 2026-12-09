"""补符纸状态参数到 motion_chain 的 state_params，并让 touch_drag6/7/8 不回落清零。

## 用户报（2026-12-08）
「第三个符纸没有在动作 8 之后保留，不符合游戏」

## 根因（实测，数据齐全）
```
touch_drag6 末帧: Param163=1 Param162=0 Param164=0   ← 第一张
touch_drag7 末帧: Param163=1 Param162=1 Param164=0   ← 第二张（含第一张）
touch_drag8 末帧: Param163=1 Param162=1 Param164=1   ← 第三张（含前两张）
idle18  末帧: Param163=0 Param162=0 Param164=0       ← 回落即清零！
motion_chain.chain: touch_drag6/7/8 全部 best=idle18
motion_chain.state_params: Param162/163/164 全都不在
⇒ 动作播完回 idle18 ⇒ 三张符纸被清 ⇒ 用户看到「第三张消失了」
```

## 真源语义
`live2ddrag.lua` 的 `type=2` 点击播动作；参数由动作曲线写到末态后，
`_parameterUpdateFlag` 为 true 的参数每帧朝 `parameterTargetValue` 收敛
（= 本页 `state_params` + `__l2DragTarget` 的角色）。
符纸参数是「点击后要跨动作保留的状态量」，不是「动作内的临时动画」。
⇒ 必须进 `state_params`（每帧重申），且 `touch_drag6/7/8` 不应回落清零它们的 idle。

## 判据（数据驱动，不写死模型名）
参数 p 命中当且仅当：
  ① 末值非零的 clip 全部是 `touch_drag*` / `touch_idle*`（交互动作）
  ② 其中至少一个 clip 名 ∈ 真源 `ship_l2d` 的 `draw_able_name`（归一化后）
  ⇒ 该参数是「判定区动作写出的跨动作状态」
这样 Param162/163/164 命中；普通动画参数（idle 里末值非零的）不命中。

## 用法
py -3 scripts/build_talisman_state.py --name feiteliekaer_4          # 预览
py -3 scripts/build_talisman_state.py --name feiteliekaer_4 --apply
py -3 scripts/build_talisman_state.py --all --apply                  # 全库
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
PV = os.path.join(ROOT, 'Output', 'Live2D')
MCP = os.path.join(ROOT, 'Output', 'gallery_v2', 'motion_chain.json')
L2D = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')

# 运行时每帧驱动的参数，不能当持久状态锁
SKIP = re.compile(r'^(ParamEye|ParamMouth|ParamBreath|ParamAngle|ParamBody|'
                  r'ParamHair|Hair_physics|Physics|Param(tou|Wei|Neck))')


def true_action_draws(model):
    """从 ship_l2d 拿该模型所有 draw_able_name → 归一化动作名集合。"""
    skin_ids = set()
    try:
        sk = json.load(io.open(os.path.join(ROOT, 'inputs', 'azdata',
                                            'ship_skin_template.json'), encoding='utf-8'))
        for k, v in sk.items():
            if isinstance(v, dict) and str(v.get('painting') or '') == model:
                skin_ids.add(int(k))
    except Exception:
        return set()
    out = set()
    try:
        rows = json.load(io.open(L2D, encoding='utf-8'))
    except Exception:
        return set()
    for r in (rows if isinstance(rows, list) else rows.values()):
        if not isinstance(r, dict):
            continue
        if skin_ids and r.get('ship_skin_id') not in skin_ids:
            continue
        dn = r.get('draw_able_name')
        if isinstance(dn, str) and dn:
            # TouchDrag6 → touch_drag6；TouchIdle23 → touch_idle23
            out.add(re.sub(r'(?<!^)(?=[A-Z])', '_', dn).lower())
    return out


def action_state_params(model):
    d = os.path.join(PV, model, 'motion')
    if not os.path.isdir(d):
        return {}
    draws = true_action_draws(model)
    hits = {}
    for f in os.listdir(d):
        if not f.endswith('.motion3.json'):
            continue
        group = f[:-len('.motion3.json')]
        try:
            m = json.load(io.open(os.path.join(d, f), encoding='utf-8'))
        except Exception:
            continue
        for c in m.get('Curves') or []:
            cid = c.get('Id')
            cid = cid.get('string') if isinstance(cid, dict) else cid
            if not cid or not isinstance(cid, str) or SKIP.match(cid):
                continue
            sg = c.get('Segments') or []
            if len(sg) < 2 or abs(float(sg[-1])) <= 0.5:
                continue
            hits.setdefault(cid, []).append(group)

    out = {}
    for p, groups in hits.items():
        if not all(g.startswith(('touch_drag', 'touch_idle')) for g in groups):
            continue
        if not any(g in draws for g in groups):
            continue
        out[p] = groups
    return out


def main():
    d = json.load(io.open(MCP, encoding='utf-8'))
    models = d.get('models') or {}
    args = sys.argv[1:]
    names = [args[args.index('--name') + 1]] if '--name' in args else list(models)
    apply = '--apply' in args
    total = 0
    for name in names:
        m = models.get(name)
        if not isinstance(m, dict):
            continue
        cand = action_state_params(name)
        if not cand:
            continue
        sp = m.setdefault('state_params', {})
        sw = m.setdefault('switch_params', {})
        chain = m.setdefault('chain', {})
        added = []
        for p, groups in sorted(cand.items()):
            if p in sp:
                continue
            sp[p] = {'kind': 'action_state', 'source': 'draw_action_end_nonzero'}
            added.append(p)
            # 持久状态不是切换参数
            sw.pop(p, None)
            # 写它的动作回落时不清这些参数
            for g in groups:
                ent = chain.get(g)
                if isinstance(ent, dict):
                    ent['no_pose_keep'] = True
        if added:
            print(f'  {name}: +{len(added)} {added}；'
                  f'no_pose_keep 设置于 {sorted(set(cand[a][0] for a in added))}')
            total += len(added)
    print(f'共 {total} 个状态参数')
    if apply:
        io.open(MCP, 'w', encoding='utf-8', newline='\n').write(
            json.dumps(d, ensure_ascii=False, separators=(',', ':')))
        print(f'[APPLY] {MCP}')
    else:
        print('（预览，加 --apply 写盘）')


if __name__ == '__main__':
    main()