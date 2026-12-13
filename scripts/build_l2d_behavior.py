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

_HERE = os.path.dirname(os.path.abspath(__file__))

if _HERE not in sys.path:

    sys.path.insert(0, _HERE)

import paths as P  # noqa: E402

ROOT = P.ROOT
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
    """painting 名 → skin_id 集合。

    ## 🔴 2026-12-09 修：空集必须返回空集，不能返回 None
    ```
    原实现：return ids or None
    ⇒ 模板里找不到该 painting 时返回 None
    ⇒ 调用处 `if sids is not None:` 判据变成「不过滤」
    ⇒ **把全库 2052 行都当成这个模型的** 
    ⇒ 实测后果：
        beianpudunii_2  zones=122 sp=99   （正常 30-40 / 10-30）
        liekexingdunii_2 zones=122 sp=237
    ⇒ 生成的是「别的模型的数据冒充本模型」
    ⇒ 回归 FAIL 里 srcRows=0 的那几条就是这个原因
    ```
    ## 正确语义
    - 模板文件不存在  → None（无法判断，调用处应报错跳过）
    - 模板存在但无匹配 → **set()**（明确知道没有，调用处应跳过该模型）
    """
    if not os.path.isfile(SKIN_TPL):
        return None
    tpl = load(SKIN_TPL)
    ids = set()
    for k, v in tpl.items():
        # 🔴 2026-12-13 修（11 个模型缺 l2d_behavior 的根因之一）：大小写不敏感匹配。
        #   ## 缺陷
        #   原来是精确比较 `== painting`，但**我们的模型名是全小写**，而模板里的
        #   painting 有大小写：
        #     我们 liekexingdunii_2  vs  模板 liekexingdunII_2
        #     我们 yuekechengii_3   vs  模板 yuekechengII_3
        #     我们 lafeiii_3        vs  模板 lafeiII_3
        #     我们 beianpudunii_2   vs  模板 beianpudunII_2
        #   ⇒ 精确比较全部失配 ⇒ 这 4 个模型的 skin_ids 为空 ⇒ 跳过生成 behavior。
        #   ## 为什么敢改成折叠匹配（实测验证过）
        #   全库有 142 组「折叠后同名」的冲突，但绝大多数是 skin_id 900xxx 的
        #   特殊皮肤（painting 名带 -ui 后缀，如 kenisibao-ui），不是真皮肤。
        #   实测：这 4 个目标模型折叠后**各只命中 1 个** skin_id，无歧义。
        #   已有 131 个 behavior 模型里只有 wuzang_3 会多命中（305102 + 900458），
        #   ⇒ 加一条「优先非 900xxx」的规则兜底。
        if isinstance(v, dict) and str(v.get('painting') or '').lower() == painting.lower():
            try:
                ids.add(int(k))
            except Exception:
                pass
    # 折叠匹配可能同时命中 900xxx（特殊皮肤，painting 名常带 -ui）。
    # 若有非 900xxx 的命中，优先用它们；否则保留全部。
    _real = {i for i in ids if not str(i).startswith("900")}
    if _real:
        ids = _real
    # 🔴 2026-12-13 **用户决定：不收录 `_hx`（和谐变体）模型**。
    #   参照 SIREN：它的 catalog.json 462 条里 `_hx` 条目 **0 个**，
    #   `extract.js` 也是单皮肤手动提取，不扫 `_hx`。
    #   ⇒ 这里**不做** `_hx` 后缀回退，让它们继续走 SKIP（不生成 behavior 文件）。
    #   （曾短暂加过回退，已按用户指示撤回。）
    return ids


def lid_owner_map():
    """lid(str) -> painting。来自 `ship_skin_template.json` 的 `ship_l2d_id` 列表。

    ## 🔴 2026-12-09 新增（用户实测打回后的正解）
    ```
    为什么需要它：
      `ship_l2d.json` 行内的 `ship_skin_id` **不可靠**。
      实测 ankele iqi_3（sid=199032）的 43 个 lid 里，19 个行内写成 199041，
      分布零散（19903222..236 + 239 + 242 + 243）⇒ 逐行填错，不是区块复制。
      只按 ship_skin_id 过滤会漏掉 18 行，其中 5 个是 circle
      ⇒ 新链少 5 个判定区 ⇒ 用户实测「TouchDrag20 点击无效」。
    ```
    ## 为什么 `ship_l2d_id` 才是主判据
    ```
    皮肤表的 `ship_l2d_id` 是**游戏加载依据**（游戏按它去拼 bundle 名），
    行为表的 `ship_skin_id` 只是一列备注 —— 冲突时以加载依据为准。
    ```
    ## 返回
    ```
    dict: str(lid) -> painting 名。模板不可读时返回 {}（调用处退化为只按 sid 判）。
    ```
    """
    if not os.path.isfile(SKIN_TPL):
        return {}
    tpl = load(SKIN_TPL)
    out = {}
    for _sid, _row in tpl.items():
        if not isinstance(_row, dict):
            continue
        _paint = str(_row.get('painting') or '')
        if not _paint:
            continue
        for _lid in (_row.get('ship_l2d_id') or []):
            out[str(_lid)] = _paint
    return out


def _all_sid_set():
    """全库所有 sid（str 集合），**按长度降序**（前缀最长匹配用）。

    ## 为什么需要（2026-12-09，用户两次实测打回后的正解）
    ```
    真源三处证据都会说谎，但证据强度不同：

    【lid 列表】不可信 —— 18 个 painting 的 lid 列表「抄了前一个皮肤」
      例：buleisite_3(sid=899032) 的 lid 是 89903101... = buleisite_2(sid=899031) 的段
          shi_2(205161) 用 20515101、fulici_3(407042) 用 40704101、
          naximofu_3/4(799022/799023) 用 79902101、anninvwang_3 用 960012101
      ⇒ 用 lid 列表判归属，会把整片数据搬到隔壁皮肤

    【ship_skin_id】1.5% 行是脏数据
      例：lid=19903239 的行写 sid=199041，但用户实测
          「ankeleiqi_3 的 idle 下 TouchDrag20 点击有效」

    【lid 数字前缀】98.6% 有效，且与用户实测一致
      例：19903239 前缀 199032 → ankele iqi_3 ✅（用户实测）
          89903115 前缀 899031 → buleisite_2 ✅
    ```

    ## 判据（最终）
    ```
    ① 先按 lid 数字前缀最长匹配（98.6% 的行能定）
    ② 前缀无归属时（56 行，都是 lid=101/102/201 这种无前缀短号）才用 ship_skin_id
    ⇒ lid 列表只作为「最后兜底」，不参与主判据
    ```
    """
    if not os.path.isfile(SKIN_TPL):
        return set()
    tpl = load(SKIN_TPL)
    return sorted({str(k) for k in tpl.keys()}, key=len, reverse=True)


def _sid_to_painting():
    """sid(str) -> painting。前缀命中后用它反查模型名。"""
    if not os.path.isfile(SKIN_TPL):
        return {}
    tpl = load(SKIN_TPL)
    out = {}
    for _sid, _row in tpl.items():
        if isinstance(_row, dict):
            _p = str(_row.get('painting') or '')
            if _p:
                out[str(_sid)] = _p
    return out


def owner_of_lid(lid, sid, prefix_cache, sid2paint, lid_owner, model):
    """判定一行属于哪个 painting。返回 True 表示属于 `model`。

    ## 判据优先级（2026-12-09 最终版，用户两次实测打回后确立）
    ```
    ① 数字前缀最长匹配        ← 主判据（98.6% 有效，与用户实测一致）
    ② ship_skin_id           ← 前缀无归属时的兜底（56 行，无前缀短号 lid）
    ③ lid 在皮肤表列表里      ← 最后兜底（列表本身有 18 处复制错，不可单独用）
    ```
    ⚠️ 顺序不能反：若把 ③ 放前面，buleisite_3 会把 buleisite_2 的数据抢走。
    """
    _rid = str(lid)
    # 🔴 2026-12-13：三处比较都要大小写不敏感。
    #   模板里的 painting 有大小写（liekexingdunII_2），我们的模型名是全小写
    #   （liekexingdunii_2）⇒ 精确比较全部 False ⇒ 37 行全被过滤掉 ⇒ SKIP。
    #   实测：_lid_owner['10716101']='liekexingdunII_2'、model='liekexingdunii_2'。
    _mlow = model.lower()

    def _eq(p):
        return (p or '').lower() == _mlow

    # ① 前缀最长匹配
    for _s in prefix_cache:
        if _rid.startswith(_s):
            return _eq(sid2paint.get(_s))
    # ② ship_skin_id 兜底（此时前缀完全无归属）
    if sid is not None:
        _p = sid2paint.get(str(sid))
        if _p:
            return _eq(_p)
    # ③ lid 列表最后兜底
    return _eq(lid_owner.get(_rid))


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
    # ═══ 🔴 2026-12-09 修：空集必须跳过，不能退化成「不过滤」═══
    # 见 skin_ids_for 的注释：`return ids or None` 曾导致
    # beianpudunii_2 / liekexingdunii_2 拿到全库 2052 行（zones=122、sp=99/237）
    if sids is None:
        return None, 'ship_skin_template.json 不可读，无法确定 skin id'
    if not sids:
        return None, 'ship_skin_template 里找不到该 painting 的 skin id（数据缺口）'

    # ═══ 🔴 2026-12-09 三次修（用户实测打回两次后的最终判据：**三路并集**）═══
    # ## 两次错误的方向（都写下来防再犯）
    # ```
    # 第一次：只按 `ship_skin_id in sids`
    #   ⇒ ankele iqi_3 漏 18 行（19 个 lid 的行内 sid 写成 199041，零散分布）
    #   ⇒ 漏 5 个 circle ⇒ 用户实测「TouchDrag20 点击无效」= 真错误
    #
    # 第二次：改成「lid 列表 ∪ ship_skin_id」
    #   ⇒ 修好了 ankele iqi_3，但 buleisite_2 仍有问题：
    #     它的 lid 列表只有 3 个（8990311/312/313），而真正的 circle 在
    #     89903115/316/317 —— **不在 lid 列表里**
    #   ⇒ 揭示了：lid 列表本身也可能不全
    # ```
    # ## 三路并集（全库实测的必要性）
    # ```
    # 对 2715 个 painting 统计三者覆盖：
    #   前缀法 == lid列表法 :  2690（绝大多数一致）
    #   前缀法更全（lid列表缺）:    6   ← 例 buleisite_2
    #   lid列表更全（前缀法缺）:   19   ← 例 feiteliekaer_4(多8) / anninvwang_3(多30)
    # ⇒ 任何单一路径或两路并集都会漏
    # ⇒ 必须三路并集：
    #      ① lid ∈ ship_l2d_id 列表           （游戏加载依据）
    #      ② ship_skin_id ∈ 该 painting 的 sid 集合（行内声明）
    #      ③ lid 数字前缀 == sid               （编号规则，全库 96% 成立）
    # ```
    # ## 安全方向
    # ```
    # 并集只会多收、不会少收。
    # 少收 = "点了没反应"（致命，用户会立刻发现）
    # 多收 = "多出假区"（需要三路同时错，概率极低；且真源里 circle 行本身就少）
    # ```
    _lid_owner = lid_owner_map()      # lid(str) -> painting（来自 ship_skin_template）
    _sid_strs = {str(x) for x in sids}
    # ═══ 🔴 2026-12-09 最终判据（用户两次实测打回后确立）═══
    # 三处证据都会说谎，但强度不同：
    #   lid 列表      不可信：18 个 painting 的 lid 列表「抄了前一个皮肤」
    #   ship_skin_id  1.5% 脏数据（lid=19903239 写 sid=199041，用户实测否定）
    #   数字前缀      98.6% 有效，且与用户实测一致
    # ⇒ 前缀优先 → sid 兜底 → lid 列表最后
    _prefix = _all_sid_set()
    _sid2p = _sid_to_painting()
    mine = []
    for r in rows:
        if not isinstance(r, dict):
            continue
        if not owner_of_lid(r.get('id'), r.get('ship_skin_id'),
                            _prefix, _sid2p, _lid_owner, model):
            continue
        mine.append(r)

    # 🔴 2026-12-13 **用户决定：改成 SIREN 的「缺数据不中断」策略**。
    #   ## SIREN 的做法（实测 `node scripts/extract.js abeikelongbi_3`）
    #   ```
    #   [warn] moc3 参数表(min/max/defaults)解析失败，跳过 defaults.json
    #     l2d: abeikelongbi_3.l2d.json（0 台机器）
    #   [progress] 100 完成
    #   完成: abeikelongbi_3
    #   ```
    #   ⇒ **缺什么就跳过什么，其余照常产出**，不报错、不中断。
    #   ## 我们原来
    #   `if not mine: return None, ...` ⇒ 整个模型 SKIP，不生成文件。
    #   ## 改成
    #   无交互行时 `mine=[]`，**继续往下生成**（zones=[] / stateParams 仍从 motion 曲线得出）。
    #   实测这 122 个模型有 14-15 个动作，stateParams 能正常推导。
    #   ⚠️ 但如果连 motion 目录都没有（:416），那确实无法生成，仍然 SKIP。
    if not mine:
        print('  [WARN] %-24s 无交互行（zones=[]），按 SIREN 策略继续生成' % model)
    mdir = motion_dir(model)
    if not mdir:
        return None, f'无 motion 目录：{os.path.join(L2D_DIR, model, "motion")}'

    # ═══ 提前扫出实际存在的 motion 文件（供 play_motion 的 missingInAsset 判据）═══
    # 判据用**文件存在性**而非 model3.json 声明：后者本身是导出器产物、可能不全，
    # 真正决定"能不能播"的是 .motion3.json 在不在。
    _motionFiles = {f[:-len('.motion3.json')] for f in os.listdir(mdir)
                    if f.endswith('.motion3.json')}

    # ── zones ──
    # ═══ 🔴 2026-12-09 修：同一个 draw 在真源里可能有多行，必须**聚合**不能覆盖 ═══
    # ## 实测（全库统计）
    # ```
    # 同一 (skin, draw) 有多行且都有 action_trigger 的组合：**58 个**，最多 7 行
    #   例：skin=101170 TouchDrag10 → 7 行
    #       skin=101511 TouchDrag1  → 2 行（id=49905302 param=touch_drag1
    #                                    id=49905303 param=jlkg3）
    # ```
    # ## 我第一版的缺陷
    # ```python
    # zones[draw] = { ... }     # ← 直接覆盖 ⇒ 只剩最后一行
    # ```
    # ⇒ `aijier_4/TouchDrag1` 丢了 `touch_drag1`，只剩 `jlkg3`
    # ⇒ 回归脚本判 FAIL（点击后 touch_drag1 期待 10 实际 0）
    # ## 修法
    # 按 draw 累积 effects（数组），trigger 取第一行的（真源里同 draw 多行的 type 一致），
    # source 保留所有 id 便于追溯。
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
            # ═══ 🔴 2026-12-09 修：`focus` 必须两级回退（与 `down` 同族）═══
            # ## 缺陷（实测 feiteliekaer_4/TouchDrag8）
            # ```
            # 真源行：at = {action:"touch_drag8", down:1, focus:1, type:2}
            #       顶层 focus = null
            # 原实现：bool(r.get('focus'))  ⇒ 只读顶层 ⇒ 得到 **false**
            # 真源意图：focus=1 表示「动作播放中也能响应」（第四次重播的关键）
            # ```
            # ## 为什么重要
            # 用户报「多次点判定区8时画面会抖动，第四次没重播」
            # `focus=1` 正是「不必等播完就能再次触发」的标志，
            # 丢了它 ⇒ 生成侧描述就与真源不符 ⇒ 消费侧无从判断。
            # ## 修法
            # 与 `down` 同级做两级回退：顶层 → `at` 内部。
            'focus': bool(r.get('focus') or at.get('focus')),
            'down': bool(r.get('down') or at.get('down')),
            'time': r.get('time') if isinstance(r.get('time'), (int, float)) else at.get('time'),
            'clickCd': r.get('click_cd') if isinstance(r.get('click_cd'), list) else None,
            # ═══ 🔴 2026-12-09 新增：`limit_time` 必须导出 ═══
            # 真源 `live2ddrag.lua:58` `slot0.limitTime = slot1.limit_time > 0 and slot1.limit_time or 4`
            # ⇒ 它是「该区点击后的自封冷却秒数」，缺省 4 秒。
            # 实测 TouchDrag8 = **0.1**（几乎无冷却）⇒ 这正是「能连续快速点」的原因。
            # 页面 `_clickCdApply` 已有消费逻辑（三级回退），但 map 侧没导出时只能吃缺省 4 秒
            # ⇒ 与真源不符（真源 0.1）⇒ 第四次点击被 4 秒冷却挡住 ⇒ 不重播。
            'limitTimeSec': (r.get('limit_time')
                             if isinstance(r.get('limit_time'), (int, float))
                             else (at.get('limit_time')
                                   if isinstance(at.get('limit_time'), (int, float)) else None)),
        }

        effects = []
        action = at.get('action')
        # ① 播动作
        if action:
            grp = str(action)
            if grp == 'idle' and ata and isinstance(ata.get('idle'), (int, float)) and ata['idle'] > 0:
                grp = 'idle%d' % int(ata['idle'])
            pm = {'kind': 'play_motion', 'group': grp,
                  'target': at.get('target'),
                  'srcId': r.get('id'),
                  'source': 'action_trigger.action'}
            # ═══ 🔴 2026-12-09 新增：标记「产物里没有这个动作」 ═══
            # ## 为什么（实测全库 40 条，全部属此类）
            # ```
            # 分类统计（对照 model3.json 的 Motions 声明）：
            #   真源陈旧（model3 也没声明）: 40 条
            #   导出遗漏（model3 声明了但文件没导出）: 0 条
            # ```
            # ⇒ 这些区在**游戏里也没有动作**，点它本来就该无反应。
            # ## 当前行为的问题
            # 页面 play() 找不到动作组时静默 `return false`
            # ⇒ 用户点了没反应，**分不清是"坏了"还是"本来就如此"**
            # ## 修法
            # 生成时把事实写进数据：`missingInAsset: true`
            # 消费侧可据此禁用该区 / 提示"该区无动作"
            # ⚠️ 判据用**文件存在性**（.motion3.json 在不在 motion 目录），
            #    不用 model3.json 声明 —— 后者本身是导出器产物，可能不全；
            #    真正决定"能不能播"的是文件在不在。
            if '_motionFiles' in locals() and _motionFiles is not None:
                if grp not in _motionFiles:
                    # main_N 允许回退 main_3（真源 checkActionProfile）
                    if not (grp.startswith('main_') and 'main_3' in _motionFiles):
                        pm['missingInAsset'] = True
            effects.append(pm)
        # ═══ 🔴 2026-12-09 修：circle 有**两条**真源通道 ═══
        # ## 缺陷（compare_chains 实测暴露）
        # ```
        # bisimai_4 / TouchDrag6 / param=touch_drag6
        #   action_trigger = ""                                  ← 空，无 circle 标记
        #   offset_circle  = {"pos":[4.95,3.4,0],"start":0}      ← 圆盘定义在这
        #   range = [0,4], range_abs = 1, parts_data 有 9 档
        # 本生成器只判 at.get('circle') ⇒ 这一区**整条漏掉**
        # ⇒ behavior 8 个 circle vs map/真源 9 个
        # ```
        # ## 真源依据（build_ship_l2d_map.py §301 逐字引用）
        # ```
        # 真源 updateCircleDrag 前置：if not slot0.offsetCirclePos then return
        # ⇒ **只要 offset_circle 存在，就按圆盘处理**，与 type / offset_x 无关
        # ```
        # ## 全库影响面
        # 仅 1 行（bisimai_4/TouchDrag6），但它是真实交互区，漏了就是"拖了没反应"。
        _offset_circle = None
        _oc_raw = r.get('offset_circle')
        if _oc_raw not in (None, '', '0', 0, '{}', '[]'):
            try:
                _oc_parsed = json.loads(_oc_raw) if isinstance(_oc_raw, str) else _oc_raw
            except Exception:
                _oc_parsed = None
            if isinstance(_oc_parsed, dict) and _oc_parsed.get('pos'):
                _offset_circle = _oc_parsed
        _is_circle = bool(at.get('circle')) or (_offset_circle is not None)

        # ② 状态开关（circle）
        if _is_circle and pname:
            rng = r.get('range') if isinstance(r.get('range'), list) else [0, 1]
            _ev = {
                'kind': 'state_toggle', 'param': pname,
                'onValue': at.get('target'),
                'offValue': rng[0],
                'startValue': r.get('start_value'),
                'mode': r.get('mode'),
                'blend': BLEND.get(r.get('mode') or 1, 'Override'),
                'smoothMs': r.get('smooth'),
                'srcId': r.get('id'),
                'source': ('action_trigger.circle + parameter + range'
                           if at.get('circle') else
                           'offset_circle.pos + parameter + range'),
            }
            if _offset_circle is not None:
                _ev['offsetCircle'] = _offset_circle     # 圆盘中心/起始角
                _ev['rangeAbs'] = r.get('range_abs')
                _ev['partsData'] = r.get('parts_data')   # 分档表（9 档）
            effects.append(_ev)
        elif _is_circle and not pname:
            effects.append({
                'kind': 'circle_no_param',
                'onValue': at.get('target'),
                'range': r.get('range'),
                'srcId': r.get('id'),
                'note': 'parameter=empty；真实写入由 listener_data.change 完成',
                'source': 'action_trigger.circle + parameter=empty',
            })
        # ③ listener 相对/绝对变更
        if ld and isinstance(ld.get('change'), list) and ld['change']:
            effects.append({
                'kind': 'listener', 'param': pname,
                'change': ld['change'],
                'mode': ld.get('type'),
                'srcId': r.get('id'),
                'source': 'listener_data.change',
            })

        if not effects:
            continue          # 纯几何区（无行为）不收录

        cur = zones.get(draw)
        if cur is None:
            zones[draw] = {
                'source': {'ids': [r.get('id')], 'skinId': r.get('ship_skin_id')},
                'geometry': {'kind': 'circle' if _is_circle else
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
        else:
            # 追加 effects + 记录 id（去重）
            cur['effects'].extend(effects)
            ids = cur['source'].setdefault('ids', [])
            if r.get('id') not in ids:
                ids.append(r.get('id'))
            # activeWhen 合并（任一行声明即生效）
            if (ata or r.get('react_condition')) and not cur.get('activeWhen'):
                cur['activeWhen'] = {
                    'idle': ata.get('idle') if ata else None,
                    'idleFocus': ata.get('idle_focus') if ata else None,
                    'enable': ata.get('enable') if (ata and isinstance(ata.get('enable'), list) and ata['enable']) else None,
                    'ignore': ata.get('ignore') if (ata and isinstance(ata.get('ignore'), list) and ata['ignore']) else None,
                    'reactCondition': r.get('react_condition') if isinstance(r.get('react_condition'), dict) else None,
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
    ok = fail = cleaned = 0
    for name in names:
        try:
            data, err = build_model(name)
        except Exception as e:
            data, err = None, 'EXC: %s' % e
        if not data:
            print('  [SKIP] %-24s %s' % (name, err))
            fail += 1
            # ═══ 🔴 2026-12-09 修：跳过时必须**删除旧文件** ═══
            # ## 缺陷（本轮实测，35 个过期文件）
            # ```
            # 上一轮生成了 162 个文件（含 beianpudunii_2 等错误数据）
            # 本轮判据变严后 35 个被 SKIP，但**旧 json 留在磁盘上**
            # ⇒ validate / regress / 页面仍会读到过期数据
            # ⇒ 回归继续对 beianpudunii_2 报 FAIL（它测的是旧的错数据）
            # ```
            # ## 正确语义
            # 「生成器跳过」= 这个模型**不该有** behavior 文件
            # ⇒ 显式删除，让下游立刻看到"没有"而不是"有错数据"
            old = os.path.join(OUT_DIR, name + '.json')
            if os.path.isfile(old) and apply:
                try:
                    os.remove(old)
                    cleaned += 1
                except Exception:
                    pass
            continue
        c = data['counts']
        print('  %-24s zones=%3d(with effects %3d) motions=%3d stateParams=%2d'
              % (name, c['zones'], c['zonesWithEffects'], c['motions'], c['stateParams']))
        ok += 1
        if apply:
            p = os.path.join(OUT_DIR, name + '.json')
            io.open(p, 'w', encoding='utf-8', newline='\n').write(
                json.dumps(data, ensure_ascii=False, separators=(',', ':')))
    print('\n成功 %d / 跳过 %d / 清理过期 %d' % (ok, fail, cleaned))
    if apply:
        # ═══ 输出模型索引（页面按需加载单个文件，需要知道有哪些） ═══
        # 为什么不 merge 成一个大文件：单文件已 800KB，全量会 >100MB，
        # 而页面每次只渲染一个模型 ⇒ 按需 fetch 才是对的。
        try:
            idx = sorted(f[:-5] for f in os.listdir(OUT_DIR) if f.endswith('.json')
                         and f != '_index.json')
            io.open(os.path.join(OUT_DIR, '_index.json'), 'w',
                    encoding='utf-8', newline='\n').write(
                json.dumps(idx, ensure_ascii=False, separators=(',', ':')))
            print('[INDEX] %d 个模型' % len(idx))
        except Exception as e:
            print('[INDEX] 失败: %s' % e)
        print('[APPLY] -> %s' % OUT_DIR)


if __name__ == '__main__':
    main()
