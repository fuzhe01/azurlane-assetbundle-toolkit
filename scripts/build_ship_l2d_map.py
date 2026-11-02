#!/usr/bin/env python3
"""ship_l2d.json → 前端可用的「交互区 → 行为」全局配置。

## 为什么需要这个工具（2026-11-02）

前端 `index.html` 里的 `STATE_TOGGLES` 是**手写的逐模型表**（§132，2026-10-20）。
实测只有 2 个模型接线（ougen_8 1 条、aersasi_2 1 条），而权威配置表 `ship_l2d.json`
有 **2506 条**、覆盖 **111 个模型**。

更关键的是：**区名与参数名并不总是同名**。实测 circle 类 252 条里：
  · 同名（可由 `TouchDragN → touch_dragN` 推断）185 条
  · **不同名 67 条** —— 靠规则永远猜不到，必须查表
    例：`TouchDrag17 → touch_drag30`、`TouchIdle15 → ParamLegLAngle`、`TouchDrag5 → xsqhpz3`

所以「按编号轮转」那套（dragGroupOf）在 67 条上是错的。本工具把这些落成数据表。

## 行为分类（`action_trigger` 决定）

| 类 | 判据 | 条数 | 前端动作 |
|---|---|---|---|
| `action` | `action_trigger.action` 非空 | 1782 | 「播这条 motion」 |
| `circle` | `action_trigger.circle == true` | 266 | 「拖拽驱动参数」 |
| `global` | 无触发且 `mode == 2` | 154 | 全身跟随（ParamAngleX/Y） |
| `type7` | `action_trigger.type == 7` | 22 | 特殊演出（ButtHeart/KissShow） |
| `none` | 其余 | 281 | 无触发 |

## 用法

    py -3 scripts/build_ship_l2d_map.py            # 写 Output/gallery_v2/ship_l2d_map.json
    py -3 scripts/build_ship_l2d_map.py --check    # 只校验，不写盘

产物被前端读作 `SHIP_L2D`，按模型 key 索引：

    { "ougen_8": [
        {"draw":"TouchDrag17","param":"ShoseOff","kind":"circle","range":[0,1]},
        {"draw":"TouchIdle9","action":"touch_idle3","kind":"action"},
        ... ] }

## 已知边界

- `ship_l2d.json` 覆盖 113 个 skin_id，能映射到模型名的 111 个（另 2 个皮肤表里没 painting）。
- 全库 Live2D 模型 262 个 ⇒ **覆盖率约 42%**，其余模型无定制配置，走通用逻辑。
- `parameter: "empty"` 是哨兵，不是真参数名。
"""
import os
import sys
import json
import argparse
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths as P  # 仓库根与外部工具位置：见 scripts/paths.py（AL_ASSETS_ROOT 可覆盖）

sys.stdout.reconfigure(encoding='utf-8')

SHARECFG = os.path.join(P.ROOT, 'inputs', 'azdata')          # 权威输入目录
OUT_PATH = os.path.join(P.OUT, 'gallery_v2', 'ship_l2d_map.json')


def _load(name):
    p = os.path.join(SHARECFG, name)
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def classify(row):
    """一条 ship_l2d 配置 → (kind, 附加字段)。

    🔴 2026-11-02 v2：不再「自己发明分类」，改成**照 Lua 的常量名分派**。
    之前逐个分析 `action_trigger` 的键组合是在绕远路——游戏源码里每种触发类型
    都有名字（`live2dpainting.lua`）：

        DRAG_TIME_ACTION        = 1  参数接近 num 时累计时间触发
        DRAG_CLICK_ACTION       = 2  点击播动作
        DRAG_DOWN_ACTION        = 3  按下播 action_list（时间轴）
        DRAG_RELATION_XY        = 4  参数 XY 联动
        DRAG_RELATION_IDLE      = 5  idle 状态关联
        DRAG_CLICK_MANY         = 6  多次点击
        DRAG_LISTENER_EVENT     = 7  事件监听
        DRAG_DOWN_TOUCH         = 8  按下触摸
        DRAG_CLICK_PARAMETER    = 9  点击改参数
        DRAG_ANIMATION_PLAY     = 10 概率播动画（trigger_rate）
        DRAG_CLICK_RANGE        = 11 点击区间（num 是参数区间）
        DRAG_EXTEND_ACTION_RULE = 12 扩展规则
        DRAG_WITH_PARAMETER_MOVE= 13 参数驱动移动（rate）
        DRAG_MOVE_DOWN_UP       = 14 按下-移动-抬起
        DRAG_GAME_XIAQI         = 15 小游戏
        DRAG_GAME_XIAQI_RESULT  = 16 小游戏结果

    ⇒ 本函数**保留 `type` 原值**并附上 `at`（原始 action_trigger 全量），
    前端按 type 分派；未实现的 type 走「有 action 就播」的兜底。
    这样新 type 出现时不需要再改导出器。
    """
    at = row.get('action_trigger')
    if not isinstance(at, dict):
        at = {}
    t = at.get('type')
    extra = {}
    if t is not None:
        extra['type'] = t

    # 🔴 2026-11-02：**游戏真实的回落目标就在 `action_trigger_active.idle`**。
    # 这是全库最关键的遗漏——此前把它整个丢掉了，于是回落只能靠 raw_sse 打分去猜。
    #
    # 实测（ougen_8，两条恰好构成反例对）：
    #   TouchIdle1  → action = touch_idle1  ；action_trigger_active = {idle: 2, ignore: [...]}
    #   TouchIdle25 → action = touch_idle25 ；action_trigger_active = {idle: 0, ignore: []}
    # 用户直接确认「touch_idle1 应该回 idle2」，而 `idle: 2` 就是答案本身。
    #
    # 字段语义（照 Lua 的 `DRAG_*` → 这里 3 个键）：
    #   idle   目标待机变体号 —— 与状态机 `ActionId=1` 的 `idle` 参数同源，0=默认 idle
    #   enable 这些状态**参与**本次动作（白名单）
    #   ignore 这些状态**不参与**本次动作（黑名单，如 touch_idle1 忽略 idle/main_*/mission）
    # 覆盖 1472/2506 条（59%），缺省时等于 idle=0。
    ata = row.get('action_trigger_active')
    if isinstance(ata, dict) and ata:
        iv = ata.get('idle')
        if isinstance(iv, (int, float)) and not isinstance(iv, bool):
            extra['fallback_idle'] = int(iv)
        for k in ('enable', 'ignore'):
            v = ata.get(k)
            if isinstance(v, list) and v:
                extra[k] = v

    # 🔴 2026-11-02：**`listener_data` 是「跨状态参数」的权威数据源**（此前整段丢弃）。
    #
    # 它显式写着「哪个动作播放时，把哪个参数设成什么值」：
    #   ougen_8 实测（三行 type=7，parameter 分别是 ButtHeart1 / (空) / KissShow）：
    #     ButtHeart1 → change=[[2,["touch_idle11"],12], [2,["touch_idle24"],0]]
    #     ——         → change=[[2,["touch_idle11"], 1], [2,["touch_idle24"],0]]
    #     KissShow   → change=[[2,["touch_idle12"], 7], [2,["touch_idle24"],0]]
    #   格式 = `[mode, [动作名...], 值]`；mode 2 出现 71 次、mode 1 出现 35 次。
    #
    # 与推断表 `state_set_by_group`（按动作曲线末帧推断）的交叉核对（`.diag/crosscheck_listener.py`）：
    #   **0 处不一致**（一致 4 / 不一致 0 / 推断表缺 50）—— 两者完全吻合，
    #   但本字段是**游戏数据**、推断表是我们算的，故以本字段为准、推断表兜底。
    # 覆盖 59 行 / 22 个模型。
    #
    # 导出成前端可直接用的形态：`state_sets: {动作名: 值}`
    # ⚠️ `apply`（全库仅 1 条）与 `type` 暂不参与：语义未定，1 条不足以取证。
    ld = row.get('listener_data')
    pname = row.get('parameter')
    if isinstance(ld, dict) and ld.get('change') and pname and pname != 'empty':
        sets = {}
        for entry in ld['change']:
            if not (isinstance(entry, list) and len(entry) >= 3):
                continue
            acts, val = entry[1], entry[2]
            if not isinstance(acts, list):
                acts = [acts]
            if not isinstance(val, (int, float)) or isinstance(val, bool):
                continue
            for a in acts:
                if isinstance(a, str):
                    sets[a] = val
        if sets:
            extra['state_sets'] = sets
    # 保留原始 action_trigger（前端按 type 取 action / action_list / num / time / rate）
    if at:
        extra['at'] = at

    if at.get('circle'):
        extra['circle'] = True
        if at.get('target') is not None:
            extra['target'] = at['target']
        return 'circle', extra
    if at.get('action'):
        extra['action'] = at['action']
        for k in ('down', 'focus', 'target', 'num', 'time', 'rate',
                  'parameter', 'trigger_index', 'trigger_name', 'trigger_rate'):
            if at.get(k) not in (None, '', 0):
                extra[k] = at[k]
        return 'action', extra
    if at.get('action_list'):
        extra['action_list'] = at['action_list']
        return 'action', extra
    # type 7 = DRAG_LISTENER_EVENT（无 action 的纯事件）
    if t == 7:
        return 'type7', extra
    # 拖动型：有 offset 且绑参数（TouchDrag20 / MoveCamera）
    param = row.get('parameter')
    if (row.get('offset_x') or row.get('offset_y')) and param and param != 'empty':
        extra['dragAxis'] = 'x' if row.get('offset_x') else 'y'
        return 'drag', extra
    if t == 2 and at.get('target') is not None:
        # DRAG_CLICK_ACTION 但只有 target（无 action）——阈值型，暂归 action 的兜底
        return 'action', extra
    if row.get('mode') == 2:
        return 'global', extra
    # 有 type 但没 action/action_list：保留 type，交给前端按表处理
    if t is not None:
        return 'typed', extra
    return 'none', extra


def build():
    l2d = _load('ship_l2d.json')
    skin = _load('ship_skin_template.json')

    # skin_id → painting（模型 key）
    id2paint = {}
    for k, v in skin.items():
        if not isinstance(v, dict):
            continue
        try:
            id2paint[int(k)] = v.get('painting') or ''
        except (TypeError, ValueError):
            pass

    by_model = defaultdict(list)
    unmapped = []
    for row in l2d.values():
        if not isinstance(row, dict):
            continue
        sid = row.get('ship_skin_id')
        key = id2paint.get(sid)
        if not key:
            unmapped.append(sid)
            continue
        kind, extra = classify(row)
        param = row.get('parameter')
        if param == 'empty':
            param = None
        entry = {'draw': row.get('draw_able_name') or '', 'kind': kind}
        if param:
            entry['param'] = param
        entry.update(extra)
        rng = row.get('range')
        if rng:
            entry['range'] = rng
        # 拖拽灵敏度：只在非空时带上，前端据此决定是否走位移驱动
        for k in ('offset_x', 'offset_y'):
            if row.get(k):
                entry[k] = row[k]
        # 🔴 2026-11-02：把之前被丢弃的字段补上（原始表 33 字段，旧导出只取 6 个）。
        # 这些字段前端当前不读，但它们决定「游戏真实行为」，留着才能做完整复刻：
        #   mode           1=条目参与交互 / 2=全局参数（无区名）
        #   smooth         参数写入的平滑时长（ms）—— 决定切换手感
        #   revert         松手后回弹到哪个值；-1 = 不回弹
        #   revert_smooth  回弹平滑时长
        #   revert_idle_index / revert_action_index  回落到哪个待机/动作
        #   ignore_action  =1 表示「这条不播动作」（只驱动参数）
        #   ignore_react   =1 表示「不触发反应」
        #   limit_time     时间限制
        #   start_value    参数的起始值
        #   action_trigger_active  动作是否激活
        for k in ('mode', 'smooth', 'revert', 'revert_smooth',
                  'revert_idle_index', 'revert_action_index',
                  'ignore_action', 'ignore_react', 'limit_time', 'start_value'):
            v = row.get(k)
            # 0 / 空串 是「无此设置」的默认值，不落盘以免产物膨胀
            if v not in (None, 0, '', '0'):
                entry[k] = v
        by_model[key.lower()].append(entry)

    return dict(sorted(by_model.items())), sorted(set(unmapped))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true', help='只校验不写盘')
    args = ap.parse_args()

    if not os.path.isdir(SHARECFG):
        print(f'!! 缺权威输入目录 {SHARECFG}', file=sys.stderr)
        print('   ship_l2d.json / ship_skin_template.json 需放在 inputs/azdata/', file=sys.stderr)
        return 2

    data, unmapped = build()

    total = sum(len(v) for v in data.values())
    kinds = defaultdict(int)
    for rows in data.values():
        for e in rows:
            kinds[e['kind']] += 1

    print(f'模型 {len(data)} 个 / 配置 {total} 条')
    for k, n in sorted(kinds.items(), key=lambda x: -x[1]):
        print(f'  {k:8} {n}')
    if unmapped:
        print(f'  ⚠️ 未映射 skin_id {len(unmapped)} 个: {unmapped}')

    if args.check:
        print('（--check 模式，未写盘）')
        return 0

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
    sz = os.path.getsize(OUT_PATH) / 1024
    print(f'产物: {OUT_PATH}  ({sz:.1f} KB)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
