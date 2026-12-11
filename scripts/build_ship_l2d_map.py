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

# 是否跳过「该皮肤是否真有 live2d 资产」校验。默认 False（必须校验）。
# 由 --allow-missing-asset 在 main() 里改写。
ALLOW_MISSING_ASSET = False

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

    # 🔴 2026-11-04：**`parameter` 字段有时装的是「动作组名」，不是参数名**。
    #
    # 实测（`qiershazhi_2`，26 区里 19 个缺动作组，其中 16 个是这个形态）：
    #   TouchDrag1  → parameter = "touch_drag1"   ← 这是**动作组名**
    #   TouchDrag10 → parameter = "touch_drag2"
    #   TouchIdle3  → parameter = "touch_drag6"
    #   TouchIdle10 → parameter = "touch_drag2Y"
    #
    # 后果：导出器把它当「参数型区」(kind=circle)，前端于是去按参数名找 drawable
    # ⇒ 找不到 ⇒ 该区**点了不播动作**（用户报的「点了没反应」之一）。
    #
    # 判据（严格，可证伪，不靠猜）：parameter 值能**匹配到该模型真实存在的一条动作组**
    # ⇒ 它是动作名不是参数名。动作组清单由调用方传入（来自 motion3.json 文件名）。
    # ⚠️ 不能用「含下划线/像动作名」这种字面规则：`BondEyes`、`Stock1` 也不含下划线；
    #    只有「真实存在这条动作」才是硬证据。
    pname0 = row.get('parameter')
    # 🔴 2026-11-05 修：**真源 `circle == true` 时不得 override。**
    #
    # ## 为什么（用户实测暴露的全局缺陷）
    # `wuqi_3` 的真源：
    # ```
    #   TouchDrag1 → parameter='touch_drag1'
    #                action_trigger={"circle":true,"target":1,"type":2}
    # ```
    # `circle=true` 是游戏自己标明的「这一区是**参数切档**」。
    # 而 `wuqi_3` 恰好**也有一个叫 `touch_drag1` 的动作组**（motion 目录里有
    # `touch_drag1.motion3.json`）⇒ 旧判据 `pname0 in grp` 成立 ⇒ 被误判成动作区。
    #
    # ## 后果（实测量化）
    # `.diag/audit_kind_override.py` 全库扫描：
    # ```
    #   被误判（circle=true 但 parameter 撞动作组名）: **28 行 / 11 个模型**
    #   真正该 override（无 circle 标记）: 330 行
    # ```
    # 这 28 行的装扮参数**从 `costume_params` 里整体消失** ——
    # 旧产物里 `wuqi_3` 有 9 条带官方中文名的装扮参数
    # （`眼镜` / `丝袜有无L` / `丝袜有无R` / `高跟鞋R` …），当前产物一条都没有。
    #
    # ## 修法（**两条豁免**，都用真源硬证据）
    # ```
    # ① `action_trigger.circle == true` ⇒ 不 override（游戏明确标了参数切档）
    # ② `action_trigger` 为**空字符串/None** ⇒ 不 override
    #    （真源没有任何动作信息 ⇒ 它只能是参数区；强行当动作区会「点了只播动作、参数不动」）
    # ```
    # ⚠️ **`action_trigger` 带 `action` / `action_list` 的行仍然 override（296 行）** ——
    #    真源明确要求播动作，强行改回参数区会**破坏动作播放**。
    #    实测分组（`.diag/audit_override_buckets.py`）：
    #    ```
    #      情况 A（at 为空）          :  18 行 ⇒ 改回参数区
    #      情况 B（at 带 action）      : 296 行 ⇒ 保持动作区
    #      情况 C（circle=true）       :  28 行 ⇒ 已在 ① 修好
    #      情况 D（at 带 action_list） :   5 行 ⇒ 保持动作区
    #    ```
    _at0 = row.get('action_trigger')
    _is_circle = isinstance(_at0, dict) and _at0.get('circle') is True
    _at_empty = (_at0 is None) or (_at0 == '') or (isinstance(_at0, dict) and not _at0)
    if (not _is_circle) and (not _at_empty) and isinstance(pname0, str) and pname0 and pname0 != 'empty':
        grp = (globals().get('_MOTION_GROUPS') or set())
        if pname0 in grp:
            extra['action'] = pname0
            extra['param_was_action'] = True   # 留痕：参数名命中了动作组名
            extra['_kind_override'] = 'action'
            # 🔴 2026-12-11：**同名不代表互斥 —— 若它同时也是模型真实参数，两者都保留**
            #
            # ## 现象
            # 全库 41 行的 `parameter` 既是动作组名、又是真实参数名
            #   例 `baerdimo_6/TouchDrag1`  parameter="touch_drag1"
            #      action_trigger.action="touch_drag1"  offset=(8,0)
            # 原逻辑一律清空 param ⇒ 页面 `DRAG_MAP` 的 `&& r.param` 挡住 ⇒ 拖不动。
            #
            # ## 真源
            # `live2ddrag.lua:688-712 updateDrag` **全程不读 parameter**
            # （`:693 slot1 = nil`，`:706 if slot1 then` 恒假）⇒ 真源侧参数名不是拖动前提。
            # 但页面的拖动通道用参数名作主键
            # （`dragDown.base = core.getParameterValueById(_pick.param)`，index.html:18876）
            # ⇒ 这是**页面设计**的要求，不是真源要求；清空它就是让页面这段读 undefined。
            #
            # ## 判据
            # `parameter` 若也在该模型参数表（`moc3_param_ranges/<model>.json`）里
            # ⇒ 同名成立、两者都该留：`action` 走点击触发，`param` 走拖动通道。
            # 实测 40/41 属于此类；剩下 1 行（`jinluhao_3/TouchDrag2`）参数表里没有，
            # 保持只当动作名。
            _pn_set = (globals().get('_PARAM_NAMES') or set())
            if pname0 in _pn_set:
                extra['param'] = pname0          # ← 保留，供页面 DRAG_MAP 用
                extra['param_also_action'] = True  # 留痕：两者同名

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
        # 🔴 2026-12-11 补：`idle_enable` / `idle_ignore` / `idle_focus` 此前整段丢弃。
        #
        # ## 真源（`live2d.lua:879-905` 的 `loadLive2dData`）
        # ```lua
        # if 待机号有效 且 idle_enable 非空 then
        #     for _, e in ipairs(idle_enable) do
        #         if e[1] == 待机号 then setEnableActions(e[2]) end   -- ★ 按待机号选行
        #     end
        # elseif active_list[slot3] then ...
        # else setEnableActions(enable) end                            -- ← 我们现在只做了这个兜底
        # ```
        # ⇒ `idle_enable` 是 **`[[待机号, 动作列表], ...]`**，优先级**高于** `enable`。
        #    丢弃它 = 待机号变化后仍用 `enable` ⇒ 白名单错。
        #
        # 实测（`inputs/azdata/ship_l2d.json`，3900 行 / 142 皮肤）：
        #   idle_enable   1 条（skin 207037）
        #     [[0,{}], [8,['touch_idle12','touch_drag1'..'touch_drag8']], [9,{}]]
        #   idle_ignore   1 条（同 skin）
        #     [[0,{}], [8,['touch_idle1']], [9,{}]]
        #   idle_focus    208 条 / 36 皮肤（值恒为 1）
        #
        # ## `idle_focus` 的语义（`live2d.lua:280-284`，已由 audit-idlefocus2 核定）
        # ```lua
        # if slot10 and slot10 == 1 and (not slot4 or slot4 == "") then
        #     slot4 = "idle"
        #     slot0:changeIdleIndex(slot7.idle and slot7.idle or 0)
        # end
        # ```
        # `slot4` 是 **chunk 级变量**（`live2d.lua:27` = nil），进入该 if 前从未赋值
        # ⇒ 条件恒真 ⇒ **只要 idle_focus==1 就一定生效**：强制动作设为 "idle"
        #   并把待机号切到本行的 `idle`。
        # 实测 208 条的 `action_trigger.action` 全是 `'idle'`，与真源行为一致（结果相同），
        # 但**因果不同**：不是"因为 action 是 idle 才不触发"，而是本就会触发。
        for k in ('idle_enable', 'idle_ignore'):
            v = ata.get(k)
            if isinstance(v, list) and v:
                extra[k] = v
        iff = ata.get('idle_focus')
        if isinstance(iff, (int, float)) and not isinstance(iff, bool) and int(iff) == 1:
            extra['idle_focus'] = 1

    # 🔴 2026-11-02：`react_condition` —— **第二层门控**（按待机变体号），此前整段丢弃。
    #
    # 全库 38 行 / 37 模型，只有 6 种形态：
    #   {"idle_on": [0]}                                    x32（最常见）
    #   {"idle_on": [0, 1]}                                  x1
    #   {"idle_on": [0, 17]}                                 x1
    #   {"idle_on": [0, 1, 2, 3]}                            x1
    #   {"idle_off": [1..9], "idle_on": [0]}                 x1
    #   {"idle_off": [2]} / {"idle_off": [5, 6]}             x2
    #
    # 语义：**当前处于第几号待机变体时，本区才可响应**。
    #   `idle_on`  = 白名单（这些变体下可响应）
    #   `idle_off` = 黑名单（这些变体下不可响应）
    #
    # ⚠️ 它与 `fallback_idle` 是**两个不同空间**，不能互相验证：
    #   `fallback_idle` = 「播完后回落到第几号待机」
    #   `idle_on`       = 「当前停在第几号待机时才可点」
    #   实测：32 条 `idle_on:[0]` 的行里，`fallback_idle` 多为 1~8（只有 1 条落在 idle_on 里）
    #   ⇒ 若把它当回落目标就全错；正确用法是**触发前的状态闸门**。
    #
    # ougen_8 有 1 条：`touch_idle1 → {"idle_on": [0]}`（即只在默认 idle 下可点）。
    react = row.get('react_condition')
    if isinstance(react, dict) and react:
        rc = {}
        for k in ('idle_on', 'idle_off'):
            v = react.get(k)
            if isinstance(v, list) and v:
                rc[k] = v
        if rc:
            extra['react'] = rc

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
    # ═══ 🔴 S852 修静默丢弃（审核报告 1 发现）═══
    # ## 缺陷
    # ```
    # 原条件：if isinstance(ld, dict) and ld.get('change') and pname and pname != 'empty':
    #   ⚠️ `pname and ...` 对空串 `''` 是 **falsy** ⇒ 整段跳过 ⇒ state_sets 不导出
    #   全库 `parameter == ''`（空串）的行：**110 行**
    #   其中带 listener_data 的：至少 `ougen_8 / 40303725`
    #     parameter=''  listener_data={"change":[[2,["touch_idle11"],1],[2,["touch_idle24"],0]],"type":1}
    #   ⇒ 该行进了 map（能查到），但**没有 state_sets** ⇒ 它的 listener 语义静默消失
    # ```
    # ## 为什么这违反项目硬规则
    # ```
    # PLAN 第 2 部分铁律：「第 1 层真源提取…缺失即硬失败（不静默降级）」
    # ⇒ 静默丢一条 = 让下个会话在「全库 60 行」与「导出 59 行」之间对不上账
    # ```
    # ## 修法（分两步，都不臆造）
    # ```
    # ① 空串视为「无目标参数名」，与 'empty' 同义 ⇒ 显式写出，不再靠 falsy 副作用
    # ② 但仍**不导出 state_sets**（没有目标参数名 ⇒ 无法写任何参数，真源 setTargetValue
    #    在 parameterName 为 nil/空时本来就写不进去）
    # ⇒ 关键区别：**计入丢弃台账并打印**，而不是无声跳过
    # ```
    _pname_missing = (pname is None) or (pname == '') or (pname == 'empty')
    if isinstance(ld, dict) and ld.get('change') and not _pname_missing:
        sets = {}
        # 🔴 2026-11-05 全局修：**同时导出 `type` 与数字键**（此前只收字符串键）
        #
        # 真源 `live2d.lua:47-53` 的监听类型枚举：
        # ```
        #   ON_ACTION_PLAY        = 1  → getChangeCheckName 返回 **action**（动作名，字符串）
        #   ON_ACTION_DRAG_CLICK  = 2  → 返回 **draw_able_name**（区名，字符串）
        #   ON_ACTION_CHANGE_IDLE = 3  → 返回 **idle**（**数字**！）
        #   ON_ACTION_PARAMETER   = 4 / DOWN = 5 / XY_TRIGGER = 6 / DRAG_TRIGGER = 7 → 返回 nil
        # ```
        # 旧代码 `if isinstance(a, str)` **只收字符串键** ⇒ `type=3` 的 7 行
        # （全库 6 个模型：xinzexi_5 / liekexingdunii_2 / guanghui_7 / baifeng_2 /
        #   zhangwu_2 / suweiaitongmeng_3）**全部被过滤掉，从未导出**。
        # ⇒ 前端拿不到「切到某待机变体时把参数设为某值」的机制。
        # ⇒ 现在把**数字键也收**（存成字符串形式，前端按 `String(idleIndex)` 查）。
        ltype = ld.get('type')
        modes = {}
        for entry in ld['change']:
            if not (isinstance(entry, list) and len(entry) >= 3):
                continue
            emode, acts, val = entry[0], entry[1], entry[2]
            if not isinstance(acts, list):
                acts = [acts]
            if not isinstance(val, (int, float)) or isinstance(val, bool):
                continue
            # ═══ 🔴 S832：`mode`（entry[0]）**必须原样导出**，此前注释说「两者等价」是错的 ═══
            # ## 真源（`live2ddrag.lua:147-151`）
            # ```lua
            # if slot16 == uv0 then slot20 = slot0.parameterTargetValue + slot18   -- 相对
            # elseif slot16 == uv1 then slot20 = slot18 end                        -- 绝对
            # ```
            # ⇒ mode=1 是 **relative**（`parameterTargetValue + val`），mode=2 才是绝对赋值。
            #   两者在真源里**走完全不同的算式**，绝不等价。
            #
            # ## 旧导出的后果（S830/S831 拦截 put 实测，决定性）
            # ```
            # yuanchou_3 / ZD1 / change=[[1,["touch_idle30"],-1]] / range=[0,1] / range_abs=1
            #   _listenerApplyFor 首次写入 v= 1  ✅（cur=0 + (-1) ⇒ abs ⇒ 1）
            #   但 state_sets={"touch_idle30": -1} 被 _truthStateFor 当**绝对值**每帧重申
            #   ⇒ put[t=408..3907] v=-1（共 153 次）⇒ clamp 到 range 下界 0
            #   ⇒ 轨迹全程 0 ⇒ 判 FAIL
            # ```
            # 全库实测：`change` 条目 106 条，**mode=1 占 35 条（33.0%）**
            # ⇒ 这 35 条此前全部被当成绝对赋值 ⇒ 相对语义整体缺失。
            #
            # ## 判据
            # `state_sets` 仍存**原始 val**（向后兼容，且它是真源原始数据）；
            # `mode` 单列进 `state_modes`，由前端按 (触发器名 → mode) 决定算式。
            for a in acts:
                if isinstance(a, str):
                    sets[a] = val
                    modes[a] = emode
                elif isinstance(a, int) and not isinstance(a, bool):
                    sets[str(a)] = val       # type=3 的 idle 号
                    modes[str(a)] = emode
        if sets:
            extra['state_sets'] = sets
            if modes:
                extra['state_modes'] = modes   # 触发器名 → mode（1=相对 / 2=绝对）
            if ltype is not None:
                extra['state_type'] = ltype   # 前端据此决定「按键查」还是「按 idle 号查」
    # 保留原始 action_trigger（前端按 type 取 action / action_list / num / time / rate）
    if at:
        extra['at'] = at

    # 🔴 2026-11-02：`relation_parameter` —— 参数联动的**权威表**（此前整段丢弃）。
    #
    # 全库 52 行 / 28 模型，`list` 里 4 种 type，语义已由数据穷举确定：
    #
    #   type 101 / 102 —— **X/Y 轴配对**，各 24 条，**24/24 严格成对**（只有101=0、只有102=0）
    #                    name 是动作名（16/24）或参数名（ZhunxingX/Y、ShentiX/Y）
    #                    ⇒ 语义：这一行同时驱动 X 轴动作/参数与 Y 轴动作/参数
    #
    #   type 103 —— **拖动位置 → 参数值 的映射曲线**（20 条）。字段：
    #       range           拖动量的分段范围 [0,3] / [0,10] / [-1,1]
    #       relation_value  对应的参数值序列，**长度 ≠ range 长度**，是逐段采样：
    #           range=[0,3]  → [0,1,2,3,2,1]           （往返）
    #           range=[0,10] → [0,2.5,5,7,10,7,5,2.5]  （往返）
    #           range=[0,1]  → [0,1]                    （直通）
    #       ⇒ 当前前端用**线性插值**（off/offset_x），丢掉了这张表的非线性手感。
    #
    #   type 104 —— 36 条，**全部在 feiteliedadi_3**，字段 {idle, target, name, time, mode}。
    #
    #   🔴 2026-11-04 **更正**：上面旧注释写「与同行 `fallback_idle` 36/36 完全一致 ⇒ 已被覆盖」。
    #      实测复核**这个结论是错的**：
    #        · `fallback_idle` 在这 36 行里**全部为 None**（实测 `0/36` 一致，不是 36/36）
    #        · 两者语义不同：`fallback_idle` = 「播完回落哪个待机」；
    #          `type=104` = 「延时多久把某参数设成 target」
    #      ⇒ 它是**独立机制**（真源 `live2ddrag.lua:857-879` 的 `relation_type_idle` 分支）：
    #        ```
    #        触发条件三合一：
    #          ① 当前待机号 == idle
    #          ② 触发源动作刚播过（relationActive 由 l2dPlayActionName==actionTrigger.action 置位）
    #          ③ 从播完那刻起已过 time 秒（relationCountTime 计时）
    #        ⇒ 把 name 这个参数设为 target
    #        ```
    #      ⇒ 导出为 `relation.delayed = [{idle,target,name,time,mode}, ...]`
    #
    # 导出形态（前端直接可用）：
    #   `relation.xy   = {x, y}`            type101/102 配对
    #   `relation.map  = {range, values, drag_direct, mode}`  type103 映射曲线
    #   `relation.delayed = [...]`          type104 延时联动（2026-11-04 新增）
    rp = row.get('relation_parameter')
    if isinstance(rp, dict) and rp.get('list'):
        rel = {}
        xs = ys = None
        delayed = []
        for e in rp['list']:
            tt = e.get('type')
            if tt == 101:
                xs = e.get('name')
            elif tt == 102:
                ys = e.get('name')
            elif tt == 103:
                rv = e.get('relation_value')
                if isinstance(rv, list) and rv:
                    rel['map'] = {
                        'range': e.get('range'),
                        'values': rv,
                        'drag_direct': e.get('drag_direct'),
                        'mode': e.get('mode'),
                    }
            elif tt == 104:
                delayed.append({
                    'idle': e.get('idle'),
                    'target': e.get('target'),
                    'name': e.get('name'),
                    'time': e.get('time'),
                    'mode': e.get('mode'),
                })
        if xs or ys:
            rel['xy'] = {'x': xs, 'y': ys}
        if delayed:
            rel['delayed'] = delayed
        if rel:
            extra['relation'] = rel

    # 🔴 2026-11-04：`parameter` 实为动作组名 ⇒ 直接按 action 语义返回（见上方长注释）。
    # 必须放在 `circle` 分支**之前**：这类行的 action_trigger 通常也是
    # `{"circle":true,"target":1}`，先走 circle 就会被当成参数型吞掉。
    #
    # 🔴 2026-11-05 修：**`override` 不再提前 return，先让真源的 `action` / `action_list` 落地。**
    #
    # ## 为什么（两条独立缺陷被同一个 `return` 掩盖）
    # 旧写法 `return 'action', extra` 直接返回，导致下面两个分支**永远走不到**：
    # ```
    #   ① `at.get('action')` —— 真源 `action` 可以是**数组**（16 行），被整块丢弃 ⇒ 降级成
    #      单动作（表现：**有反应但播错动画**）。实测最典型：
    #        guanghui_7/TouchDrag5   真源 `[touch_drag1,2,3]` → 产物写成 `touch_drag5`
    #        xingdengbao_2 的 TouchDrag2/3/4/5 **全线错位**
    #   ② `at.get('action_list')` —— 4 行被吞（真源 30 → 产物 26）：
    #        dewenjun_2/TouchDrag2、guanghui_7/TouchDrag1、guanghui_7/TouchDrag2、
    #        beilaosenlin_2/TouchDrag1
    # ```
    # ## 修法
    # `override` 只负责「**参数不是参数、是动作组名**」这一个判断（把 `param_was_action` 留痕，
    # 并把 `parameter` 值当兜底 action）；**不再早退**，让随后的真源字段分支照常执行。
    # ⚠️ 顺序不能反：先 override 标记 → 再 `circle` → 再 `action` → 再 `action_list`。
    #    因为 `circle` 分支对 override 行不该生效（它们已被判定为动作型）。
    _override = (extra.pop('_kind_override', None) == 'action')
    # ═══ 🔴 2026-12-11 修正（audit 抓到的过度修改）：**只标记 dragable，不改 kind** ═══
    #
    # ## 真源（`live2ddrag.lua:688-704` updateDrag）
    # ```lua
    # if not slot0.offsetX and not slot0.offsetY then return end   -- offset 是拖动前提
    # offsetDragX = offsetDragTargetX + (mouse.x-down.x)/offsetX   -- 分母
    # ```
    # ⇒ **offset 非零 ⇔ 这一行能拖**，与 `action_trigger.type` 无关。
    # `startDrag`（:235-238）只拦 `ignoreAction + l2dIsPlaying`，不看 type。
    # `:30-31` `offsetX==0 ⇒ nil`（全 0 等价于没有）。
    #
    # ## ⚠️ 为什么**不能**改 kind（这是上一版犯的错）
    # 页面里 `kind` 被**四个互斥的消费方**同时用作唯一门禁：
    # ```
    # index.html:2964 / 2983  if(r.kind!=='action') continue;   → ACTION_MAP
    # index.html:3337         if(r.kind!=='drag'  ) continue;   → DRAG_MAP
    # index.html:3588         if(r.kind!=='circle') continue;   → STATE_TOGGLES
    # index.html:6397         r.kind!=='circle'
    # ```
    # 把一行从 `action` 改成 `drag`，等于让它**从 ACTION_MAP 消失**（实测掉 92 条 / 41 模型 /
    # 90 个 draw 区整区归零），是「拖得动了 / 点不动了」的等价交换 —— 不是补齐。
    # 真源 `:614-615` 里 `updateDrag()` 与 `updateCircleDrag()` 并行、`:988-1011` trigger 段也并行
    # ⇒ 拖动与动作触发、圆盘切档是**三件并行的事**，不该用单值 kind 二选一。
    #
    # ## 正确修法：加独立布尔字段 `dragable`
    # ```
    # extra['dragable'] = True   → DRAG_MAP 判定改为 `r.dragable || r.kind==='drag'`
    # kind 保持原值          → ACTION_MAP / STATE_TOGGLES 完全不受影响
    # ```
    # 一处新增字段，三个消费者都保住。
    _ox_e = row.get('offset_x')
    _oy_e = row.get('offset_y')
    _oc_e = row.get('offset_circle')
    _p_e = row.get('parameter')
    _has_off = bool((_ox_e and _ox_e != 0) or (_oy_e and _oy_e != 0))
    _has_oc = _oc_e not in (None, '', '0', 0, '{}', '[]')
    if _has_off and (not _has_oc) and _p_e and _p_e != 'empty':
        extra['dragable'] = True
        extra['dragAxis'] = 'x' if (_ox_e and _ox_e != 0) else 'y'

    if not _override and at.get('circle'):
        extra['circle'] = True
        if at.get('target') is not None:
            extra['target'] = at['target']
        return 'circle', extra
    if at.get('action'):
        # ★ 保留**原值**（可能是数组）—— 前端 `fillterAction` 等价函数会随机取一格
        extra['action'] = at['action']
        # 🔴 2026-11-05 补 `parameter_range`：**type=10 的「组内二次分诊」判据**
        # 真源 `live2ddrag.lua:1147-1159`：
        # ```lua
        # if slot0.actionTrigger.parameter_range then
        #     slot0:onEventCallback(EVENT_GET_PARAMETER, {name = slot7[1]}, function (v)
        #         if v and uv0[1] <= v and v < uv0[2] then uv1 = true end   -- slot6
        #     end)
        # else
        #     slot6 = true                       -- 无该字段 ⇒ 无条件通过
        # end
        # ```
        # ⇒ `[参数名, [lo,hi]]`：参数值落在 `[lo,hi)` 才触发。
        # 实测只有 `mojiaduoer_3` 的 4 行有它（`touch_idle12` 的 `[0,120)` / `[120,201)`），
        # **同一 trigger_index 两行、靠这个区间二选一**。
        # 旧代码不导出 ⇒ 前端两行都不分诊 ⇒ **同帧双触发**，第二条 FORCE 打断第一条
        # ⇒ 用户永远只看到固定那一条（`touch_idle11`/`touch_idle10`）。
        for k in ('down', 'focus', 'target', 'num', 'time', 'rate',
                  'parameter', 'trigger_index', 'trigger_name', 'trigger_rate',
                  'parameter_range'):
            # ★ 2026-11-15 逐项审查修复：**`num=0` 是合法判定值，不能当「无设置」丢掉**。
            #   真源 `live2ddrag.lua:1119-1136` type=9 用 `|num - 参数值| <= 0.05` 裁决；
            #   `wuzang_3` 两组各 6 条里各有 1 条明确写 `num = 0`（touch_drag3 / touch_drag9）。
            #   旧写法 `not in (None,'',0)` 把它过滤 ⇒ 产物里 r.num=None
            #   ⇒ 前端 `want===null` ⇒ 参数=0 时该区**完全不响应**（实测 __l2ActionFor 返回 null）。
            #   ⚠️ 只对 `num` 放行 0；其它字段（down/focus/target/time/rate…）的 0 仍等于无设置。
            v = at.get(k)
            if k == 'num':
                if v is not None and v != '':
                    extra[k] = v
            elif v not in (None, '', 0):
                extra[k] = v
        return 'action', extra
    if at.get('action_list'):
        extra['action_list'] = at['action_list']
        return 'action', extra
    # override 行走到这里 ⇒ 它没有 `action` / `action_list`，只有「parameter 是动作组名」
    # ⇒ 用那个名字当 action（旧行为，保持不变）
    #
    # 🔴 2026-11-05 补：**override 行也必须导出 `trigger_*` 字段。**
    # 实测根因（`ankeleiqi_4/TouchDrag5`，真源同一 draw 有**两行**）：
    # ```
    #   第一行: at = {"action":"touch_drag5", "type":2}                      ← 正常进 action 分支
    #   第二行: at = {"target":10, "trigger_index":13, "trigger_name":"touch_drag5",
    #                 "trigger_rate":0.22, "type":10}  parameter="touch_drag5" ← 撞动作组名
    # ```
    # 第二行 `parameter` 恰好等于动作组名 ⇒ 走 override ⇒ 旧代码在此**提前 return**，
    # `trigger_*` 全丢 ⇒ 前端读 `r.trigger_rate` 得 `undefined` ⇒ 兜底成 1 ⇒ **type=10 永不触发**。
    # ⇒ 这里把 `at` 里所有 `trigger_*` 与 `num/time/rate/parameter` 一并带上
    #   （它们本身就是「时间轴钩子」的判据，与「有没有 action」无关）。

    if _override:
        for k in ('target', 'down', 'focus', 'num', 'time', 'rate',
                  'parameter', 'trigger_index', 'trigger_name', 'trigger_rate',
                  'parameter_range'):
            # 同上：`num=0` 合法，只对它放行 0（2026-11-15 逐项审查）
            v = at.get(k)
            if k == 'num':
                if v is not None and v != '':
                    extra[k] = v
            elif v not in (None, '', 0):
                extra[k] = v
        return 'action', extra
    # type 7 = DRAG_LISTENER_EVENT（无 action 的纯事件）
    if t == 7:
        return 'type7', extra
    # 拖动型：有 offset 且绑参数（TouchDrag20 / MoveCamera）
    param = row.get('parameter')
    # ═══ 🔴 2026-11-06（§301）`offset_circle` 非空 ⇒ **升格为 `circle`，必须优先于 drag** ═══
    #
    # ## 为什么必须优先
    # `offset_circle` 行的 `offset_x`/`offset_y` 也可能有值（实测 `bisimai_4/TouchDrag6`
    # 就有 `offset_x`/`offset_y`），若先判 drag 就会被它抢走 ⇒ 沦成普通位移拖动。
    # 但**圆盘交互与位移拖动是完全不同的机制**：
    # ```
    #   drag   : 位移量 / offset  → 参数值（线性）
    #   circle : 绕圆心转过的**角度** → 参数值（atan2）
    # ```
    # ## 影响面（全库 1 行）
    # ```
    # bisimai_4 / TouchDrag6 / param=touch_drag6
    #   offset_circle = {"pos":[4.95,3.4,0],"start":0}   range=[0,4]
    # ```
    # ⇒ 此前该行 `kind` 落到 `none` ⇒ **完全无交互**（点了拖动都没反应）。
    #
    # ⚠️ 真源 `updateCircleDrag` 的前置是 `if not slot0.offsetCirclePos then return`
    #    ⇒ **只要 `offset_circle` 存在，就按圆盘处理**，与 type/offset_x 无关。
    _oc = row.get('offset_circle')
    if _oc not in (None, '', '0', 0, '{}', '[]') and param and param != 'empty':
        try:
            _oco = json.loads(_oc) if isinstance(_oc, str) else _oc
        except Exception:
            _oco = None
        if isinstance(_oco, dict) and _oco.get('pos'):
            extra['offset_circle'] = _oco
            return 'circle', extra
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


def _motion_groups_for(model_key):
    """读该模型产物的动作组清单（motion3.json 的文件名）。

    用途：`classify` 需要判断「`parameter` 值是不是一条真实动作组名」。
    产物目录缺失时返回空集（此时不做 override，行为退回旧逻辑，不静默改错）。
    """
    if not model_key:
        return set()
    d = os.path.join(P.LIVE2D_OUT, model_key, 'motion')
    if not os.path.isdir(d):
        return set()
    return {fn[:-len('.motion3.json')] for fn in os.listdir(d)
            if fn.endswith('.motion3.json')}


def _param_names_for(model_key):
    """读该模型的**真实参数名**集合（`moc3_param_ranges/<model>.json` 的 keys）。

    ## 为什么需要（2026-12-11）
    `_override`（:161-167）在「`parameter` 命中动作组名」时判定
    「它其实是动作名」⇒ 设 `action`、**清空 `param`**。
    全库有 41 行 `parameter` **同时**是动作组名和真实参数名
    （例 `baerdimo_6/TouchDrag1`：`parameter="touch_drag1"`、`action_trigger.action="touch_drag1"`）。

    ⚠️ 真源 `live2ddrag.lua:688-712 updateDrag` **全程不读 `parameter`**
    （`:693 slot1 = nil`，`:706 if slot1 then` 恒假）⇒ 真源侧参数名不是拖动前提。
    但**页面** `DRAG_MAP` 用参数名当主键（`dragDown.base=core.getParameterValueById(_pick.param)`，
    index.html:18876）⇒ 清空 `param` 那批行在页面上拖不动。

    ⇒ 判据：`parameter` 若**也在该模型的参数表里**，说明同名不代表互斥（两者都成立），
      应保留 `param` 同时设 `action`。

    产物目录缺失时返回空集（此时不保留 param，行为退回旧逻辑，不静默改错）。
    """
    if not model_key:
        return set()
    pth = os.path.join(P.GALLERY_OUT, 'moc3_param_ranges', model_key + '.json')
    if not os.path.isfile(pth):
        return set()
    try:
        with open(pth, encoding='utf-8') as f:
            d = json.load(f)
        return set(d.keys()) if isinstance(d, dict) else set()
    except Exception:
        return set()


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

    # ═══════════════════════════════════════════════════════════════════
    # 🔴 2026-11-09 S907：join 方向必须是「皮肤 → 行」，不是「行 → 皮肤」
    #
    # ## 真源（`live2d.lua:108` / `:496-527`）
    # ```
    # slot0.shipL2dId = slot0:GetShipSkinConfig().ship_l2d_id     -- 皮肤配置里的**列表**
    # for slot5, slot6 in ipairs(slot0.live2dData.shipL2dId) do
    #     if pg.ship_l2d[slot6] then ... end                     -- 按 id 取行
    # ```
    # ⇒ 游戏是 `ship_skin_template[skin].ship_l2d_id`（有序列表）→ `pg.ship_l2d[id]`
    #
    # ## 旧实现（错，已废）
    # ```
    # for row in l2d.values():
    #     key = id2paint.get(row.get('ship_skin_id'))    -- 反查
    # ```
    # ⇒ 实测错配 30 个模型（审核报告 6）：
    #     naximofu_4 权威 33 / 旧 0      anninvwang_3 权威 30 / 旧 0
    #     qisheng_3  权威 19 / 旧 0      ankeleiqi_3 权威 43 / 旧 25
    #     lafei      权威  0 / 旧 48    ← 反方向错配（把别人的行算进来）
    # ⇒ 后果：ACTION_MAP 空 ⇒ 点哪儿都不播；或掉进 dragGroupOf 编号轮转乱播
    #
    # ## 新实现
    # ```
    # lid2models: lid → [painting...]（来自 skin.ship_l2d_id，**顺序 = 皮肤表顺序**）
    # pairs = [(model, row)]，按 (model, lid) 去重（多皮肤可共享同一 lid）
    # 顺序保留：同一模型的条目顺序 = skin 表顺序 × 该 skin 的 ship_l2d_id 顺序
    # （DragParts 优先级依赖这个顺序，不要排序）
    # ```
    # ## 兜底
    # 若权威路径一条都没有（极端情况），退回旧反查，避免整库产出为空。
    # ═══════════════════════════════════════════════════════════════════
    lid2models = defaultdict(list)
    for _sid, _srow in skin.items():
        if not isinstance(_srow, dict):
            continue
        _paint = _srow.get('painting') or ''
        if not _paint:
            continue
        for _lid in (_srow.get('ship_l2d_id') or []):
            _k = str(_lid)
            if _k in l2d:
                lid2models[_k].append(_paint)

    # ═══ 🔴 2026-12-09：painting → 该 painting 的 sid 集合（三路并集判据要用）═══
    # 与 lid2models 同源，但保留**全部** sid（不过滤 lid 是否存在），
    # 因为「前缀法」要拿 sid 去做 startswith 判断。
    painting_sids = defaultdict(set)
    for _sid, _srow in skin.items():
        if not isinstance(_srow, dict):
            continue
        _paint = _srow.get('painting') or ''
        if not _paint:
            continue
        painting_sids[_paint].add(str(_sid))

    # ═══ 2026-12-04：只收录**真的有 Live2D 资产**的皮肤 ═══
    # ## 为什么必须校验（用户实测打回三次）
    # `ship_l2d_id` 是皮肤表里的**通用字段**，Spine 皮肤和静态立绘皮肤也带着它
    # （配置复制，常与前一版完全相同）。只看这个字段会把根本不是 Live2D 的
    # 皮肤收进 L2D 映射表。
    # 实测 9 个误收：anninvwang_3 / baerdimo_h / chuyue_3 / fulici_3 /
    #   hailunna_5 / lafeiii_4 / naximofu_3 / naximofu_4 / qisheng_3
    #   其中 6 个是 Spine（有 spinepainting/），3 个是静态立绘（只有 painting/）
    #   它们的 Output/Live2D/<名>/ 全不存在 ⇒ 进表后页面按表找文件必失败。
    # ## 判据选谁
    # 用 files/AssetBundles/live2d/<painting>（设备镜像，权威）：
    #   · 不用 Output/Live2D/（导出产物，可能滞后/被清理）
    #   · 不用 spinepainting 反推（判「是 Spine」不等于判「不是 Live2D」）
    if not ALLOW_MISSING_ASSET:
        _ab_l2d = os.path.join(P.AB, 'live2d')
        if os.path.isdir(_ab_l2d):
            _kept = defaultdict(list)
            _dropped = []
            for _k, _mods in lid2models.items():
                for _m in _mods:
                    if os.path.exists(os.path.join(_ab_l2d, _m)):
                        _kept[_k].append(_m)
                    else:
                        _dropped.append((_m, _k))
            lid2models = _kept
            if _dropped:
                _names = sorted({d[0] for d in _dropped})
                print('[i] 跳过 %d 个皮肤（%d 条 lid）：无 live2d 资产，不是 L2D 模型'
                      % (len(_names), len(_dropped)))
                print('     %s%s' % (', '.join(_names[:12]),
                                     ' ...' if len(_names) > 12 else ''))
        else:
            print('[!] 未找到 %s，跳过资产校验（结果可能含非 L2D 皮肤）' % _ab_l2d)

    pairs = []
    seen = set()
    for _lid, _mods in lid2models.items():
        _row = l2d[_lid]
        for _m in _mods:
            _t = (_m, _lid)
            if _t in seen:
                continue
            seen.add(_t)
            pairs.append((_m, _row))

    # ═══ 🔴 2026-12-09 补：`lid2models` **本身不全**，必须补另两路 ═══
    # ## 缺陷（用户实测：buleisite_2 的 TouchDrag2/3 两边都无效）
    # ```
    # buleisite_2 的 ship_l2d_id 列表只有 3 个：8990311 / 8990312 / 8990313
    # 但真源里真正的 circle 行在：
    #   89903115  TouchDrag1  param=touch_drag1  circle=True
    #   89903116  TouchDrag2  param=touch_drag2  circle=True
    #   89903117  TouchDrag3  param=touch_drag3  circle=True
    # ⇒ 这 3 行**不在 lid 列表里** ⇒ 旧 pairs 只拿到 0 个 circle
    # ⇒ 页面没有 STATE_TOGGLES ⇒ 点击无效（用户实测确认）
    # ```
    # ## 全库实测：三种归属判据各有盲区
    # ```
    # 对 2715 个 painting 统计：
    #   前缀法 == lid列表法 :  2690
    #   前缀法更全（lid列表缺）:    6   ← buleisite_2 属此类
    #   lid列表更全（前缀法缺）:   19   ← feiteliekaer_4(+8) / anninvwang_3(+30)
    # ⇒ 必须三路并集
    # ```
    # ## 补法：对每个 painting 补「前缀法」与「ship_skin_id 法」命中的行
    # ⚠️ 只补**该 painting 确实有 L2D 资产**的（与上面的资产校验口径一致），
    #    否则又会把无资产皮肤的 lid 收进来。
    _pre_added = 0
    _sid_added = 0
    # ═══ 🔴 2026-12-09 最终判据（与 build_l2d_behavior.py 完全一致）═══
    # 三处证据都会说谎，但强度不同：
    #   lid 列表      不可信：18 个 painting 的 lid 列表「抄了前一个皮肤」
    #                  例 buleisite_3(899032) 用 89903101 / shi_2(205161) 用 20515101
    #   ship_skin_id  1.5% 脏数据（lid=19903239 写 199041，用户实测否定）
    #   数字前缀      98.6% 有效，且与用户实测一致
    # ⇒ 前缀优先 → sid 兜底 → lid 列表最后
    _all_sids_sorted = sorted({str(k) for k in skin.keys()}, key=len, reverse=True)
    _sid2paint = {}
    for _s3, _r3 in skin.items():
        if isinstance(_r3, dict):
            _p3 = str(_r3.get('painting') or '')
            if _p3:
                _sid2paint[str(_s3)] = _p3

    def _owner_of(lid, sid):
        """前缀最长匹配 → sid 兜底 → lid 列表最后。"""
        _rs = str(lid)
        for _s in _all_sids_sorted:
            if _rs.startswith(_s):
                return _sid2paint.get(_s)
        if sid is not None:
            _p = _sid2paint.get(str(sid))
            if _p:
                return _p
        return None

    # 用最终判据重建 pairs（覆盖前面 lid2models 的结果）
    pairs = []
    seen = set()
    for _lid, _row in l2d.items():
        if not isinstance(_row, dict):
            continue
        _own = _owner_of(_lid, _row.get('ship_skin_id'))
        if not _own:
            continue
        # 资产校验：只收有 L2D 资产的皮肤
        if not ALLOW_MISSING_ASSET and not os.path.exists(os.path.join(P.AB, 'live2d', _own)):
            continue
        _t = (_own, _lid)
        if _t in seen:
            continue
        seen.add(_t)
        pairs.append((_own, _row))
    print('[i] 按「前缀优先→sid兜底」重建归属：%d 条' % len(pairs))
    if _pre_added or _sid_added:
        print('[i] 补入 lid2models 漏收的行：前缀法 %d 条 / ship_skin_id 法 %d 条'
              % (_pre_added, _sid_added))

    if not pairs:                      # 兜底：退回旧反查
        for _row in l2d.values():
            if not isinstance(_row, dict):
                continue
            _k = id2paint.get(_row.get('ship_skin_id'))
            if _k:
                pairs.append((_k, _row))
            else:
                unmapped.append(_row.get('ship_skin_id'))

    for key, row in pairs:
        # 注入该模型的动作组清单，供 classify 判断「parameter 是不是动作名」
        globals()['_MOTION_GROUPS'] = _motion_groups_for(key)
        globals()['_PARAM_NAMES'] = _param_names_for(key)
        kind, extra = classify(row)
        param = row.get('parameter')
        if param == 'empty':
            param = None
        entry = {'draw': row.get('draw_able_name') or '', 'kind': kind}
        # ⚠️ override 成 action 时，原 `parameter` 通常不能再当 param 导出，
        # 否则前端会照参数名去找 drawable（那个「点了没反应」的成因）。
        #
        # 🔴 2026-12-11 例外：**同名不代表互斥**。
        # 全库 41 行的 `parameter` 既是动作组名、又是模型真实参数名
        # （`classify` 里已判定并打了 `param_also_action`）。这类行两者都该留：
        #   · `action`  走点击触发（ACTION_MAP）
        #   · `param`   走拖动通道（DRAG_MAP 用参数名作主键，index.html:18876）
        # 真源 `live2ddrag.lua:688-712 updateDrag` 全程不读 parameter，
        # 所以 `param` 是**页面设计**的要求；清空它 = 让页面读 undefined ⇒ 拖不动。
        if kind == 'action' and extra.get('param_was_action') and not extra.get('param_also_action'):
            param = None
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
            #
            # 🔴 2026-11-05 例外：**`start_value` 的 0 是合法值，不能当「无设置」丢掉。**
            #   为什么（`aerbien_3 / TouchDrag2` 实测，`ship_l2d.json` id=20607202）：
            #   ```
            #     start_value = **0**    revert = 100    revert_smooth = 100    range = [0, 10]
            #   ```
            #   真源 `live2ddrag.lua:927-955` 的 `checkReset()` 到期时
            #   `setTargetValue(slot0.startValue)` ⇒ **回弹目标就是 `startValue`**。
            #   旧代码把 `start_value=0` 过滤掉 ⇒ 产物里 `start_value` 全是 None
            #   ⇒ 前端回弹取不到目标 ⇒ 只能退回「当前值」（等于不回弹）。
            #   全库受影响：`revert > 0` 的 **57 行 / 52 模型**（`revert=100` 最多）。
            # ⚠️ 其它字段保持旧行为（它们的 0 确实等于「无设置」）。
            if k == 'start_value':
                if v is not None and v != '':
                    entry[k] = v
            elif v not in (None, 0, '', '0'):
                entry[k] = v
        # ═══ 🔴 2026-11-05 补三个「前端需要但整段未导出」的字段（§287）═══
        #
        # 为什么必须补（子代理实测 + 本轮复核源表 2505 行确认）：
        #
        # ## `id` —— 有 2505/2505 行，但产物 **0 行**
        # ```
        # 真源 `live2ddrag.lua:1443`  `slot1 = slot0.id`   ← 存档键用**行 id**
        # 前端键：l2d_drag_<id>_<skinId>_<shipId>_target
        # ```
        # 产物没有 `id` ⇒ 前端只能退化成 `c.id||c.param` 用 **param** 当键
        # ⇒ **同模型同 param 的多行共用一键**（实测 8 组 / 2 模型：
        #    `aijier_3` 的 touch_drag1/touch_drag2、`qiershazhi_2` 的 touch_drag2..7）
        # ⇒ 拖 A 区会覆盖 B 区的存档。
        #
        # ## `save_parameter` —— 源 5 行 == -1，产物 **0 行**
        # ```
        # 真源 `live2ddrag.lua:1447`  `if revert == -1 and slot0.saveParameterFlag then`
        # 前端：`if(c && c.revert===-1 && c.save_parameter!==-1)`
        # ```
        # 产物缺该键 ⇒ `c.save_parameter` 是 `undefined` ⇒ `!== -1` **恒真**
        # ⇒ 真源**明确禁止保存**的 5 行（10213433/34/35/13447/13448，全 `ship_skin_id=102134`）
        #    会被错误落盘。
        #
        # ## `offset_circle` —— 源 1 行，产物 **0 行**
        # ```
        # 真源 `live2ddrag.lua:714-735` 的 `updateCircleDrag`：按住绕 pos 转，角度 → range[2]*ang
        # 唯一一行：id=40501306（`bisimai_4 / TouchDrag6`），pos=[4.95,3.4,0], start=0
        # ```
        # 产物缺它 ⇒ 该行 `kind` 落到 `none` ⇒ **完全无交互**。
        #
        # ⚠️ 三个字段的「默认值过滤」规则各不相同，不能一刀切：
        #    · `id`            —— **任何非空值都落盘**（它是身份，不是配置）
        #    · `save_parameter` —— **0 是默认（允许保存）⇒ 只落 -1**（禁止保存）
        #    · `offset_circle`  —— dict/list，**非空即落**（0/'' 才是无配置）
        _id = row.get('id')
        if _id not in (None, '', 0, '0'):
            entry['id'] = _id
        _sp = row.get('save_parameter')
        # ⚠️ 只落 `-1`：`0` 表示「允许保存」= 缺省语义，落盘只会膨胀产物
        #    且前端判据是 `!== -1`，缺键与 0 行为一致 ⇒ 落 0 无收益。
        if _sp == -1 or _sp == '-1':
            entry['save_parameter'] = -1
        _oc = row.get('offset_circle')
        if _oc not in (None, '', '0', 0, '{}', '[]'):
            try:
                _oco = json.loads(_oc) if isinstance(_oc, str) else _oc
            except Exception:
                _oco = None
            if isinstance(_oco, (dict, list)) and _oco:
                entry['offset_circle'] = _oco
        # ═══ 🔴 2026-11-05 补 `listener_data`（§290）═══
        #
        # ## 为什么必须补
        # `type=7`（`DRAG_LISTENER_EVENT`）**全库 31 行全部带 `listener_data`**，
        # 而产物里此前 **0 行有它** ⇒ 前端拿不到「监听哪个事件、怎么改参数值」的配置
        # ⇒ **整个 type=7 机制在画廊里无法实现**（这正是 §289 发现的缺口根因）。
        #
        # ## 数据结构（源表实测）
        # ```json
        # {"type": 1,                                    ← listenerType（监听哪个事件）
        #  "change": [[1, ["touch_drag1"], 0.35],        ← listenerChange（mode, [名字], 增量）
        #             [2, ["touch_idle24"], 0]],            ←   mode1=相对(+delta) / mode2=绝对
        #  "apply": [1, [[-1,0,8], [0,1,0], [1,2,9]]]}   ← listenerApply（可选的待机号映射）
        # ```
        # 对应真源 `live2ddrag.lua:128-206` 的 `onListenerEvent` 三个消费点：
        # ```
        # :128  if slot0.listenerType == slot1 then          ← type 字段
        # :137  if listenerChange and #listenerChange > 0 …  ← change 字段
        # :175  if listenerApply and #listenerApply > 0 …    ← apply 字段
        # ```
        # ⚠️ 源表里 `listener_type` / `listener_change` / `listener_apply` 三个**独立字段**
        #    全都是 0 非默认 —— 因为它们**嵌套在 `listener_data` 里**，不是独立列。
        #    （这是本轮差点误判成「数据缺失」的地方，记在此）
        #
        # ## type 分布（实测）
        # ```
        # listener_data.type: {1: 42, 2: 11, 3: 7}
        # type=7 且带 listener_data: **31 / 31**（100%）
        # ```
        _ld = row.get('listener_data')
        if _ld not in (None, '', '0', 0, '{}', '[]'):
            try:
                _ldo = json.loads(_ld) if isinstance(_ld, str) else _ld
            except Exception:
                _ldo = None
            if isinstance(_ldo, dict) and _ldo:
                entry['listener_data'] = _ldo
        # 🔴 2026-11-03：A/B 档字段补齐（§183/§184 分档结论）。
        # 此前整段丢弃，导致「点击后往哪边反应」「拖拽方向约束」「绝对值域」全缺失。
        #   parts_data   {"parts":[0,1],"type":2} → 一个交互驱动多个 part（A 档）
        #   react_pos_x/y 反应位置偏移，决定点击后角色往哪边动（A 档）
        #   drag_direct  0=双向 / 1=仅X / 2=仅Y，拖拽方向约束（B 档）
        #   range_abs    1=绝对值域 / 0=相对值域，影响拖动映射（B 档）
        _pd = row.get('parts_data')
        if _pd and _pd not in ('', '0', '{}', '[]'):
            try:
                _o = json.loads(_pd) if isinstance(_pd, str) else _pd
                if isinstance(_o, dict) and _o.get('parts'):
                    entry['parts_data'] = {'parts': _o['parts']}
                    if _o.get('type') is not None:
                        entry['parts_data']['type'] = _o['type']
            except Exception:
                pass
        for k in ('react_pos_x', 'react_pos_y'):
            v = row.get(k)
            if v not in (None, 0, '', '0'):
                entry[k] = v
        for k in ('drag_direct', 'range_abs'):
            v = row.get(k)
            # ⚠️ drag_direct 的 0 是有效语义（0=双向），不能按「非零」过滤；
            #    只有 None / 空串才代表「无此设置」。
            if v not in (None, ''):
                try:
                    entry[k] = int(v)
                except (TypeError, ValueError):
                    pass
        by_model[key.lower()].append(entry)

    # ═══ S852 丢弃台账（审核报告 1 要求：不许静默丢弃）═══
    # 统计「有 listener_data 但无目标参数名 ⇒ 无法导出 state_sets」的行，显式打印。
    # 这些行**仍然进 map**（它们的 range/mode/smooth 等字段有效），
    # 只是没有可写的目标参数 ⇒ state_sets 不导出是**正确**的，但必须可见。
    _drop = []
    for rid, row in l2d.items():
        if not isinstance(row, dict):
            continue
        _ld = row.get('listener_data')
        if not (isinstance(_ld, dict) and _ld.get('change')):
            continue
        _p = row.get('parameter')
        if _p is None or _p == '' or _p == 'empty':
            _drop.append((rid, _p, len(_ld.get('change') or [])))
    globals()['_LISTENER_DROP'] = _drop


    # ═══════════════════════════════════════════════════════════════════
    # 🔴 2026-11-09 S965：`_hx` 画法变体**继承基础皮肤的配置**
    #
    # ## 为什么（技能 §9.3 + 审核 5-6）
    # ```
    # 画法变体不是另一张皮肤，应直接继承本皮肤
    # 26 个 _hx 目录里，7 个的基础名在 map 里有行
    # 不继承 ⇒ 这 71 个 no-entry 区在 2e 里判 PASS ⇒ **假绿**
    #   （产品确实不响应，但那不是「真源无配置」，是该继承没继承）
    # ```
    # ## 继承规则（不是盲拷）—— 依据是实测，不是猜
    # ```
    # 只复制「draw 名在该 _hx 模型自己的 moc3 里存在」的条目
    # 实测 _hx 的区名集合 ⊂ 基础名的区名集合，6/7 完全覆盖：
    #   aijier_3_hx 9/9 · ankeleqi_2_hx 6/6 · daofeng_5_hx 7/7
    #   ougen_6_hx 4/4 · sitelasibao_2_hx 25/25 · wuqi_3_hx 36/36
    #   只有 xinnong_3_hx 是 5/8（基础 map 的 5 个 draw 名里 2 个在它区里）
    # ⇒ 全量盲拷会把配置挂到不存在的区上（历史上「33 行挂错模型」的形态）
    # ```
    # ## 判据
    # ```
    # 继承后 wuqi_3_hx 的 map 行数应为 32（不是 34 —— 2 个 draw 不在它区里）
    # 重跑 hitarea_class 后 no-entry 应从 205 降到约 134（205 - 71）
    # ═══════════════════════════════════════════════════════════════════
    try:
        _live2d = os.path.join(P.ROOT, 'Output', 'Live2D')
        _hx_dirs = []
        if os.path.isdir(_live2d):
            _hx_dirs = sorted(d for d in os.listdir(_live2d)
                              if d.endswith('_hx') and os.path.isdir(os.path.join(_live2d, d)))
        _inh_rows = 0
        _inh_models = []
        for _hx in _hx_dirs:
            if by_model.get(_hx):        # 自己有行 ⇒ 不继承
                continue
            _base = _hx[:-3]
            _brows = by_model.get(_base) or []
            if not _brows:
                continue
            # 读该 _hx 的 moc3 字节，判断哪些 draw 名真的存在于这个模型
            _blob = b''
            try:
                _moc3 = os.path.join(_live2d, _hx, _hx + '.moc3')
                if os.path.isfile(_moc3):
                    _blob = open(_moc3, 'rb').read()
            except Exception:  # noqa: BLE001
                _blob = b''
            _copied = []
            for _r in _brows:
                _dn = str(_r.get('draw') or '')
                if _blob and _dn and _dn.encode('utf-8') not in _blob:
                    continue          # 该区在这个 _hx 模型里不存在 ⇒ 不挂
                _copied.append(dict(_r))
            if _copied:
                by_model[_hx] = _copied
                _inh_rows += len(_copied)
                _inh_models.append('%s:%d' % (_hx, len(_copied)))
        if _inh_rows:
            print('  _hx 继承：%d 行 / %d 模型（%s）'
                  % (_inh_rows, len(_inh_models), ' '.join(_inh_models[:8])))
    except Exception as _e:  # noqa: BLE001
        print('  ⚠️ _hx 继承失败: %s' % str(_e)[:80])

    return dict(sorted(by_model.items())), sorted(set(unmapped))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true', help='只校验不写盘')
    ap.add_argument('--allow-missing-asset', action='store_true',
                    help='跳过「该皮肤是否真有 live2d 资产」校验（仅离线场景用；'
                         '正常情况必须校验，否则 Spine/静态立绘会被误收进 L2D 表）')
    args = ap.parse_args()
    global ALLOW_MISSING_ASSET
    ALLOW_MISSING_ASSET = args.allow_missing_asset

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

    # ═══ S852 丢弃台账 ═══
    _drop = globals().get('_LISTENER_DROP') or []
    n_ss = sum(1 for rows in data.values() for e in rows if e.get('state_sets'))
    print(f'  listener_data 行: 导出 state_sets {n_ss} / 无目标参数名 {len(_drop)}')
    for rid, p, nc in _drop:
        print(f'    ⚠️ id={rid} parameter={p!r} change={nc} 条 ⇒ 无目标参数名，'
              f'state_sets 不导出（该行仍在 map 里）')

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
