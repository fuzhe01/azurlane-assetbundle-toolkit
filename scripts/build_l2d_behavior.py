#!/usr/bin/env python3
"""build_l2d_behavior.py — 从真源一次性生成自洽的 Live2D 行为描述。

## 设计依据
docs/PLAN_SINGLE_SOURCE_L2D.md

## 输入（全部是真源或接近真源）
```
inputs/azdata/ship_l2d.json                    区定义 + action_trigger + listener_data
Output/Live2D/<model>/motion/*.motion3.json    曲线末值 + 时长
Output/Live2D/<model>/*.moc3                   参数表 + drawable 表（可选，用于校验）
```

## 输出
```
Output/gallery_v2/l2d_behavior/<model>.json
```

## 结构
```json
{
  "model": "feiteliekaer_4",
  "generated": "2026-12-09",
  "sources": { "ship_l2d": "inputs/azdata/ship_l2d.json",
               "motion": "Output/Live2D/feiteliekaer_4/motion/" },
  "zones": {
    "TouchDrag25": {
      "source": { "id": 40314325 },
      "geometry": { "kind": "circle" },
      "trigger": { "type": 2, "typeName": "DRAG_CLICK_ACTION",
                   "ignoreAction": true, "focus": false, "down": false },
      "effects": [
        { "kind": "state_toggle", "param": "touch_drag25",
          "onValue": 1, "offValue": 0, "startValue": 0,
          "mode": 1, "blend": "Override", "smoothMs": 100 }
      ]
    }
  },
  "motions": {
    "touch_drag6": { "duration": 1.267,
                     "endState": { "Param163": 1 },
                     "fallback": "idle21" }
  },
  "stateParams": { "Param163": { "writtenBy": [...], "endValues": {...} } },
  "counts": { "zones": 107, "motions": 110, "stateParams": 3 }
}
```

## 用法
```
py -3 scripts/build_l2d_behavior.py feiteliekaer_4            # 单模型预览
py -3 scripts/build_l2d_behavior.py feiteliekaer_4 --apply    # 写盘
py -3 scripts/build_l2d_behavior.py --all --apply             # 全库
```
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ROOT = r'D:\azurlane-assetbundle-toolkit'
L2D_SRC = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')
L2D_DIR = os.path.join(ROOT, 'Output', 'Live2D')
OUT_DIR = os.path.join(ROOT, 'Output', 'gallery_v2', 'l2d_behavior')
SKIN_TPL = os.path.join(ROOT, 'inputs', 'azdata', 'ship_skin_template.json')

# action_trigger.type → 类型名（真源 live2dpainting.lua）
TYPE_NAMES = {
    1: 'DRAG_TIME_ACTION', 2: 'DRAG_CLICK_ACTION', 3: 'DRAG_DOWN_ACTION',
    4: 'DRAG_RELATION_XY', 5: 'DRAG_RELATION_IDLE', 6: 'DRAG_CLICK_MANY',
    7: 'DRAG_LISTENER_EVENT', 8: 'DRAG_DOWN_TOUCH', 9: 'DRAG_CLICK_PARAMETER',
    10: 'DRAG_PARAMETER_MOVE', 11: 'DRAG_PARAMETER_RANGE', 13: 'DRAG_ANIMATION_PLAY',
    14: 'DRAG_MOVE_DOWN_UP', 15: 'DRAG_GAME_XIAQI',
}

BLEND = {1: 'Override', 2: 'Additive', 3: 'Multiply'}


def load(p):
    return json.load(io.open(p, encoding='utf-8'))


def skin_ids_for(painting):
    """painting 名 → 可能的 skin_id 集合（用于从 ship_l2d 的 2000+ 行里筛本模型的）。"""
    if not os.path.isfile(SKIN_TPL):
        return None
    tpl = load(SKIN_TPL)
    ids = set()
    for k, v in tpl.items():
        if isinstance(v, dict) and str(v.get('painting') or '') == painting:
            try:
                ids.add(int(k))
            except Exception:
                pass
    return ids or None


def motion_dir(model):
    d = os.path.join(L2D_DIR, model, 'motion')
    return d if os.path.isdir(d) else None


def read_motion(mdir, group):
    """读一个动作的时长与各参数曲线末值。

    ## Segments 的真实结构（实测 feiteliekaer_4/touch_drag6/Param163）
    ```
    [0.0, 0.0, 0, 0.083, 0.0, 0, 0.35, 1.0, 0, 1.267, 1.0]
     └─────┬────┘ └──┬──┘ └──┬──┘ └──┬───┘ └──┬───┘ └──┬──┘
        段1起点    段1值  段2tag 段2x   段2值  段3tag 段3...
    ```
    **是扁平数组**，不是嵌套列表：
      · 第 0 个元素 = 段数（`0.0` 是首段的起点时间，不是段数；见下方修正）
      · 之后每组 [tag, x, v] 或 [tag, x, v, c1, c2, c3]（tag=1 贝塞尔）
    ⚠️ 我第一版按「首元素是段数」解析，得到 endState 恒空 ⇒ stateParams=0。
       实测这条曲线的首元素是 0.0（起点时间），不是段数。
    ## 正确读法
    从索引 0 开始：取 (x, v) 对；遇到 tag 时按 tag 的类型跳过对应个数。
    ```
    tag = 0  线性：x, v
    tag = 1  贝塞尔：x, v, c1x, c1y, c2x, c2y
    tag = 2  步进：x, v
    tag = 3  逆步进：x, v
    ```
    ⇒ 末值 = 最后一个 (x, v) 对里的 v。
    """
    p = os.path.join(mdir, group + '.motion3.json')
    if not os.path.isfile(p):
        return None
    try:
        d = load(p)
    except Exception:
        return None
    dur = d.get('Meta', {}).get('Duration')
    end = {}
    for c in d.get('Curves') or []:
        cid = c.get('Id')
        cid = cid.get('string') if isinstance(cid, dict) else cid
        if not cid:
            continue
        seg = c.get('Segments') or []
        if not seg:
            continue
        # 扁平解析：i 指向 (x, v)；tag 在前
        last_v = None
        i = 0
        n = len(seg)
        # 第一段没有 tag
        if n >= 2:
            last_v = seg[1]
            i = 2
        while i < n:
            tag = seg[i]
            if not isinstance(tag, (int, float)):
                break
            tag = int(tag)
            if i + 2 >= n:
                break
            x = seg[i + 1]
            v = seg[i + 2]
            last_v = v
            i += 3
            if tag == 1:            # 贝塞尔还有 4 个控制点
                i += 4
        if last_v is not None:
            try:
                end[str(cid)] = round(float(last_v), 4)
            except Exception:
                pass
    return {'duration': dur, 'endState': end}


def build_model(model):
    rows_all = load(L2D_SRC) if not hasattr(build_model, '_cache') else build_model._cache
    if not hasattr(build_model, '_cache'):
        build_model._cache = rows_all
    rows = rows_all if isinstance(rows_all, list) else list(rows_all.values())

    sids = skin_ids_for(model)
    mine = []
    for r in rows:
        if not isinstance(r, dict):
            continue
        if sids is not None:
            if r.get('ship_skin_id') not in sids:
                continue
        mine.append(r)

    if not mine:
        return None, f'ship_l2d 里找不到该模型的任何行（skin ids={sorted(sids)[:5] if sids else "?"}）'

    mdir = motion_dir(model)
    if not mdir:
        return None, f'无 motion 目录：{os.path.join(L2D_DIR, model, "motion")}'

    # ── zones ──
    zones = {}
    for r in mine:
        draw = r.get('draw_able_name')
        if not draw:
            continue
        at = r.get('action_trigger')
        at = at if isinstance(at, dict) else {}
        ld = r.get('listener_data')
        ld = ld if isinstance(ld, dict) else None
        ata = r.get('action_trigger_active')
        ata = ata if isinstance(ata, dict) else None
        param = r.get('parameter')
        pname = str(param) if param and param != 'empty' else None

        ty = at.get('type')
        trig = {
            'type': ty,
            'typeName': TYPE_NAMES.get(ty, 'UNKNOWN'),
            'ignoreAction': (r.get('ignore_action') == 1),
            'focus': bool(r.get('focus')),
            'down': bool(r.get('down') or at.get('down')),
            'time': r.get('time') if isinstance(r.get('time'), (int, float)) else at.get('time'),
            'clickCd': r.get('click_cd') if isinstance(r.get('click_cd'), list) else None,
        }

        effects = []
        action = at.get('action')
        # ① 播动作
        if action:
            grp = str(action)
            if grp == 'idle' and ata and isinstance(ata.get('idle'), (int, float)) and ata['idle'] > 0:
                grp = 'idle%d' % int(ata['idle'])
            effects.append({'kind': 'play_motion', 'group': grp,
                            'target': at.get('target'),
                            'source': 'action_trigger.action'})
        # ② 状态开关（circle）
        # ## ⚠️ `param=="empty"` 的 circle 行不在此生成（真源实测 43 条）
        # ```
        # 真源 id=40314326（TouchDrag26）：parameter="empty"、at={circle:true,target:5}
        # 这类行**没有自己的参数名** ⇒ 写不了 state_toggle
        # 它们的真实目标是「被别的行的 listener_data.change 驱动」：
        #   TouchDrag26 → 被 touch_drag26 的 listener 驱动
        #   TouchDrag31 → 被 Param329 驱动
        #   TouchDrag33 → 被 Param322 驱动
        # ⇒ 落点是 listener 通道（已在 stateParams 里生成），不在 effects 里
        # ⇒ 闸 1 会把它们判为「有行为无落点」，需要在闸门里认 listener 落点
        # ```
        if at.get('circle') and pname:
            rng = r.get('range') if isinstance(r.get('range'), list) else [0, 1]
            effects.append({
                'kind': 'state_toggle', 'param': pname,
                'onValue': at.get('target'),
                'offValue': rng[0],
                'startValue': r.get('start_value'),
                'mode': r.get('mode'),
                'blend': BLEND.get(r.get('mode') or 1, 'Override'),
                'smoothMs': r.get('smooth'),
                'source': 'action_trigger.circle + parameter + range',
            })
        elif at.get('circle') and not pname:
            # 记录「本区无自有参数，靠 listener 驱动」——供闸 1 与页面识别
            effects.append({
                'kind': 'circle_no_param',
                'onValue': at.get('target'),
                'range': r.get('range'),
                'note': 'parameter=empty；真实写入由 listener_data.change 完成',
                'source': 'action_trigger.circle + parameter=empty',
            })
        # ③ listener 相对/绝对变更
        if ld and isinstance(ld.get('change'), list) and ld['change']:
            effects.append({
                'kind': 'listener', 'param': pname,
                'change': ld['change'],
                'mode': ld.get('type'),
                'source': 'listener_data.change',
            })

        if not effects:
            continue          # 纯几何区（无行为）不收录

        zones[draw] = {
            'source': {'id': r.get('id'), 'skinId': r.get('ship_skin_id')},
            'geometry': {'kind': 'circle' if at.get('circle') else
                                 ('down' if trig['down'] else 'click')},
            'trigger': trig,
            'effects': effects,
            'activeWhen': {
                'idle': ata.get('idle') if ata else None,
                'idleFocus': ata.get('idle_focus') if ata else None,
                'enable': ata.get('enable') if (ata and isinstance(ata.get('enable'), list) and ata['enable']) else None,
                'ignore': ata.get('ignore') if (ata and isinstance(ata.get('ignore'), list) and ata['ignore']) else None,
                'reactCondition': r.get('react_condition') if isinstance(r.get('react_condition'), dict) else None,
            } if ata or r.get('react_condition') else None,
        }

    # ── motions ──
    motions = {}
    for f in sorted(os.listdir(mdir)):
        if not f.endswith('.motion3.json'):
            continue
        grp = f[:-len('.motion3.json')]
        m = read_motion(mdir, grp)
        if not m:
            continue
        # fallback：从 attr_trigger_active.idle 反查（同组名的区）
        fb = None
        for r in mine:
            at = r.get('action_trigger')
            if isinstance(at, dict) and str(at.get('action') or '') == grp:
                ata = r.get('action_trigger_active')
                if isinstance(ata, dict) and isinstance(ata.get('idle'), (int, float)):
                    fb = 'idle%d' % int(ata['idle']) if ata['idle'] > 0 else 'idle'
                break
        motions[grp] = {
            'duration': m['duration'],
            'endState': m['endState'],
            'fallback': fb,
            'curveParamCount': len(m['endState']),
        }

    # ── stateParams：末值非零 且 被交互动作写入 且 **不被待机曲线反向覆盖** ──
    # ## 为什么加第三条（本轮实测，272 → 3）
    # ```
    # 只按「末值非零 + 交互动作写过」筛，得到 **272 个**，其中绝大多数是
    # 动作内的临时形变参数（All_Angle / All_Size / All_X / Param100 …）。
    #
    # 它们和符纸（Param162/163/164）的区别：
    #   符纸：待机曲线**不写**这三个参数 ⇒ 动作末值需要跨动作保留
    #   临时：待机曲线**会写**这些参数 ⇒ 播完自然回归，不需要保留
    # ```
    # ## 判据（修正版，可复现）
    # ```
    # 对每个候选参数 pid：
    #   若存在任一 `idle*` 动作的曲线把 pid 写成 **非零值** ⇒ 不是跨动作状态量，剔除。
    #   若所有 `idle*` 动作对 pid 的末值都是 0（或根本不写）⇒ 保留。
    # ```
    # ⚠️ 第一版写成「idle 写过就剔除」⇒ 误杀符纸：
    #    `idle21.motion3.json` **确实有** Param162/163/164 的曲线，但末值全是 **0**
    #    （待机把符纸清零是游戏行为，符纸本来就不该在待机时显示）。
    #    而玩家点完符纸后，是**跨动作保留**在画面上的 —— 真源靠 `parameterUpdateFlag`
    #    让动作末值保持，不被后续 idle 的 0 覆盖。
    # ⇒ 正确判据是「idle 是否把它**写成非零**」，不是「idle 是否提到它」。
    INTERACTIVE = re.compile(r'^(touch_drag|touch_idle|touch_head|touch_body|touch_special)')
    IDLE_RE = re.compile(r'^idle\d*$')
    idle_nonzero = set()
    for grp, m in motions.items():
        if not IDLE_RE.match(grp):
            continue
        for pid, val in (m.get('endState') or {}).items():
            if abs(val) > 1e-6:
                idle_nonzero.add(pid)

    acc = {}
    for grp, m in motions.items():
        if not INTERACTIVE.match(grp):
            continue
        for pid, val in (m.get('endState') or {}).items():
            if abs(val) < 1e-6:
                continue
            if pid in idle_nonzero:
                continue            # 待机会写成非零 ⇒ 不是跨动作状态量
            rec = acc.setdefault(pid, {'writtenBy': [], 'endValues': {}})
            rec['writtenBy'].append(grp)
            rec['endValues'][grp] = val
    state_params = {}
    for pid, rec in sorted(acc.items()):
        state_params[pid] = {
            'writtenBy': sorted(rec['writtenBy']),
            'endValues': rec['endValues'],
            'reason': '动作曲线写末值；idle 曲线只写 0（或不写）⇒ 需跨动作保留末值',
            'origin': 'motion_curve',
        }

    # ── ③ 补：`listener_data.change` 驱动的参数（动作曲线不写，靠点击累加） ──
    # ## 为什么必须单列（旧版有、新版没有的 14 个里，电视换台那 7 个全属这类）
    # ```
    # touch_drag27（画面位置 p）：
    #   真源 40314396 listener_data.change = [[1,["TouchDrag23"],1],[1,["TouchDrag24"],-1]]
    #   ⇒ 值由**点击**累加，不在任何 motion3.json 的曲线里
    #   ⇒ 「扫动作末值」这条路永远找不到它
    # touch_drag26（累计值）、touch_drag29-34（其它计数器）同理。
    # ```
    # ## 判据（修正：扫**原始行**，不是扫 zones）
    # ```
    # 真源 40314396（touch_drag27）：
    #   draw_able_name = ""        ← ★ 空！它不是几何区
    #   parameter      = touch_drag27
    #   listener_data  = {change:[[1,["TouchDrag23"],1],[1,["TouchDrag24"],-1]], type:2}
    # ⇒ 这类「纯参数行」没有 draw 名，不在 zones 里
    # ⇒ 我第一版扫 zones 的 effects，一条都找不到（实测新版仍 14 条，没变）
    # ⇒ 必须直接扫 mine（原始行），取 `parameter` + `listener_data.change`
    # ```
    listener_params = {}
    for r in mine:
        ld = r.get('listener_data')
        if not isinstance(ld, dict):
            continue
        ch = ld.get('change')
        if not (isinstance(ch, list) and ch):
            continue
        target = r.get('parameter')
        if not target or str(target) == 'empty':
            continue
        kinds = set()
        zones_in_change = set()
        for it in ch:
            if not (isinstance(it, list) and len(it) >= 2):
                continue
            try:
                kinds.add(int(it[0]))
            except Exception:
                pass
            if isinstance(it[1], list):
                zones_in_change.update(str(z) for z in it[1])
        rec = listener_params.setdefault(str(target), {
            'drivenBy': [], 'changeKinds': set(), 'triggers': set()})
        rec['changeKinds'].update(kinds)
        rec['triggers'].update(zones_in_change)
        if r.get('draw_able_name'):
            rec['drivenBy'].append(str(r['draw_able_name']))
    for pid, rec in sorted(listener_params.items()):
        if pid in state_params:
            state_params[pid]['origin'] = 'motion_curve+listener'
            state_params[pid]['listener'] = {
                'changeKinds': sorted(rec['changeKinds']),
                'triggerZones': sorted(rec['triggers']),
            }
            continue
        state_params[pid] = {
            'listener': {
                'changeKinds': sorted(rec['changeKinds']),
                'triggerZones': sorted(rec['triggers']),
            },
            'reason': 'listener_data.change 驱动的跨动作状态量（点击累加/赋值，动作曲线不写）',
            'origin': 'listener',
        }

    return {
        'model': model,
        'sources': {
            'shipL2d': 'inputs/azdata/ship_l2d.json',
            'motion': 'Output/Live2D/%s/motion/' % model,
            'skinIds': sorted(sids) if sids else None,
        },
        'zones': zones,
        'motions': motions,
        'stateParams': state_params,
        'counts': {
            'zones': len(zones),
            'zonesWithEffects': sum(1 for z in zones.values() if z['effects']),
            'motions': len(motions),
            'stateParams': len(state_params),
        },
    }, None


def main():
    args = sys.argv[1:]
    apply = '--apply' in args
    names = [a for a in args if not a.startswith('--')]
    if '--all' in args:
        names = [d for d in os.listdir(L2D_DIR)
                 if os.path.isdir(os.path.join(L2D_DIR, d, 'motion'))]
    if not names:
        print('用法: build_l2d_behavior.py <model> [--apply]  或  --all [--apply]')
        return

    os.makedirs(OUT_DIR, exist_ok=True)
    ok = fail = 0
    for name in names:
        try:
            data, err = build_model(name)
        except Exception as e:
            data, err = None, 'EXC: %s' % e
        if not data:
            print('  [SKIP] %-24s %s' % (name, err))
            fail += 1
            continue
        c = data['counts']
        print('  %-24s zones=%3d(with effects %3d) motions=%3d stateParams=%2d'
              % (name, c['zones'], c['zonesWithEffects'], c['motions'], c['stateParams']))
        ok += 1
        if apply:
            p = os.path.join(OUT_DIR, name + '.json')
            io.open(p, 'w', encoding='utf-8', newline='\n').write(
                json.dumps(data, ensure_ascii=False, separators=(',', ':')))
    print('\n成功 %d / 跳过 %d' % (ok, fail))
    if apply:
        print('[APPLY] -> %s' % OUT_DIR)


if __name__ == '__main__':
    main()
