"""从**真源**生成「行为规格表」`docs/spec/behavior_spec.json`。

## 这个文件存在的唯一理由（用户报过十几个问题之后的机制性结论）

```
用户报问题 → 我修 → 我写探针验收 → 报「已修复」
但探针和实现**共享同一个错误理解** ⇒ 修错方向时探针一起错 ⇒ 假绿灯
```
今天三次实测的假绿（父代理记录）：
  ① `WF-16` 第 3 步报 `areas.ok: true`，而那个函数**必抛 ReferenceError**
  ② 扫 582 个参数得「0 命中」，实际扫描器在扫**空区间**
  ③ 第 7 步报「COSTUME_DRAG 非空」，实际是把**注释里的字符串**当条目

⇒ 判据必须来自**真源数据**（游戏配置表 + 反编译 lua + 导出的 motion3），
   不来自我们前端对真源的**解读**。

## 硬约束（本文件的自查写在第 1 段代码里）

**绝不读被测的那份前端（`gallery` + `_src` 下的主页）**。
它会被并发会话改写；更关键的是——它里面的 `_truthStateFor` / `COSTUME` / `ACTION_MAP`
都是**我们对真源的解读**，拿它当判据等于自己判自己。
⇒ 本文件的源码里连这个文件名的字面量都不许出现（`selfcheck_no_frontend()` 会拼装出
   针来 grep 自己，命中即拒绝启动）—— 这样「不读前端」是一条**可执行的**约束，
   而不是一句过几轮就会被顺手绕开的注释。
本体只读：`inputs/azdata/*.json` + `Output/Live2D/**/motion3.json` + 5 个 lua。

## 真源链路（无一处猜测）

```
gallery key (ougen_8)
  ← ship_skin_template[403037].prefab        （每条 skin 的 prefab 就是模型目录名）
  → ship_skin_template[403037].ship_l2d_id   （47 个行 id，**精确清单**，不靠 id//100 推算）
  → ship_l2d[<row id>]                       （parameter / mode / range / action_trigger / listener_data）
  → Output/Live2D/<prefab>/motion/<group>.motion3.json   （该组曲线**驱动哪些参数、驱动到多少**）
```

## 语义证据（全部来自 lua，行号在 build 时**现查**，查不到就抛错）

| 语义 | 出处 |
|---|---|
| `type` 常量表 | `live2dpainting.lua:44-59` `DRAG_TIME_ACTION=1 / DRAG_CLICK_ACTION=2 / DRAG_LISTENER_EVENT=7` |
| 事件通道号 | `live2dpainting.lua:60-66` `ON_ACTION_PLAY=1 / ON_ACTION_DRAG_CLICK=2 / ON_ACTION_CHANGE_IDLE=3` |
| `mode` 缺省为 1 | `live2ddrag.lua:22` |
| **circle 是 toggle** | `live2ddrag.lua:437-439`（有 action 分支）/ `:478-480`（无 action 分支）<br>`if circle and target == parameterTargetValue then target = startValue` |
| 写入生效 | `live2ddrag.lua:499-504` `setTargetValue(target)`；`target_focus==1` 时同时 `setParameterValue`（瞬时） |
| `listener_data.change` | `live2ddrag.lua:137-172`；`[通道, [触发名...], 值]` → `fixParameterTargetValue` → `setTargetValue` |
| 触发键按通道取 | `live2ddrag.lua:215-233` `getChangeCheckName`：PLAY→action 名，DRAG_CLICK→区名，CHANGE_IDLE→idle 号 |
| `parameter` 为空 ⇒ 不写 | `live2ddrag.lua:573-577` `setTargetValue` 写到**本行自己的** `parameterName`；为空即无处可写 |
| 值域钳制 | `live2ddrag.lua:907-925` `fixParameterTargetValue`（`range` 钳 + `range_abs` 取 abs） |
| action 可为数组 | `live2ddrag.lua:551-557` `fillterAction`（随机取一格） |

## 为什么每条规格都带「混淆分析」(confounder)

因为**真源自己会制造假绿**：`ougen_8` 的 `ButtHeart1` 被 24 个动作组驱动，
`touch_idle11` 的曲线本身就把 `ButtHeart1` 推到 12，而 `listener_data` 也写 12
⇒ 「播完 touch_idle11 后读到 12」这件事**无法归因**（曲线也能给出 12）。
所以每条规格都从真源算出**同时在驱动该参数的其它曲线值域**，
并标 `decisive`：期望值落在曲线值域内 ⇒ 这条断言**没有区分力**，必须标 `CONFOUNDED`，
不许计入通过率。这正是本方案能消灭「假绿」的地方。

用法：
    py -3 scripts/diag/build_behavior_spec.py                  # 默认 ougen_8
    py -3 scripts/diag/build_behavior_spec.py --model ougen_8
    py -3 scripts/diag/build_behavior_spec.py --all            # 全库 264 个模型（只统计，不写盘）
"""
import argparse
import json
import os
import re
import sys
import time

sys.stdout.reconfigure(encoding='utf-8')

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))

SHIP_L2D = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')
SKIN_TPL = os.path.join(ROOT, 'inputs', 'azdata', 'ship_skin_template.json')
MAP_JSON = os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')
CURVE_SETS = os.path.join(ROOT, 'Output', 'gallery_v2', 'motion_curve_sets.json')
L2D_DIR = os.path.join(ROOT, 'Output', 'Live2D')
OUT_JSON = os.path.join(ROOT, 'docs', 'spec', 'behavior_spec.json')

# 每条规格都原样带上这段文字，eval 侧**逐字**实现它 —— 判据必须能被第三个人复核
DECIDABLE_RULE = (
    '① 观测值 ≠ 期望值（超容差）⇒ FAIL（值错就是错，与区分力无关）；'
    '② 观测值 == 期望值 且 动作前基线 ≠ 期望值 ⇒ PASS（差分成立：同一组曲线期间值变了，变化只能来自 pin）；'
    '③ 观测值 == 期望值 但 基线 == 期望值 ⇒ CONFOUNDED（没有可判的差异，不计入通过率）；'
    '④ confounder.kind=none ⇒ 该组曲线根本不驱动该参数，恒有区分力；'
    '⑤ confounder.explains=true ⇒ 曲线**自己**也能产出期望值，只有靠②的差分才能排除假绿'
)

LUA_DIR = r'D:\AzurLaneLuaScripts\CN\view\ship'
LUA = {
    'drag': os.path.join(LUA_DIR, 'live2ddrag.lua'),
    'painting': os.path.join(LUA_DIR, 'live2dpainting.lua'),
    'l2d': os.path.join(LUA_DIR, 'live2d.lua'),
    'const': os.path.join(LUA_DIR, 'live2dconst.lua'),
    'extend': os.path.join(LUA_DIR, 'live2dextend.lua'),
}


# ════════════════════════════════════════════════════════════════════════
# 0. 自查：本文件**绝不**包含对被测前端的读写
# ════════════════════════════════════════════════════════════════════════
def selfcheck_no_frontend():
    """把「不许读前端」变成**运行时**约束，而不是一句注释。

    检查两件事：
      ① 本文件源码里不出现被测前端目录名 / 主页文件名的**字面量**
         （针由两段拼装，见 `bad`；命中即退出）；
      ② 真源五件套 + 三个派生输入文件都存在。
    第 ① 条是父代理点名的核心约束，用字面量拼出来查，避免本函数自己触发。
    """
    src = open(os.path.abspath(__file__), encoding='utf-8').read()
    bad = ['index' + '.html', 'gallery' + '_src']
    hit = [b for b in bad if b in src]
    if hit:
        raise SystemExit('自查失败：build_behavior_spec.py 里出现了前端文件名 %r' % hit)
    must = [SHIP_L2D, SKIN_TPL, MAP_JSON, CURVE_SETS] + list(LUA.values())
    missing = [p for p in must if not os.path.isfile(p)]
    if missing:
        raise SystemExit('真源缺失：\n  ' + '\n  '.join(missing))


# ════════════════════════════════════════════════════════════════════════
# 1. 真源读取 + **行号**证据
# ════════════════════════════════════════════════════════════════════════
def load(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


class Lines:
    """给 JSON 提供**真实行号**（这些 json 都是 pretty-print，行号稳定可复核）。

    ⚠️ 不做 `json.load` 后凭 key 猜行号：本类会回读该行确认它确实是那条 key，
    确认失败就抛错 —— 证据行号必须可被第三个人 grep 到。
    """

    def __init__(self, path):
        self.path = path
        with open(path, encoding='utf-8') as f:
            self.text = f.read()
        self.lines = self.text.splitlines()

    def line_of_key(self, key, indent=None):
        pat = re.compile(r'^\s*"%s"\s*:\s*\{' % re.escape(str(key)))
        for i, ln in enumerate(self.lines, 1):
            if pat.match(ln):
                return i
        raise KeyError('在 %s 里找不到 key %s' % (os.path.basename(self.path), key))

    def quote(self, lineno, maxlen=110):
        return self.lines[lineno - 1].strip()[:maxlen]


_LUA_CACHE = {}


def _lua_lines(name):
    if name not in _LUA_CACHE:
        with open(LUA[name], encoding='utf-8') as f:
            _LUA_CACHE[name] = f.read().splitlines()
    return _LUA_CACHE[name]


def lua_cite(name, pattern, nth=1, why='', maxlen=130):
    """按正则到 lua 里**现查**行号，并把那一行原样带出来当引证。

    为什么现查而不是写死行号：lua 反编译文本会随版本重新编号，
    写死的行号会静默指错（本项目已多次因此把「证据」指向无关行）。
    查不到就**抛错**——宁可 build 失败，也不要产出一条无据的规格。
    """
    rx = re.compile(pattern)
    lines = _lua_lines(name)
    seen = 0
    for i, ln in enumerate(lines, 1):
        if rx.search(ln):
            seen += 1
            if seen == nth:
                return {'file': LUA[name], 'line': i, 'why': why,
                        'quote': ln.strip()[:maxlen]}
    raise LookupError('lua 里找不到 %r（第 %d 次）于 %s' % (pattern, nth, name))


def jcite(lines, key, why, field=None):
    ln = lines.line_of_key(key)
    return {'file': lines.path, 'line': ln, 'why': why,
            'quote': lines.quote(ln), 'field': field}


# ════════════════════════════════════════════════════════════════════════
# 2. motion3.json 曲线解析（口径与 scripts/extract_motions.py 的写入端一致）
# ════════════════════════════════════════════════════════════════════════
def parse_pts(segs):
    """`Segments` → [(t, v)]。

    布局（写入端 `scripts/extract_motions.py:408-513` 逐字对应，且其自检 `:518-540`
    按同一口径重放）：
        [t0, v0, (0|2|3, t, v)*, (1, c1x, c1y, c2x, c2y, t, v)*]
    ⚠️ 第一对**没有** type 前缀（`:411-412` 只写 `[t, D]`）。
       早期误按 Cubism 官方口径（首段也带 type）解析 ⇒ 整体错位，
       读到的「末值」是别人的时间轴（本项目 §l2d_segtype_confusion 同族）。
    """
    if len(segs) < 2:
        return []
    pts = [(float(segs[0]), float(segs[1]))]
    i = 2
    while i < len(segs):
        typ = int(segs[i])
        if typ == 1:
            if i + 6 >= len(segs):
                break
            pts.append((float(segs[i + 5]), float(segs[i + 6])))
            i += 7
        else:
            if i + 2 >= len(segs):
                break
            pts.append((float(segs[i + 1]), float(segs[i + 2])))
            i += 3
    return pts


class Curves:
    """一个模型的全部动作组曲线：`group -> param -> {end, min, max, n}`。"""

    def __init__(self, model):
        self.model = model
        self.dir = os.path.join(L2D_DIR, model, 'motion')
        self.data = {}
        self.files = {}
        if not os.path.isdir(self.dir):
            raise SystemExit('模型没有 motion 目录：%s' % self.dir)
        for fn in os.listdir(self.dir):
            if not fn.endswith('.motion3.json'):
                continue
            g = fn[:-len('.motion3.json')]
            path = os.path.join(self.dir, fn)
            self.files[g] = path
            d = json.load(open(path, encoding='utf-8'))
            per = {}
            for c in d.get('Curves') or []:
                pid = c.get('Id')
                if not pid:
                    continue
                pts = parse_pts(c.get('Segments') or [])
                if not pts:
                    continue
                vs = [v for _t, v in pts]
                per[pid] = {'end': vs[-1], 'min': min(vs), 'max': max(vs), 'n': len(pts)}
            self.data[g] = per

    def groups(self):
        return sorted(self.data)

    def idle_groups(self):
        """待机组：文件名形如 `idle` / `idle2…`。

        这是**数据事实**（导出目录里的文件名），不是页面里的 `idleSet` —— 两者
        应当一致，`eval` 侧会用它跟页面报出的待机组**对账**。
        """
        return [g for g in self.groups() if re.fullmatch(r'idle\d*', g)]

    def stat(self, group, param):
        return self.data.get(group, {}).get(param)

    def confounder(self, param, groups):
        """在一组动作里，该参数被曲线驱动到的**值域并集**。

        返回 (range, driving_groups)。range 为 None 表示这组动作都不驱动它
        ⇒ 该组播放期间「观测到的值只可能来自 pin」⇒ 断言有区分力。
        """
        lo = hi = None
        drv = []
        for g in groups:
            s = self.stat(g, param)
            if not s:
                continue
            drv.append(g)
            lo = s['min'] if lo is None else min(lo, s['min'])
            hi = s['max'] if hi is None else max(hi, s['max'])
        return ((lo, hi) if lo is not None else None), drv

    def profile(self, param, groups, expected, tol=0.02):
        """曲线能不能**自己**产出期望值 —— 决定一条断言是否可能被真源曲线顶替（假绿源）。

        三态（这是判「值观测有没有区分力」的唯一依据）：
          `none`   : 这一组动作都不驱动该参数 ⇒ 观测值只能来自 pin（最硬）
          `const`  : 驱动但**全程恒定** ⇒ 若恒定值 == 期望值，则该组里随时都能读到期望值；
                     若不等，则曲线永远产不出期望值 ⇒ 期望值出现只可能来自 pin
          `varies` : 组内取值随时间变化 ⇒ 期望值只要落在值域内，就**可能**在某个时刻被曲线
                     顶替（需要靠「动作前基线 ≠ 期望值」这条差分来排除）
        返回 {kind, range, const_value, explains}
        """
        rng, drv = self.confounder(param, groups)
        if rng is None:
            return {'kind': 'none', 'range': None, 'const_value': None,
                    'driving_groups': [], 'explains': False}
        const = abs(rng[1] - rng[0]) <= 1e-9
        if const:
            explains = abs(rng[0] - expected) <= tol
            return {'kind': 'const', 'range': list(rng), 'const_value': rng[0],
                    'driving_groups': drv, 'explains': explains}
        inside = (rng[0] - 1e-9) <= expected <= (rng[1] + 1e-9)
        return {'kind': 'varies', 'range': list(rng), 'const_value': None,
                'driving_groups': drv, 'explains': inside}

    def curve_sets(self, param):
        """真源里**哪些动作组驱动该参数**（直接解析 motion3，不读派生的 motion_curve_sets）。"""
        return sorted(g for g in self.groups() if param in self.data[g])


# ════════════════════════════════════════════════════════════════════════
# 3. 皮肤链路：gallery key → skin_id → ship_l2d 行清单（零猜测）
# ════════════════════════════════════════════════════════════════════════
def skin_chain(model, tpl, tpl_lines):
    # prefab field is the model directory name - the only stable key->skin link.
    #
    # S402 casefold fallback: 35 of 264 Live2D dirs have NO exact prefab match in
    # ship_skin_template.json. 9 of them are recoverable by casefolding (Roman-
    # numeral case variants: Z46_2 vs z46_2, lafeiii_3 vs lafeiIII_3, etc).
    # The remaining 26 genuinely have no template entry (config lag), and keep
    # raising SystemExit so they are counted as build failures, not silently skipped.
    exact = None
    folded = None
    ml = model.lower()
    for sid, v in tpl.items():
        if not isinstance(v, dict):
            continue
        pf = str(v.get('prefab') or '')
        if not pf:
            continue
        ids = v.get('ship_l2d_id')
        if not (isinstance(ids, list) and ids):
            continue
        if pf == model:
            exact = (sid, [str(x) for x in ids], v)
            break
        if folded is None and pf.lower() == ml:
            folded = (sid, [str(x) for x in ids], v)
    if exact:
        return exact
    if folded:
        return folded
    raise SystemExit('ship_skin_template has no prefab == %r (not even casefolded)' % model)


# ════════════════════════════════════════════════════════════════════════
# 4. 规格生成
# ════════════════════════════════════════════════════════════════════════
def clamp(v, rng, range_abs):
    """复刻 `live2ddrag.lua:907-925`（只取与本方案相关的两步：abs 与 range 钳）。"""
    if range_abs and isinstance(v, (int, float)):
        v = abs(v)
    lo, hi = float(rng[0]), float(rng[1])
    if v < lo:
        v = lo
    elif hi < v:
        v = hi
    return v


def as_list(x):
    if x is None:
        return []
    return list(x) if isinstance(x, list) else [x]


def build(model, verbose=True):
    tpl = load(SKIN_TPL)
    raw = load(SHIP_L2D)
    cvs = Curves(model)
    idle = cvs.idle_groups()
    if not idle:
        raise SystemExit('模型 %s 没有 idle* 动作组，无法定义「待机态」混淆基线' % model)

    sid, row_ids, skin_row = skin_chain(model, tpl, None)
    # ═══ 🔴 S550 按真源 `ship_skin_id` **二次过滤** row_ids ═══
    # ## 缺陷（S546/S549 实测）
    # ```
    # 84 条（3.4%）spec 的 model 与真源行实际归属不符：
    #   B-CMAP-003/006/009/012/015  spec_model='ankeleiqi_3'  实际='qiershazhi_2'
    #   B-ACTION-008..011           spec_model='aersasi_2'     实际='kewei_4'
    #
    # 机械根因：row 19903222 的真源 `ship_skin_id` = **199041**（qiershazhi_2）
    #   但模板里**只有 ankelejqi_3（sid=199032）的 ship_l2d_id 含它**
    #   ⇒ **真源与模板的归属交叉**
    #   ⇒ 生成器只信模板 ⇒ 把该行写进 ankelejqi_3 的 spec
    #   ⇒ eval 去查 ankelejqi_3 的表 ⇒ 必然找不到 ⇒ FAIL（看起来像产品缺陷）
    #
    # 全库还有 **129 个 row 被 2+ 模型引用** ⇒ 这类交叉是系统性的
    # ```
    # ## 修法
    # ```
    # 只保留「真源说它属于本模型 sid」的行；
    # ⚠️ 必须**报出被过滤数量**（静默丢弃无法察觉）
    # ```
    _dropped = []
    if sid:
        _keep = []
        for _rid in row_ids:
            _r = raw.get(_rid) or {}
            _rsid = _r.get('ship_skin_id')
            if _rsid is None or str(_rsid) == str(sid):
                _keep.append(_rid)
            else:
                _dropped.append((_rid, str(_rsid)))
        if _dropped:
            print('  [S550] %s: 过滤掉 %d 个归属交叉的行（保留 %d）: %s'
                  % (model, len(_dropped), len(_keep), _dropped[:4]))
        row_ids = _keep

    # ── 证据锚点（全部现查）────────────────────────────────────────────
    E = {
        'type_click': lua_cite('painting', r'DRAG_CLICK_ACTION = 2', why='type=2 ⇔ DRAG_CLICK_ACTION（点击判定区）'),
        'type_listener': lua_cite('painting', r'DRAG_LISTENER_EVENT = 7', why='type=7 ⇔ DRAG_LISTENER_EVENT（监听事件）'),
        'ch_play': lua_cite('painting', r'ON_ACTION_PLAY = 1', why='事件通道 1 = 动作播放'),
        'ch_click': lua_cite('painting', r'ON_ACTION_DRAG_CLICK = 2', why='事件通道 2 = 点击区名'),
        'mode_default': lua_cite('drag', r'slot0\.mode = slot1\.mode and slot1\.mode ~= 0', why='mode 缺省为 1'),
        'circle_a': lua_cite('drag', r'if \(slot0\.actionTrigger\.circle ~= nil and true or false\) and slot7 and slot7 == slot0\.parameterTargetValue then',
                             nth=1, why='circle: 目标值==当前值 ⇒ 改回 start_value（**toggle 语义**）'),
        'circle_b': lua_cite('drag', r'if \(slot0\.actionTrigger\.circle ~= nil and true or false\) and slot7 and slot7 == slot0\.parameterTargetValue then',
                             nth=2, why='同一 toggle 语义的无 action 分支'),
        'set_target': lua_cite('drag', r'slot0\.setTargetValue = function', why='setTargetValue 定义（写目标值）'),
        'apply_target': lua_cite('drag', r'^\s*if slot7 then$', why='事件应用：target 非空 ⇒ setTargetValue（+target_focus 时瞬时 setParameterValue）'),
        'listener_change': lua_cite('drag', r'if slot0\.listenerChange and #slot0\.listenerChange > 0', why='listener_data.change 的应用入口'),
        'listen_apply': lua_cite('drag', r'if table\.contains\(slot15\[2\], slot10\) then',
                                  why='三元组第 2 位是「触发名清单」，与 getChangeCheckName 给出的键做 table.contains'),
        'change_rel': lua_cite('drag', r'slot20 = slot0\.parameterTargetValue \+ slot18',
                               why='**相对**：新目标 = 当前目标 + 三元组第 3 位'),
        'change_abs': lua_cite('drag', r'^\s*slot20 = slot18$',
                               why='**绝对**：新目标 = 三元组第 3 位'),
        'revert_arm': lua_cite('drag', r'slot0\.parameterToStart = slot0\.revert / 1000',
                              why='只有 `revert > 0` 才会安排「回弹到 start_value」'),
        'revert_reset': lua_cite('drag', r'if not slot0\._active and slot0\.parameterToStart then',
                                 why='回弹只在 `parameterToStart` 存在时发生 ⇒ revert=-1 的行**永不回弹**'),
        'check_name': lua_cite('drag', r'slot0\.getChangeCheckName = function', why='按事件通道决定「拿什么名字去匹配 change[2]」'),
        'fix_range': lua_cite('drag', r'slot0\.fixParameterTargetValue = function', why='目标值经 range/range_abs 钳制后才写入'),
        'fillter': lua_cite('drag', r'slot0\.fillterAction = function', why='action 可为数组，随机取一格'),
    }

    tpl_lines = Lines(SKIN_TPL)
    raw_lines = Lines(SHIP_L2D)
    e_skin_prefab = jcite(tpl_lines, sid, 'prefab 就是模型目录名')
    e_skin_ids = jcite(tpl_lines, sid, 'ship_l2d_id 是该皮肤**精确的**行清单')

    specs = []
    n = [0]

    def nid(tag):
        n[0] += 1
        return 'B-%s-%03d' % (tag, n[0])

    # ── ① circle 型开关 ───────────────────────────────────────────────
    for rid in row_ids:
        r = raw.get(rid)
        if not r:
            continue
        at = r.get('action_trigger')
        if not isinstance(at, dict):
            continue
        if int(at.get('type') or 0) != 2:
            continue
        if not at.get('circle'):
            continue
        param = r.get('parameter')
        if not param or param == 'empty':
            continue
        start = float(r.get('start_value') or 0)
        target = float(at.get('target') or 0)
        rng = r.get('range') or [0, 0]
        ra = int(r.get('range_abs') or 0) == 1
        exp_on = clamp(target, rng, ra)
        exp_off = clamp(start, rng, ra)
        prof_on = cvs.profile(param, idle, exp_on)
        prof_off = cvs.profile(param, idle, exp_off)
        e_row = jcite(raw_lines, rid, 'action_trigger={circle:true,target:%s,type:2}' % at.get('target'))
        common_truth = [e_row, E['type_click'], E['circle_a'], E['apply_target'], E['set_target'], E['fix_range'],
                        e_skin_prefab, e_skin_ids]
        base = dict(
            kind_label='circle 型开关（type=2 + circle）',
            model=model, skin_id=sid, source_row_id=int(rid),
            decidable_rule=DECIDABLE_RULE,
            input={'click_area': r.get('draw_able_name'), 'param': param,
                   'range': rng, 'start_value': start, 'target': target,
                   'mode': int(r.get('mode') or 1), 'smooth_ms': r.get('smooth'),
                   'precondition': 'currentGroup ∈ idle*（待机态；产品在动作播放中会丢点击）'},
            truth=common_truth,
            note_smooth=('smooth=%sms ⇒ toggle 是**平滑推进**而非瞬变，读值前必须等过它'
                         % r.get('smooth')),
        )
        if exp_on != exp_off:
            specs.append(dict(base, id=nid('CIRCLE-ON'), type='circle_toggle', direction='on',
                              expect={'param': param, 'value': exp_on, 'tolerance': 0.02},
                              confounder=dict(prof_on, idle_groups=idle,
                                              note='点一下 ⇒ %s 必须变成 target=%s（真源 toggle：不等才改）'
                                                   % (param, exp_on))))
            specs.append(dict(base, id=nid('CIRCLE-OFF'), type='circle_toggle', direction='off',
                              expect={'param': param, 'value': exp_off, 'tolerance': 0.02},
                              confounder=dict(prof_off, idle_groups=idle,
                                              note='再点一下 ⇒ %s 必须回到 start_value=%s'
                                                   % (param, exp_off))))
        else:
            specs.append(dict(base, id=nid('CIRCLE-SAME'), type='circle_toggle', direction='on',
                              expect={'param': param, 'value': exp_on, 'tolerance': 0.02},
                              confounder=dict(prof_on, idle_groups=idle, explains=True,
                                              note_extra='target == start_value ⇒ 点击前后不可区分'),
                              undecidable_by_construction=True))
        # ①b 区名 → 参数名 的**映射**（结构类断言，与①的数值断言语义不同、可以单独判红）
        # 真源：`draw_able_name` 是点击命中的区，`parameter` 是它驱动的参数；两者**不一定同名**
        # （全库 circle 类 252 条里 67 条不同名）。产品把这条映射建成 STOGS 的
        # `{trigger:<区名小写>, id:<参数名>}`，所以「点了 A 却切了 B」这类缺陷只能靠本类规格抓。
        specs.append(dict(
            id=nid('CMAP'), type='costume_map',
            kind_label='circle 区名→参数名 映射',
            model=model, skin_id=sid, source_row_id=int(rid),
            decidable_rule=DECIDABLE_RULE,
            input={'click_area': r.get('draw_able_name'), 'param': param,
                   'precondition': '无（只读结构）'},
            expect={'trigger': str(r.get('draw_able_name') or '').lower(), 'id': param},
            truth=[e_row, E['type_click'], e_skin_ids],
            confounder={'kind': 'none', 'explains': False,
                        'note': '结构断言：不加区分力分析（不涉及数值曲线）'},
        ))

    # ── ② 动作触发（点判定区 ⇒ 播指定动作组）────────────────────────
    for rid in row_ids:
        r = raw.get(rid)
        if not r:
            continue
        at = r.get('action_trigger')
        if not isinstance(at, dict):
            continue
        if int(at.get('type') or 0) != 2:
            continue
        if at.get('circle'):
            continue
        acts = as_list(at.get('action'))
        if not acts:
            continue
        area = r.get('draw_able_name')
        if not area:
            continue
        # 真源：action 若是数组 ⇒ `fillterAction` 随机取一格 ⇒ 期望是**集合**，不是单值
        ok_groups = [a for a in acts if a in cvs.data]
        missing = [a for a in acts if a not in cvs.data]
        e_row = jcite(raw_lines, rid, 'action_trigger={action:%s,type:2}' % json.dumps(at.get('action'), ensure_ascii=False))
        truth = [e_row, E['type_click'], E['fillter'], e_skin_ids]
        if len(acts) > 1:
            truth.append(E['fillter'])
        specs.append(dict(
            id=nid('ACTION'), type='action_trigger',
            kind_label='动作触发（type=2 + action）',
            model=model, skin_id=sid, source_row_id=int(rid),
            decidable_rule=DECIDABLE_RULE,
            input={'click_area': area, 'action_raw': at.get('action'),
                   'action_list_len': len(acts),
                   'down': at.get('down'), 'focus': at.get('focus'),
                   'precondition': 'currentGroup ∈ idle*'},
            expect={'currentGroup_in': ok_groups,
                    'currentGroup_any_of': len(acts) > 1},
            truth=truth,
            confounder={'groups': idle,
                        'kind': 'none',
                        'explains': any(g in idle for g in ok_groups),
                        'note': ('待机组 = %s，期望组 %s 与待机组不相交 ⇒ '
                                 '组名变成它只能来自本次触发'
                                 % (idle, ok_groups))},
            notes=('真源 action 缺失 motion3 文件：%s（导出缺口）' % missing) if missing else None,
        ))

    # ── ③ state_sets（listener_data.change）──────────────────────────
    for rid in row_ids:
        r = raw.get(rid)
        if not r:
            continue
        ld = r.get('listener_data')
        if not isinstance(ld, dict):
            continue
        changes = ld.get('change')
        if not isinstance(changes, list) or not changes:
            continue
        ch_type = int(ld.get('type') or 0)
        param = r.get('parameter') or ''
        e_row = jcite(raw_lines, rid, 'listener_data=%s' % json.dumps(ld, ensure_ascii=False)[:110])
        # ═══ 关键读法（2026-11-06 用 2505 行全库分布 + lua 双分支证死）═══
        # `listener_data.type` = 本行**订阅的事件通道**（全库分布 {3:7, 1:42, 2:11}）；
        # 三元组 `[op, [名字...], 值]` 的第 1 位是**写入方式**，全库只有 {1:35, 2:71} 两个值，
        # 与事件通道号（1/2/3）不是同一维度：
        #   op=1 ⇒ 相对：新目标 = parameterTargetValue + 值（`live2ddrag.lua:147-148`）
        #   op=2 ⇒ 绝对：新目标 = 值（`:149-150`）
        # 数据侧的旁证（否则光看 lua 认不出哪个数字是哪个）：
        #   · op=1 出现 `['touch_idle14'], -10` on range [0,10] —— 绝对值 -10 越界到 0 毫无意义，
        #     而「向下减 10」正好是清零；又出现 `..., 2]` / `..., 1]` 这种**步进**语义；
        #   · op=2 全是「清回 0」或直接落在档位上，且出现 `[2, [1], 0]` —— 名字是**整数 idle 号**，
        #     只可能来自 CHANGE_IDLE 通道（`getChangeCheckName` 该分支返回 `slot2.idle`）。
        # ⇒ 结论：op 1=相对、2=绝对；通道取 `ld.type`，不用三元组第 1 位。
        # ⚠️ 被测前端的注释把三元组第 1 位当成事件通道（原话「取值域是事件通道号」），
        #    那是个误读 —— 它之所以还能跑通，是因为一次喂了 2/1/3 三个通道，
        #    行的 `ld.type` 总会被其中一个命中。但**相对/绝对这一层它没有实现**（见交付说明）。
        CH_LABEL = {1: '动作播放（PLAY，按**动作名**匹配）',
                    2: '点击区名（DRAG_CLICK，按 draw_able_name 匹配）',
                    3: 'idle 切换（CHANGE_IDLE，按 idle 序号匹配）'}
        ch_label = CH_LABEL.get(ch_type, '通道 %d' % ch_type)
        for k, tri in enumerate(changes):
            if not isinstance(tri, list) or len(tri) < 3:
                continue
            op, names, val = int(tri[0] or 0), as_list(tri[1]), tri[2]
            op_kind = {1: 'relative', 2: 'absolute'}.get(op)
            # 只有通道 1（PLAY）的触发名是动作组名；通道 3 的名字是整数 idle 号；
            # 通道 2 的名字是区名（不是动作组）⇒ v1 不做，显式标注外。
            if ch_type == 1:
                groups = [a for a in names if isinstance(a, str) and a in cvs.data]
            elif ch_type == 3:
                groups = ['idle%s' % ('' if n == 0 else n) for n in names
                          if isinstance(n, int) and ('idle%s' % ('' if n == 0 else n)) in cvs.data]
            else:
                groups = []
            if not groups:
                if ch_type == 2:
                    specs.append(dict(
                        id=nid('ZONE'), type='state_set_by_zone',
                        kind_label='state_sets（通道 2：点击区名写参）',
                        model=model, skin_id=sid, source_row_id=int(rid),
                        decidable_rule=DECIDABLE_RULE,
                        input={'listener_data': ld, 'zone_names': names, 'op': op, 'op_kind': op_kind,
                               'channel_label': ch_label, 'param': param or None},
                        expect={'param': param or None, 'op_kind': op_kind, 'value': val},
                        truth=[e_row, E['listen_apply'], E['check_name'],
                               E['change_rel'] if op_kind == 'relative' else E['change_abs']],
                        confounder={'kind': 'none', 'explains': False},
                        unsupported_reason=('v1 不覆盖「点击区名」通道：触发键是 draw_able_name，'
                                            '不是动作组名，产品入口 `__l2FireTrigger` 只吃动作区；'
                                            '需要几何点击路径，留待第二版'),
                    ))
                continue
            # ═══ 🔴 S554 只在「能观测到差异」时才生成 relative 规格 ═══
            # ## 缺陷（S552/S553 实测）
            # ```
            # 每行 `listener_data.change` 的**每个**条目都生成一条规格
            # ⇒ 同一行既有 +d 也有 -d 时产生两条
            # ⇒ 其中 -d 在 baseline=下界时 clamp 回原值 ⇒ **必然 FAIL**
            #   B-STATESET-028 beilaosenlin_2/dxbz4: 真源 [[+1],[-1]]，生成器挑了 -1
            #      ⇒ clamp(0+(-1),[0,1])=0 ≠ 期望 1 ⇒ FAIL（同行的 +1 会 PASS）
            #   B-STATESET-034 ankelejqi_4: 真源只有 [[-10]] ⇒ baseline=0 下天然无差异
            # ```
            # ## 判据
            # ```
            # relative 且 range_abs 时：eff = clamp(start + delta)
            #   若 eff == clamp(start) ⇒ **该条目在起点无法产生差异** ⇒ 跳过
            # ⇒ 不是掩盖 FAIL：真源语义是"相对"，clamp 让该条目在起点无差异，
            #   生成必然 FAIL 的规格本身是错的
            # ⇒ **但必须报出跳过数量**
            # ```
            # ═══ 🔴 S556 撤掉 S554 的「跳过」—— 按触发组**逐条生成** ═══
            # ## S554 错在哪（审核纠正，我核实成立）
            # ```
            # S554 以为 `change` 多项是"同一触发的候选池"，于是加了
            #   `if clamp(start+d)==start: continue`（跳过无差异的）
            # ⇒ 但 live2ddrag.lua L138-171 的循环语义是：
            #     for each change 项: if table.contains(该项触发组, 当前事件名) then 写入
            #   ⇒ **每一项 = 一个不同的触发组**，不是候选池
            # ⇒ 跳过 = **漏生成该触发组的规格**
            # ```
            # ## 正确形态
            # ```
            # · clamp(start+d) != start ⇒ 断言「值变成 clamp(start+d)」
            # · clamp(start+d) == start ⇒ 断言「值**保持不变**」（仍可 FAIL：
            #   若产品错误地改了这个值，这条就红）
            # ⇒ 只有**整行 change 为空**时才不生成
            # ```
            _s556_same = False
            if op_kind == 'relative' and int(r.get('range_abs') or 0) == 1:
                _rng0 = r.get('range') or [0, 0]
                _sv0 = r.get('start_value')
                if isinstance(_sv0, (int, float)) and isinstance(val, (int, float)):
                    _base = clamp(float(_sv0), _rng0, True)
                    _eff = clamp(float(_sv0) + float(val), _rng0, True)
                    _s556_same = (abs(_eff - _base) < 1e-9)
            exp = clamp(float(val), r.get('range') or [0, 0], int(r.get('range_abs') or 0) == 1)
            if not param:
                # 真源：`setTargetValue` 写给**本行自己的 parameterName**；为空 ⇒ 无处可写。
                # ⇒ 规格 = 「不许凭空造出一个叫 <action> 的参数写进去」（§290/§292 的真实事故：
                #    `for…in` 把 `state_sets` 的**键**（动作名）当成参数名塞进了 pins，
                #    于是 `paramExec.put('touch_idle11', 7)` 去写一个 moc3 里不存在的参数）
                specs.append(dict(
                    id=nid('NOPARAM'), type='no_param_write',
                    kind_label='无参数行不许被写成「动作名参数」',
                    model=model, skin_id=sid, source_row_id=int(rid),
                    decidable_rule=DECIDABLE_RULE,
                    input={'listener_data': ld, 'trigger_group': groups[0], 'channel_label': ch_label,
                           'precondition': 'currentGroup ∈ idle*'},
                    expect={'must_not_appear_in_exec_dump': names,
                            'must_not_be_core_param': names},
                    truth=[e_row, E['set_target'], E['check_name'], E['type_listener']],
                    confounder={'groups': groups, 'kind': 'none', 'explains': False,
                                'note': '无参数行 ⇒ 真源不产生任何写入；本条判「多写」（任何动作名出现在写者表里即 FAIL）'},
                ))
                continue
            rng = r.get('range') or [0, 0]
            ra = int(r.get('range_abs') or 0) == 1
            if op_kind == 'relative':
                # 期望值 = clamp(基线 + 增量)：**基线只能在 eval 现场观测**，
                # 所以这里存公式而不是常量。这不是"偷懒"，而是真源语义就是相对的
                # （`live2ddrag.lua:147-148` 读的是 `parameterTargetValue`）。
                expect = {'param': param, 'op_kind': 'relative', 'delta': float(val),
                          'tolerance': 0.02, 'range': rng, 'range_abs': ra,
                          'formula': 'clamp(baseline + delta)',
                          # S556 无差异的触发组 ⇒ 断言「值保持不变」（仍可 FAIL）
                          'expect_same': bool(_s556_same),
                          'observe_after': '动作播完并回落待机之后'}
                exp_for_conf = None       # 依赖基线 ⇒ 静态无法判断曲线能否产出
            else:
                exp = clamp(float(val), rng, ra)
                expect = {'param': param, 'op_kind': 'absolute', 'value': exp,
                          'tolerance': 0.02, 'observe_after': '动作播完并回落待机之后'}
                exp_for_conf = exp
            prof_play = cvs.profile(param, groups, exp_for_conf if exp_for_conf is not None else float(val))
            prof_idle = cvs.profile(param, idle, exp_for_conf if exp_for_conf is not None else float(val))
            if op_kind == 'relative':
                prof_idle = dict(prof_idle, explains=True,
                                 note_extra='相对写入 ⇒ 期望值随基线变化，静态无法断言曲线能否顶替')
            note = '观测点在动作播完、回落待机之后 ⇒ 混淆基线 = 待机组'
            if prof_idle['kind'] == 'none':
                note += '；待机组不驱动该参数 ⇒ 观测值只能来自 pin（最硬）'
            elif prof_idle['kind'] == 'const' and not prof_idle['explains']:
                note += ('；待机组恒定驱动到 %s ≠ 期望 %s ⇒ 期望值出现只可能来自 pin'
                         % (prof_idle['const_value'], exp_for_conf))
            elif prof_idle['kind'] == 'const' and prof_idle['explains']:
                note += ('；待机组恒定驱动到 %s == 期望 ⇒ 靠差分（动作前基线必须 ≠ 期望）'
                         % (prof_idle['const_value'],))
            else:
                note += ('；待机组把该参数驱动到 %s，期望 %s 落在其中'
                         % (prof_idle['range'], exp_for_conf)
                         + (' ⇒ 靠差分判定' if prof_idle['explains'] else ' ⇒ 曲线产不出期望值'))
            specs.append(dict(
                id=nid('STATESET'), type='state_set',
                kind_label='state_sets（listener_data.change 写参）',
                model=model, skin_id=sid, source_row_id=int(rid),
                decidable_rule=DECIDABLE_RULE,
                input={'trigger_group': groups[0], 'trigger_groups': groups,
                       'channel': ch_type, 'channel_label': ch_label,
                       'op': op, 'op_kind': op_kind,
                       'param': param, 'range': rng, 'mode': int(r.get('mode') or 1),
                       'smooth_ms': r.get('smooth'), 'revert': r.get('revert'),
                       'triple': tri,
                       'precondition': 'currentGroup ∈ idle*（产品要求：动作播放期间 pin 让路）'},
                expect=expect,
                truth=[e_row, E['listen_apply'], E['check_name'], E['set_target'], E['fix_range'],
                       E['change_rel'] if op_kind == 'relative' else E['change_abs'],
                       E['revert_arm'], E['revert_reset'],
                       {'file': cvs.files.get(groups[0]), 'line': 0,
                        'why': '触发组的曲线（**播放期间**由它驱动该参数，所以只能在回落之后才判）',
                        'quote': 'curve(%s).%s range = %s' % (groups[0], param, prof_play['range'])}],
                note_persist=('本行 revert=%s ⇒ '%r.get('revert')) +
                             ('**永不回弹** ⇒ 写进去的值必须保持到下一次 state_sets 明确擦除'
                              if (r.get('revert') or 0) <= 0 else
                              'revert>0 ⇒ 会回弹到 start_value（本条期望值应等于回弹终值）'),
                confounder=dict(prof_idle, idle_groups=idle,
                                during_play=prof_play, note=note),
            ))

    # ── 4. 每条规格的证据完整性（行号可复核率）─────────────────────────
    for s in specs:
        cites = s.get('truth') or []
        s['truth_lines'] = len([c for c in cites if c.get('line')])
        s['truth_complete'] = all(c.get('file') for c in cites) and s['truth_lines'] >= 2

    return dict(
        model=model, skin_id=sid, skin_name=skin_row.get('name'),
        row_ids=row_ids, specs=specs, curves=cvs, idle=idle, evidence=E,
        tpl_lines=tpl_lines, raw_lines=raw_lines,
    )


# ════════════════════════════════════════════════════════════════════════
# 5. 交叉核对（派生文件 vs 真源）—— 这一步抓的是**管线漂移**，不是前端
# ════════════════════════════════════════════════════════════════════════
def crosscheck(built):
    model, out = built['model'], []
    # ① ship_l2d_map 的行清单是否 == 配置表给的 ship_l2d_id
    try:
        mp = load(MAP_JSON)
    except Exception as e:  # noqa: BLE001
        out.append(('map.load', 'WARN', 'ship_l2d_map.json 读不到：%s' % e))
    rows = mp.get(model)
    if rows is None:
        out.append(('map.model', 'WARN', 'ship_l2d_map.json 里没有 %s' % model))
    else:
        got = [str(r.get('id')) for r in rows if r.get('id') is not None]
        want = built['row_ids']
        miss = [x for x in want if x not in got]
        extra = [x for x in got if x not in want]
        out.append(('map.rows', 'OK' if not (miss or extra) else 'FAIL',
                    '配置表 %d 行 / map %d 行；缺 %s / 多 %s' % (len(want), len(got), miss[:6], extra[:6])))
    # ② motion_curve_sets 与直接解析 motion3 的驱动集合是否一致
    try:
        cs = load(CURVE_SETS).get(model) or {}
        bad = 0
        for g, per in list(built['curves'].data.items())[:12]:
            mine = set(per)
            theirs = set(cs.get(g) or [])
            if mine != theirs:
                bad += 1
        out.append(('curve_sets.drift', 'OK' if bad == 0 else 'WARN',
                    '抽查 12 组，驱动集合不一致 %d 组' % bad))
    except Exception as e:  # noqa: BLE001
        out.append(('curve_sets', 'WARN', 'motion_curve_sets.json 读不到：%s' % e))
    # ③ 真源引用的动作组是否都有 motion3 文件
    missing_g = sorted({g for s in built['specs'] for g in (
        [s['input'].get('trigger_group')] if s['input'].get('trigger_group') else [])} - set(built['curves'].data))
    out.append(('motion.exists', 'OK' if not missing_g else 'WARN', '缺 motion3：%s' % (missing_g or '无')))
    return out


def summarize(built, checks):
    S = built['specs']
    by = {}
    for s in S:
        by[s['type']] = by.get(s['type'], 0) + 1
    # 「曲线能不能自己产出期望值」是**静态**的一面；能不能判还要靠 eval 的基线差分。
    explains = [s for s in S if (s.get('confounder') or {}).get('explains')]
    clean = [s for s in S if not (s.get('confounder') or {}).get('explains')]
    kinds = {}
    for s in S:
        k = (s.get('confounder') or {}).get('kind', '?')
        kinds[k] = kinds.get(k, 0) + 1
    return {
        'total': len(S),
        'by_type': by,
        'curve_kind': kinds,
        'curve_cannot_explain': len(clean),
        'curve_can_explain': len(explains),
        'curve_can_explain_ids': [s['id'] for s in explains],
        'truth_complete': sum(1 for s in S if s['truth_complete']),
        'truth_line_cites': sum(s['truth_lines'] for s in S),
        'checks': [{'id': a, 'status': b, 'detail': c} for a, b, c in checks],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--all', action='store_true', help='全库统计（不写盘）')
    ap.add_argument('--dump-multi', type=int, default=0,
                    help='S401 dump N models merged into --out (cross-model spec)')
    ap.add_argument('--out', default=OUT_JSON)
    a = ap.parse_args()

    selfcheck_no_frontend()

    if a.all:
        tpl = load(SKIN_TPL)
        models = sorted({str(v.get('prefab')) for v in tpl.values()
                         if isinstance(v, dict) and v.get('prefab')
                         and os.path.isdir(os.path.join(L2D_DIR, str(v.get('prefab'))))})
        print('全库模型 %d 个' % len(models))
        tot = {}
        fail = []
        for m in models:
            try:
                b = build(m, verbose=False)
                for s in b['specs']:
                    tot[s['type']] = tot.get(s['type'], 0) + 1
            except (Exception, SystemExit) as e:  # noqa: BLE001
                fail.append((m, str(e)[:90] or e.__class__.__name__))
        print('规格总数按类型：%s' % json.dumps(tot, ensure_ascii=False))
        # S403 separate ENV GAP (no upstream truth) from real build bugs.
        # Evidence: the failing models all have ship_l2d_id == '' in
        # ship_skin_template.json and rows == None in ship_l2d_map.json,
        # i.e. the game config simply leaves that field blank for them.
        env_gap = [x for x in fail if 'ship_skin_template has no prefab' in x[1]]
        real_bug = [x for x in fail if 'ship_skin_template has no prefab' not in x[1]]
        print('环境缺口（真源 ship_l2d_id 为空）: %d 个' % len(env_gap))
        print('真构建失败: %d 个 %s' % (len(real_bug), real_bug[:6]))
        return 0 if not real_bug else 1

    t0 = time.time()
    built = build(a.model)
    checks = crosscheck(built)
    summ = summarize(built, checks)

    doc = {
        '_doc': [
            '本文件由 scripts/diag/build_behavior_spec.py 从**真源**生成，不要手改。',
            '判据来源：inputs/azdata/*.json（游戏配置表）+ Output/Live2D/**/motion3.json（曲线真值）+ 反编译 lua（语义）。',
            '**不含任何来自被测前端的信息**（build 脚本有运行时自查）。',
            'confounder.decisive=false ⇒ 该条的期望值落在「同时驱动该参数的曲线值域」内 ⇒ 值观测无区分力，eval 必须判 CONFOUNDED 而非 PASS。',
        ],
        'meta': {
            'model': built['model'],
            'skin_id': built['skin_id'],
            'skin_name': built['skin_name'],
            'generated_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
            'idle_groups': built['idle'],
            'n_groups': len(built['curves'].data),
            'row_count': len(built['row_ids']),
        },
        'summary': summ,
        'evidence_anchors': built['evidence'],
        'specs': built['specs'],
    }
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)

    print('模型 %s（skin %s %s）' % (built['model'], built['skin_id'], built['skin_name']))
    print('配置行 %d / 动作组 %d / 待机组 %s' % (len(built['row_ids']), len(built['curves'].data), built['idle']))
    print('规格 %d 条：%s' % (summ['total'], json.dumps(summ['by_type'], ensure_ascii=False)))
    print('  曲线形态 %s' % json.dumps(summ['curve_kind'], ensure_ascii=False))
    print('  曲线**产不出**期望值（静态即有区分力）%d / 曲线也能产出（需靠基线差分）%d'
          % (summ['curve_cannot_explain'], summ['curve_can_explain']))
    if summ['curve_can_explain_ids']:
        print('    ↳ 需差分项：%s' % ', '.join(summ['curve_can_explain_ids'][:20]))
    print('  真源引证行号合计 %d，每条 ≥2 处行号的比例 %d/%d'
          % (summ['truth_line_cites'], summ['truth_complete'], summ['total']))
    for c in summ['checks']:
        print('  [%s] %-18s %s' % (c['status'], c['id'], c['detail']))
    print('→ %s（%.1fs）' % (a.out, time.time() - t0))
    return 0


if __name__ == '__main__':
    sys.exit(main())