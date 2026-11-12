"""用**真源规格表**判前端：跑 `docs/spec/behavior_spec.json`，输出通过率 + 缺口清单。

## 与以往所有验收脚本的根本区别

以前的验收：**我写探针，探针与实现共享同一个错误理解** ⇒ 修错方向时一起错 ⇒ 报「通过」。
本脚本的期望值**全部来自 `build_behavior_spec.py` 从真源生成的那张表**，
且每条都带 `真源依据(文件:行号)` 与 `混淆分析(confounder)`。
本文件不产生任何期望值，只负责：**通过产品入口触发 → 观测 → 比对 → 归因**。

## 三条仪器纪律（缺一条，结论就可能是假的）

1. **只走产品入口**：
   `__l2play` / `__l2FireTrigger` / `__l2CostumeById` / `__l2StateData` / `__l2CoreRef` /
   `__l2ExecDump`。**绝不**直接 `mm.startMotion` —— 那会绕过页面自己的 `play()`
   （门控 / pin 装载 / 回落调度全在 `play()` 里）⇒ 只会得到假阴性。
2. **`__l2CostumeById(id)` 是 toggle，只收 1 个参数**（不是 setter）。
   要「设值」必须：读当前值 → 不等才 toggle → 复读确认。见 `set_pin()`。
3. **先过帧源闸**（`require_frames`）：headless 下浏览器会把出帧源降到 1 Hz 甚至停摆，
   此时任何逐帧判据读到的都是「冻住的最后一帧」⇒ 零差异看起来像缺陷、也像正常。
   闸不开就直接红，不带假读数往下跑。

## 四种判决（与规格表里的 `decidable_rule` 逐字对应）

| 判决 | 含义 | 计入通过率 |
|---|---|---|
| `PASS` | 观测值 == 期望值，且**动作前基线 ≠ 期望值**（差分成立） | ✅ 是 |
| `FAIL` | 观测值 ≠ 期望值（超容差） | ✅ 是（且是**真缺口**） |
| `CONFOUNDED` | 观测值 == 期望值，但基线本来就等于期望值 ⇒ 没有可判的差异，可能与缺陷共存 | ❌ 否 |
| `ERROR` | 前置条件没建立（比如设不进 pin、动作没起来）或页面抛错 | ❌ 否（单列） |

## 两个对照（缺一不可）

* **仪器自测** `selftest`：`__l2play('touch_idle1')` ⇒ `currentGroup` 必须变成 `touch_idle1`。
  这条**已知必过**（WF-16 基线）。它不过 ⇒ 是仪器坏了（CDP/帧源/入口名），
  此时后面任何判决都作废，脚本直接退出码 2，**不输出一个「通过率」**。
* **阴性对照** `negctl`：把真规格的期望值**故意改成与真源相反**（3 条，见 `NEGCTL_*`），
  必须全部判 `FAIL`。若有一条被判 `PASS` ⇒ 裁判没有区分力 ⇒ 退出码 3。
  其中 `negctl-action` 特意用「编号轮转」这个**人类最爱的舒适假设**
  （`TouchIdle9 → touch_idle9`），而真源是 `TouchIdle9 → touch_idle3`
  —— 它能判红，才说明判据真的来自真源，而不是来自我们的直觉。

用法：
    py -3 scripts/diag/eval_behavior_spec.py                    # 全量（默认 ougen_8，约 2–3 分钟）
    py -3 scripts/diag/eval_behavior_spec.py --types circle_toggle
    py -3 scripts/diag/eval_behavior_spec.py --limit 8 --state-wait quick
    py -3 scripts/diag/eval_behavior_spec.py --spec docs/spec/behavior_spec.json
"""
import argparse
import json
import os
import sys
import time

sys.stdout.reconfigure(encoding='utf-8')

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'scripts'))

DEFAULT_SPEC = os.path.join(ROOT, 'docs', 'spec', 'behavior_spec.json')
DEFAULT_URL = 'http://127.0.0.1:8778/gallery_v2/index.html?ship=ougen_8'
OUT_JSON = os.path.join(ROOT, 'docs', 'spec', 'behavior_eval.json')

TOL = 0.02

# ═══ S857 曲线性质表（零浏览器成本，启动时加载一次）═══
# ⚠️ 两张表结构不同（实测）：
#   motion_curve_sets.json  {模型: {动作组: [参数名...]}}
#   curve_nature.json       {note: ..., models: {模型: {动作组: {参数名: 'anim'|'const'}}}}
_CURVES = {}
_NATURE = {}
for _p, _key in ((os.path.join(ROOT, 'Output', 'gallery_v2', 'motion_curve_sets.json'), None),
                 (os.path.join(ROOT, 'Output', 'gallery_v2', 'curve_nature.json'), 'models')):
    try:
        if os.path.isfile(_p):
            _d = json.load(open(_p, encoding='utf-8'))
            _d = _d.get(_key) or {} if _key else _d
            if _key:
                _NATURE = _d
            else:
                _CURVES = _d
    except Exception:  # noqa: BLE001
        pass


# ════════════════════════════════════════════════════════════════════════
# 页内观测通道（全部只读出口；写法都为「不抛错，回 null」）
# ════════════════════════════════════════════════════════════════════════
JS_PARAM = (r"(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
            r"if(!c)return null;const v=+c.getParameterValueById('%s');"
            r"return isFinite(v)?v:null;}catch(e){return null}})()")
JS_PARAM_IDX = (r"(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
                r"if(!c)return -999;return c.getParameterIndex('%s');}catch(e){return -999}})()")
JS_GROUP = (r"(()=>{try{const s=window.__l2StateData&&window.__l2StateData();"
            r"return s?(String(s.actionName)||''):null;}catch(e){return null}})()")
JS_PLAY = r"(()=>{try{return window.__l2play? !!window.__l2play('%s') : 'NO_ENTRY';}catch(e){return 'EXC '+e}})()"
JS_FIRE = r"(()=>{try{return window.__l2FireTrigger? String(window.__l2FireTrigger('%s')) : 'NO_ENTRY';}catch(e){return 'EXC '+e}})()"
JS_COSTUME = r"(()=>{try{return window.__l2CostumeById? JSON.stringify(window.__l2CostumeById('%s')) : 'NO_ENTRY';}catch(e){return 'EXC '+e}})()"
JS_DUMP = r"(()=>{try{const d=window.__l2ExecDump&&window.__l2ExecDump();return d?Object.keys(d):null;}catch(e){return null}})()"
JS_IDLE_SET = r"(()=>{try{return window.__l2IdleSet?window.__l2IdleSet():null;}catch(e){return null}})()"
JS_STOGS = r"(()=>{try{return window.__stateTogglesInfo?window.__stateTogglesInfo():null;}catch(e){return null}})()"


class Obs:
    """把页内出口包成不会抛错的 Python 方法；每一步都留 `trace` 供事后复核。"""

    def __init__(self, page):
        self.p = page
        self.trace = []

    def ev(self, expr):
        try:
            return self.p.ev(expr)
        except Exception as e:  # noqa: BLE001
            return 'EVAL_EXC ' + str(e)[:120]

    def param(self, name):
        v = self.ev(JS_PARAM % name)
        return None if (v is None or isinstance(v, str)) else float(v)

    def param_index(self, name):
        v = self.ev(JS_PARAM_IDX % name)
        return v if isinstance(v, (int, float)) else -999

    def group(self):
        v = self.ev(JS_GROUP)
        return v if isinstance(v, str) else None

    def play(self, g):
        return self.ev(JS_PLAY % g)

    def fire(self, area):
        r = self.ev(JS_FIRE % area)
        if isinstance(r, str) and r not in ('NO_ENTRY',):
            try:
                return json.loads(r)
            except Exception:  # noqa: BLE001
                return {'raw': r}
        return {'raw': r}

    def costume(self, pid):
        r = self.ev(JS_COSTUME % pid)
        try:
            return json.loads(r)
        except Exception:  # noqa: BLE001
            return {'raw': r}

    def dump_keys(self):
        v = self.ev(JS_DUMP)
        return v if isinstance(v, list) else None

    def idle_set(self):
        v = self.ev(JS_IDLE_SET)
        return v if isinstance(v, list) else None

    def stogs(self):
        v = self.ev(JS_STOGS)
        return v if isinstance(v, list) else None


def wait_model(ob, budget=120.0):
    """等**模型**就绪，而不是等 `document.readyState`。

    实测：`readyState==='complete'` 时 `renderLive2D` 可能还没跑完 ⇒
    `window.__l2Ticker` 还不存在 ⇒ 帧源闸报 `src=none` ⇒ 整轮判据作废
    （本脚本首跑就是这么红的：仪器没起来被当成产品问题）。
    判据取四件同时成立：ticker 活、模型引用非空、真源行已载入（>0）、currentGroup 非空。
    """
    js = (r"(()=>{try{return JSON.stringify({t:!!(window.__l2Ticker&&window.__l2Ticker()),"
          r"m:!!(window.__l2ModelRef&&window.__l2ModelRef()),"
          r"r:(window.__l2Rows?window.__l2Rows().length:-1),"
          r"g:String((window.__l2StateData&&window.__l2StateData()||{}).actionName||'')});}"
          r"catch(e){return 'EXC '+e}})()")
    t0 = time.time()
    last = None
    while time.time() - t0 < budget:
        try:
            raw = ob.ev(js)
            st = json.loads(raw) if isinstance(raw, str) else None
        except Exception:  # noqa: BLE001
            st = None
        last = st
        if st and st.get('t') and st.get('m') and (st.get('r') or 0) > 0 and st.get('g'):
            return True, round(time.time() - t0, 1), st
        time.sleep(1.0)
    return False, round(time.time() - t0, 1), last


# ════════════════════════════════════════════════════════════════════════
# 等待原语（全部带超时，超时返回 False，绝不无限挂）
# ════════════════════════════════════════════════════════════════════════

def nav_to_model(ob, base_url, model, budget=90.0):
    """S409 navigate to the page that owns the spec's model.

    ## Why (verified failure)
    DEFAULT_URL hardcodes ?ship=ougen_8 while the multi-model spec file covers
    137 models. Without this, specs of other models run against ougen_8 and produce
    FALSE FAILs (observed: B-ACTION-003 expected touch_idle3 but saw touch_idle4 -
    on its own model adag~ the product is correct).
    """
    import time as _t
    target = base_url.split('?ship=')[0] + '?ship=' + str(model)

    # ═══ 🔴🔴 2026-11-12 S1081（审核第三十轮，两条真根因）═══
    # ## 根因 1：每条 spec 都整页重载（96.2% 多余）
    # ```
    # 2388 条 spec 只有 **90 个模型** ⇒ 2298 次多余 Page.navigate
    # 单模型资产 21–47 MB ⇒ 全量约 81.6 GB 重复流量
    # 叠加 Network.setCacheDisabled(True) ⇒ 连 moc3 都不缓存 ⇒ 4.53 s/条 ⇒ 3.0 小时
    # ```
    # ## 根因 2：`detach_frames` 只在 :1224 装一次，每条 nav 都销毁 JS 上下文
    # ```
    # 实测（.diag/_probe_pump.py）：
    #   detach 后 pump=true；Page.navigate 后 pump=**false**，动作 group 不再推进
    # ⇒ 从第 2 条起帧源泵就是死的（fps=43.5 只是启动读数）
    # ⇒ **这让此前 229 个 PASS 的可信度打折**（group 可能是 __l2play 同步写的）
    # ```
    # ## 修法
    # ```
    # ① 同模型短路：`_last_model == model` ⇒ 只 goto_idle，不 navigate
    # ② 真发生 navigate 时，**立即重装帧源泵**（否则后面所有读数都是冻住的）
    # ```
    _last = getattr(ob, '_nav_last_model', None)
    if _last == str(model):
        # 同模型：不重载，只回待机（省下 96.2% 的重载）
        try:
            goto_idle(ob, ob.idle_set() or [])
        except Exception:  # noqa: BLE001
            pass
        return target

    ob.p.cmd('Page.navigate', {'url': target})   # S409b Page exposes cmd(m,p), not send_cmd
    t0 = _t.time()
    while _t.time() - t0 < budget:
        _t.sleep(0.5)
        g = ob.ev("(()=>{try{var f=window.GALLERY;"
                  "return !!(f&&f.ships&&f.ships.length);"
                  "}catch(e){return false;}})()")
        if g is True:
            break
    wait_model(ob, budget=budget)
    # ★ 根因 2 的修：nav 销毁了 JS 上下文 ⇒ 必须重装帧源泵
    try:
        ob.p.detach_frames(fps=60)
        ob.p.require_frames(seconds=1.2)
    except Exception:  # noqa: BLE001
        pass
    try:
        ob._nav_last_model = str(model)
    except Exception:  # noqa: BLE001
        pass
    return target

def wait_until(fn, pred, timeout=3.0, poll=0.08):
    t0 = time.time()
    last = None
    while time.time() - t0 < timeout:
        last = fn()
        if pred(last):
            return True, last
        time.sleep(poll)
    return False, last


def is_idle_group(g, idle_set):
    if g is None:
        return False
    if idle_set and g in idle_set:
        return True
    return g.startswith('idle')


def goto_idle(ob, idle_set, timeout=20.0):
    """回待机态。**这样做不是为了「干净」** —— 真源 `startDrag` 里
    `if ignoreAction and l2dIsPlaying then return` ⇒ 动作播放中的点击会被丢弃，
    不先回待机就会把「产品按规则丢弃」误判成「点了没反应」。

    ═══ 🔴 2026-11-12 S1084：超时从 **4.0 → 20.0** ═══
    ## 依据（实测）
    ```
    `login.motion3.json` 的 `Meta.Duration = 16.0`（264/264 模型都有这个动作）
    页面只对 **idle 组** `setIsLoop(true)`（index.html:3717），login 不设 ⇒ 播完才回 idle
    实测：wuzang_3 的 login → **13.7s** 才回 idle；ougen_8 → 10.4s
    ⇒ 旧 4s 窗口必然超时 ⇒ 被判「进不了待机」⇒ ERROR
    ```
    ## 影响面（spec_f3+f4 合并）
    ```
    15 条 ERROR 里 6 条「进不了待机」+ 3 条「装扮表不可用」全是 wuzang_3
    且它连续 8 条 ERROR **触发熔断**，把全量从 1868 截断
    ```"""
    ob.play('idle')
    ok, g = wait_until(ob.group, lambda x: is_idle_group(x, idle_set), timeout)
    return ok, g


# ════════════════════════════════════════════════════════════════════════
# ① circle：**toggle 语义**的设值原语（本项目 §316 的踩坑点）
# ════════════════════════════════════════════════════════════════════════
def wait_stable(ob, pid, timeout=2.5, quiet=0.12, need=3):
    """等参数**停止变化**（连续 `need` 次读数相等且总时长 ≥ quiet·need），返回 (最后读数, 用时)。

    ⚠️ 为什么不能拿「收敛到期望值」当读取时机：那样在「期望值 == 当前值」的场景
    （阴性对照就是要这个形状）会**立刻返回**，读到的是 tween 还没起步的那一帧，
    于是「点了没反应」和「点了正在动」给出同一个读数 —— 判据自己制造假绿。
    本函数只看「稳了没有」，方向无关，因此两种场景都成立。
    """
    t0 = time.time()
    seq = []
    while time.time() - t0 < timeout:
        seq.append(ob.param(pid))
        if len(seq) >= need:
            tail = seq[-need:]
            if all(x is not None and abs(x - tail[-1]) <= TOL for x in tail) \
                    and (time.time() - t0) >= quiet * need:
                return tail[-1], round(time.time() - t0, 2)
        time.sleep(quiet)
    return (seq[-1] if seq else None), round(time.time() - t0, 2)


def settle(ob, pid, want, timeout=2.5, poll=0.06):
    """等参数**收敛**到 `want`（或超时），返回 (ok, 最后读数, 用时秒)。

    ⚠️ 为什么不能像别处那样 `sleep(smooth)` 了事：真源 `smooth` 只是**配置的平滑时长**，
    实际推进由 `CustomSmoothValue` 逐帧插值（`live2ddrag.lua:820-830`），
    在 40 fps 下实测 `smooth=100` 的 toggle 要 ~0.29 s 才到 1.0；
    只等 0.18 s 会读到 **0.27 / 0.75** 这种中间值 —— 那会被判成「开关没生效」的假红
    （本轮首跑就是这么红的，见 `.diag` 的 tween 采样：51ms→0.456、213ms→0.951、286ms→1.0）。
    ⇒ 判据必须是「收敛」，不是「等一个猜出来的毫秒数」。
    """
    t0 = time.time()
    last = None
    while time.time() - t0 < timeout:
        last = ob.param(pid)
        if last is not None and abs(last - want) <= TOL:
            return True, last, round(time.time() - t0, 2)
        time.sleep(poll)
    return False, last, round(time.time() - t0, 2)


def set_pin(ob, pid, want, smooth_ms=120, tries=2):
    """把 `pid` 设法变成 `want`（走产品入口 `__l2CostumeById`）。

    ⚠️ 它**不是 setter**：`__l2CostumeById(id)` 只接受 1 个参数，做的事是「翻转当前档」。
    真源（`live2ddrag.lua:437-439`）：`target == parameterTargetValue` 时才改回 `start_value`，
    否则写 `target` ⇒ 同一个入口，连按两次必然回到原档。
    所以设值只能是「读 → 不等才点 → **等收敛后复读**」。
    """
    steps = []
    for _ in range(tries):
        cur = ob.param(pid)
        steps.append({'read': cur})
        if cur is not None and abs(cur - want) <= TOL:
            return True, cur, steps
        r = ob.costume(pid)
        steps.append({'toggle': r})
        ok, val, secs = settle(ob, pid, want, timeout=max(1.2, float(smooth_ms) / 1000.0 * 6))
        steps.append({'after': val, 'settled_s': secs})
        if ok:
            return True, val, steps
    return False, ob.param(pid), steps


# ════════════════════════════════════════════════════════════════════════
# 判决（**逐字**实现规格表里的 decidable_rule）
# ════════════════════════════════════════════════════════════════════════
def verdict_num(exp, baseline, after, tol=TOL, conf=None):
    """数值类断言的判决。返回 (verdict, why, decisive)。"""
    if after is None:
        return 'ERROR', '读不到参数值（__l2CoreRef 为空或该参数不存在）', False
    if abs(after - exp) > tol:
        # ① 值错就是错 —— 与「有没有区分力」无关
        return 'FAIL', '观测 %.4f ≠ 期望 %.4f（容差 %.2f）' % (after, exp, tol), \
            (baseline is None or abs(baseline - exp) > tol)
    if baseline is None:
        return 'PASS', '观测 %.4f == 期望；基线读不到，差分不可判' % after, False
    if abs(baseline - exp) > tol:
        # ② 差分成立：同一条曲线期间值变了
        return 'PASS', '观测 %.4f == 期望，且基线 %.4f ≠ 期望 ⇒ 变化只能来自 pin' % (after, baseline), True
    # ③ 本来就等于期望值
    extra = ''
    if conf and conf.get('explains'):
        extra = '；且曲线自己也能产出该值（confounder.explains=true）⇒ 更不可能归因'
    return 'CONFOUNDED', ('观测 %.4f == 期望，但基线也等于期望 ⇒ 没有可判的差异' % after) + extra, False


def verdict_group(exp_list, baseline, after):
    if not exp_list:
        return 'ERROR', '规格里没有可用的期望动作组（真源指向的组在 motion 目录里不存在）', False
    if after is None:
        return 'ERROR', '读不到 currentGroup（__l2StateData 不可用）', False
    if after in exp_list:
        if baseline == after:
            return 'CONFOUNDED', 'currentGroup 本来就等于期望组 %r ⇒ 无法归因于本次触发' % after, False
        return 'PASS', 'currentGroup %r ∈ 期望 %s（触发前是 %r）' % (after, exp_list, baseline), True
    return 'FAIL', 'currentGroup %r ∉ 期望 %s（触发前 %r）' % (after, exp_list, baseline), True


# ════════════════════════════════════════════════════════════════════════
# 三类规格的执行器
# ════════════════════════════════════════════════════════════════════════
def run_circle(ob, sp, idle_set):
    nav_to_model(ob, getattr(ob, "base_url", DEFAULT_URL), sp.get("model") or "")
    # S417 after navigation the costume table is reloaded ASYNCHRONOUSLY
    # (STOGS = STATE_TOGGLES[sk.key] from the optional-table loader). Calling
    # __l2CostumeById too early returns {ok:false, err:'NO_ITEM'} for an item that
    # really exists on this model => false FAIL. Wait until non-empty (bounded).
    _t0 = time.time()
    while time.time() - _t0 < 8.0:
        _r = ob.stogs()
        if _r:
            break
        time.sleep(0.4)
    i, e = sp['input'], sp['expect']
    pid, want = e['param'], float(e['value'])
    ok, g = goto_idle(ob, idle_set)
    if not ok:
        return dict(verdict='ERROR', why='进不了待机态（currentGroup=%r），点击会被产品丢弃' % g,
                    decisive=False, observed={})
    # 用 toggle 把参数先设到**另一档**，这样本条的差分天然成立（不依赖上一条跑没跑）。
    # `pre_state` 可由规格显式给出 —— 阴性对照就是靠它把「先置到 off」钉死，
    # 从而让「期望值 = off（即点了没反应）」变成一条**必然判红**的对照。
    if i.get('pre_state') is not None:
        other = float(i['pre_state'])
    else:
        other = float(i['start_value']) if abs(want - float(i['target'])) <= TOL else float(i['target'])
    pre_ok, pre_val, pre_steps = set_pin(ob, pid, other, i.get('smooth_ms') or 120)
    baseline = ob.param(pid)
    if not pre_ok:
        return dict(verdict='ERROR',
                    why='前置「把 %s 设到另一档 %s」没成功（现值 %s）⇒ 本条不可判'
                        % (pid, other, baseline),
                    decisive=False, observed={'pre_steps': pre_steps, 'baseline': baseline})
    r = ob.costume(pid)
    after, waited = wait_stable(ob, pid)
    v, why, dec = verdict_num(want, baseline, after, float(e.get('tolerance') or TOL),
                              sp.get('confounder'))
    return dict(verdict=v, why=why, decisive=dec,
                observed={'baseline': baseline, 'after': after, 'stable_s': waited,
                          'pre': pre_steps[-2:], 'toggle_ret': r,
                          'direction': sp.get('direction'), 'want': want})


def run_action(ob, sp, idle_set):
    i, e = sp['input'], sp['expect']
    area, exp = i['click_area'], e['currentGroup_in']
    # S409c navigate to THIS spec's model first (multi-model spec file covers 137 models)
    nav_to_model(ob, getattr(ob, "base_url", DEFAULT_URL), sp.get("model") or "")
    ok, g = goto_idle(ob, idle_set)
    if not ok:
        return dict(verdict='ERROR', why='进不了待机态（currentGroup=%r）' % g,
                    decisive=False, observed={})
    baseline = ob.group()
    # ═══ 🔴 S868 `run_action` 改用 recorder（审核报告 11 实测：43/218 条动作 < 2.0s）═══
    # ## 缺陷
    # ```
    # 原判据：fire(area) → wait_until(currentGroup in exp, timeout=2.0)
    # 实测 action_trigger 218 条里 **43 条（19.7%）动作时长 < 2.0s**：
    #   <1.0s   3 条   gaoxiong_7/touch_idle3 = **0.68s**（最狠）
    #   1.0-1.5 13 条
    #   1.5-2.0 27 条   ← 边界抖动区：39fps 能过、26.6fps 就挂
    # ⇒ 0.68s 动作里轮询 0.08s + CDP 往返，只够采 3~5 点 ⇒ 大概率一个点都撞不上
    # ⇒ 判 FAIL，而产品是对的
    # ⇒ 且同一份代码跑两次结论不同（可复现性为零）
    # ```
    # ## 修法：与 selftest 共用同一套 recorder 思路
    # ```
    # 在 fire 之前 arm 页面内 group 变化日志；fire 后等动作自然结束，读**日志**而非瞬时值
    # 判据：日志里出现过的组名 ∩ exp ≠ ∅  ⇒ 命中（帧率再低也不漏）
    # ```
    ob.ev(_JS_GROUP_LOG_ARM)
    fr = ob.fire(area)
    # 等动作播完：短动作 0.68s，长动作可到 3~5s ⇒ 给 3.0s 覆盖绝大多数；
    # 若期间日志已命中，也立刻返回（省时间）
    _t0 = time.time()
    log = []
    while time.time() - _t0 < 3.0:
        time.sleep(0.30)
        try:
            _raw = ob.ev(_JS_GROUP_LOG_PEEK)
            _d = json.loads(_raw) if isinstance(_raw, str) else {}
            log = _d.get('log') or []
        except Exception:  # noqa: BLE001
            log = []
        if any(g in exp for g in log):
            break
    try:
        _raw = ob.ev(_JS_GROUP_LOG_READ)
        _d = json.loads(_raw) if isinstance(_raw, str) else {}
        log = _d.get('log') or log
    except Exception:  # noqa: BLE001
        pass
    # ═══ 🔴 2026-11-09 S911 修：recorder 判据漏了「排除基线」⇒ 151 条假绿 ═══
    # ## 缺陷（本轮全库 2410 跑出来的实证，B-ACTION-058）
    # ```
    # 旧实现：seen = [g for g in log if g in exp]; got = bool(seen)
    # 而 spec 里 **151 条** 的 currentGroup_in 就是 ['idle']
    # 点击前状态本来就是 idle ⇒ recorder 日志第一条即 'idle' ⇒ 必然命中
    # 实跑输出：B-ACTION-058 PASS  recorder 命中：日志 ['idle'] 里出现期望组 'idle'
    # ⇒ 期望值 == 基线 ⇒ 这条没有任何区分力，应判 CONFOUNDED，不是 PASS
    # ```
    # ## 修法（两条，缺一不可）
    # ```
    # ① 排除基线：跳过日志首条（它就是点击前状态）
    # ② 若 exp 与 baseline 等价（exp 全是 baseline 或全是 idle* 且 baseline 也是 idle*）
    #    ⇒ 直接判 CONFOUNDED（无区分力），不再看日志
    # ```
    _log = list(log)
    if _log and baseline and _log[0] == baseline:
        _log = _log[1:]
    _exp_set = set(str(x) for x in exp)
    _base = str(baseline or '')
    _exp_is_base = bool(_exp_set) and all(
        (x == _base) or (x.startswith('idle') and _base.startswith('idle')) for x in _exp_set)
    _base_note = ''
    if _exp_is_base:
        v, dec = 'CONFOUNDED', False
        why = ('期望组 %r 与基线 %r 等价 ⇒ 点击前就成立，无区分力'
               '（旧实现会把它记成 PASS，是假绿）' % (sorted(_exp_set), _base))
        return dict(verdict=v, why=why, decisive=dec,
                    observed={'baseline': baseline, 'after': ob.group(),
                              'fire': fr, 'log': _log[:10],
                              'note': 'exp==baseline'})
    seen = [g for g in _log if g in exp]
    got = bool(seen)
    # `after` 取「排除基线后命中过的第一个期望组」；没命中则取末态（供 why 用）
    after = seen[0] if seen else ob.group()
    v, why, dec = verdict_group(exp, baseline, after)
    if got and v != 'PASS':
        # 日志命中（已排除基线）但 verdict_group 判了别的 ⇒ 以日志为准
        v, dec = 'PASS', True
        why = ('recorder 命中（已排除基线）：日志 %r 里出现期望组 %r（末态 %r）'
               % (_log[:6], seen[0], ob.group()))
    obs = {'baseline': baseline, 'after': after, 'fire': fr}
    if v == 'FAIL':
        # 失败时把「为什么没播」的证据一起带出来：门控 / 冷却 / 动作表里有没有这条
        obs['gate'] = ob.ev(r"(()=>{try{return JSON.stringify(window.__l2Gate('%s'));}catch(e){return null}})()" % area)
        obs['actionFor'] = ob.ev(r"(()=>{try{return JSON.stringify(window.__l2ActionFor?window.__l2ActionFor('%s'):null);}catch(e){return null}})()" % area)
    return dict(verdict=v, why=why, decisive=dec, observed=obs)


def _curve_nature_of(model, group, pid):
    """S857 按曲线性质判定「本条判据有没有区分力」。

    ## 为什么必须有（决定性分桶实测）
    ```
    80 条按判据有效性分桶：
      const（pin 应赢，判据有效）              35    CONFOUNDED 18 / PASS 17
      曲线不含该参数（不驱动 ⇒ 判据有效）        32    PASS 12 / CONFOUNDED 15 / ERROR 5
      anim（峰值必然来自曲线 ⇒ 无区分力）        13    PASS 6 / **FAIL 7**
    --------------------------------------------------------------
    ⇒ **7 条 FAIL 全部落在 anim 桶（7/7），其余 67 条 0 FAIL**
    ⇒ 不是"产品在某几条坏了"，是**判据在一整类参数上失效**
    ```

    ## 因果链（7/7 落在同一支）
    ```
    nature=='anim' ⇒ 产品按 §346 让路 ⇒ **动作播放期间 pins 一个字都不写**
    ⇒ 播放期间读到的值 100% 来自曲线
    ⇒ 而 S815 判据是「播放期间每 0.4s 采样，取偏离基线最大的峰值」
    ⇒ 两条各自"对"的规则组合后：必然把「曲线值」当成「pin 没生效」判 FAIL
    ```
    ⇒ 这类条目**结构上不可判**：既不能判 PASS 也不能判 FAIL，必须单列
      NO_DISCRIMINATION，并从通过率分母里剔除。

    返回四态（与 index.html 的 _curveNatureOf 对齐）：
      'anim'      曲线是动画 ⇒ 无区分力
      'const'     曲线是定值 ⇒ pin 赢，判据有效
      'NO_CURVE'  该组曲线不含此参数 ⇒ 观测只能来自 pin，判据最有效
      'NO_TABLE'  该组不在性质表 / 表缺失 ⇒ 保守单列（不判 PASS/FAIL）
    """
    try:
        nat = _NATURE.get(model) or {}
        gg = nat.get(group)
        if gg is None:
            # 性质表里没有这个组：查曲线集，若曲线集明确不含该参数 ⇒ NO_CURVE
            cs = (_CURVES.get(model) or {}).get(group)
            if cs is None:
                return 'NO_TABLE'
            return 'NO_CURVE' if pid not in set(cs) else 'NO_TABLE'
        if pid not in gg:
            cs = (_CURVES.get(model) or {}).get(group)
            if cs is None:
                return 'NO_TABLE'
            return 'NO_CURVE' if pid not in set(cs) else 'NO_TABLE'
        return gg[pid]
    except Exception:  # noqa: BLE001
        return 'NO_TABLE'


def run_state_set(ob, sp, idle_set, state_wait='natural', max_wait=30.0,
                   carry=None):
    """S569 `carry` = 同一行上一条触发组的 after 值（真源「连续操作」语义）。

    ## 为什么需要 carry（决定性实测）
    ```
    真源的相对语义是 `parameterTargetValue + delta`，而 parameterTargetValue
    是**上一条动作留下的目标值**（游戏中用户先点 A 再点 B）。
    而 eval 每条都 goto_idle 归 0 ⇒ baseline 恒 0 ⇒ 期望算错。

    实测 beilaosenlin_2/dxbz4 change=[[touch_drag3,+1],[touch_idle18,-1]]：
      touch_drag3  v 0→1  got=1  ✅
      touch_idle18 v 1→0  got=0  ✅  ← **依赖上一条刚写的 1**
      而 eval 归零后 want=abs(0-1)=1 ⇒ 报 FAIL，**但产品是对的**
    ```
    ⇒ 同一 source_row 的后续触发组必须**沿用上一条的 after 作为 baseline**
    """
    i, e = sp['input'], sp['expect']
    gtrig, pid = i['trigger_group'], i['param']
    # ═══ 🔴 S859 接线 `_curve_nature_of`（审核报告 5 P0：定义了从没调用）═══
    # ## 缺陷
    # ```
    # S857 写好了 `_curve_nature_of()`（四态 + 完整注释），但全文只有 def 那一行，
    # **零调用点** ⇒ `run_state_set` 仍无条件走 S815 的「播放期间取峰值」
    # ⇒ 那 13 条 anim 参数照样产出假 PASS / 假 FAIL
    # ⇒ 这比 S847 更危险：S847 至少执行了（虽然无效），这个连执行都没有，
    #   而代码里存在一个带完整注释、返回四态、看着很像用上了的函数
    # ```
    # ## 判据（分桶实测，S853/S857）
    # ```
    # anim（峰值必然来自曲线 ⇒ 无区分力）  13 条：PASS 6 / **FAIL 7**
    # 其余 67 条：**0 FAIL**
    # ⇒ 结构性不可判，必须单列 NO_DISCRIMINATION，不能判 PASS 也不能判 FAIL
    # ```
    # ═══ 🔴 S860 把 `NO_TABLE` 从 `NO_DISCRIMINATION` 里拆出来（审核报告 7 指出）═══
    # ## 为什么必须拆
    # ```
    # 原写法：if _nat in ('anim', 'NO_TABLE') ⇒ 两者都报 NO_DISCRIMINATION
    # 但这两件事语义完全不同：
    #   'anim'      = **判据问题**：曲线是动画 ⇒ 播放期观测值可被曲线解释 ⇒ 结构上不可判
    #   'NO_TABLE'  = **仪器问题**：性质表/曲线表里查不到 ⇒ 前置条件未建立
    # ⇒ 混成一档的后果：5 条**键写错**（liekexingdunII_2 / yuekechengII_3 大小写不同源）
    #    被当成"结构性不可判"合法踢出分母 —— 这是**新的分母造假**
    # ```
    # ## 判据
    # ```
    # 'anim'      ⇒ NO_DISCRIMINATION（不可判，单列；闸门③ 拒绝输出通过率）
    # 'NO_TABLE'  ⇒ ERROR（前置未建立，单列；与既有 5 条 ERROR 同类，可修）
    # 'const' / 'NO_CURVE' ⇒ 判据有效，正常走观测
    # ```
    _nat = _curve_nature_of(sp.get('model'), gtrig, pid)
    if _nat == 'NO_TABLE':
        return dict(
            verdict='ERROR', decisive=False,
            why=('曲线/性质表里查不到 model=%r group=%r param=%r ⇒ 前置条件未建立'
                 '（多半是 spec 的模型键与 map 不同源，见 normalize_spec_model_keys.py）'
                 % (sp.get('model'), gtrig, pid)),
            observed={'nature': _nat, 'trigger': gtrig, 'model': sp.get('model')})
    # ═══ 🔴🔴 2026-11-11 S1060（审核第二十三轮 P0-2）：**删掉 anim 短路** ═══
    # ## 为什么它必须删
    # ```
    # 这 4 条 spec 自己写 `expect.observe_after` =「动作播完并回落待机之后」，
    # `decidable_rule` ①②③ 全按"回落后 + 差分"设计
    # 而原文的 why 说「**播放期**采样必然采到曲线值」
    # ⇒ 判据换了一个**规格没要求**的采样窗口，再宣布不可判 = 判据自己制造 ND
    # ```
    # ## 删后的判决（按 spec 自己的规则）
    # ```
    # 观测值 ≠ 期望                          ⇒ FAIL
    # == 期望 且 基线 ≠ 期望（差分成立）      ⇒ PASS
    # == 期望 且 基线 == 期望（无差异）        ⇒ CONFOUNDED（PLAN 第 3 档，计入分母）
    # ```
    # ⚠️ `_nat` 只保留给 `NO_TABLE ⇒ ERROR`（前置缺失）；`anim` 不再短路
    # ⚠️ 采样窗口必须对齐 `observe_after`：必须用 `--state-wait natural`
    #    （quick 是播放期单点读，在 smooth_ms=800/3000 的行上会读到 tween 中途 ⇒ 假红）
    nav_to_model(ob, getattr(ob, "base_url", DEFAULT_URL), sp.get("model") or "")
    # ═══ 🔴 S850 撤回 S847 的「清空 pins」（审核 S848 实证：判决 0 迁移，完全无效）═══
    # ## 我 S847 当时写的理由（错的）
    # ```
    # 「每条 FAIL 的前一条都是同一行的反向触发组（065→066、043→044）»
    # ⇒ pins 跨 spec 残留污染下一条
    # ```
    # ## 为什么错了（审核用两条独立证据否证）
    # ```
    # ① 判决零迁移：S844 vs S848 逐条对位，PASS 35→35 / FAIL 7→7 / CONF 33→33 / ERR 5→5
    #    清 pins 连一条判决都没改变 ⇒ 「pins 残留」这个归因被自己的重跑否证
    # ② 真因是**曲线**，不是 pins。查 motion3.json 的曲线关键点：
    #    suweiaitongmeng_3/touch_drag5/touch_drag1  曲线首值 = **1**  ← S844 观测 1.0
    #    baifeng_2/touch_drag19/touch_drag9         曲线首值 = **9**  ← S844 观测 8.7003
    #    ougen_8/touch_idle11/ButtHeart1            曲线末值 = 12.5 ← 值域含 11.73
    #    ⇒ 7/7 全部能被「触发组自己的曲线」解释，与 pins 无关
    # ```
    # ## 更关键：清 pins 本身就是**已被否证**的手段
    # ```
    # TROUBLESHOOTING §S830-S833「已排除的假设」里已写明（s831 实证）：
    #   「清空 actionStatePins 不能证明因果 —— 清空后 play() 内部又写回 pins，A/B 结果相同」
    # ⇒ S847 把同一个动作又当修法用了一遍，是本会话第二次重走已排除的路。
    # ## 而且它**方向错了**
    # ```
    # 真源 parameterTargetValue 本来就是跨动作持久的（:162 存目标 / :820 每帧朝它收敛）
    # 游戏里连点 N 次 = 同一会话连续 N 次 ⇒ pins 保留**才是对的**
    # ⇒ 清 pins = 人为造出「游戏里不存在的新会话状态」
    # ```
    if carry is None:
        ok, g = goto_idle(ob, idle_set)
        if not ok:
            return dict(verdict='ERROR', why='进不了待机态（currentGroup=%r）' % g,
                        decisive=False, observed={})
        baseline = ob.param(pid)
        base_src = 'idle'
    else:
        baseline = carry
        base_src = 'carry'
    if baseline is None:
        return dict(verdict='ERROR', why='触发前读不到参数 %s' % pid, decisive=False, observed={})
    # ═══ 🔴 S572 判据改成「**变化量**」，不是「绝对期望值」═══
    # ## 为什么（实测）
    # ```
    # 真源语义 = clamp(parameterTargetValue + delta)，是**相对**的
    #   而 parameterTargetValue 是**该参数自己的目标值**，不是跨触发组共享
    # ⇒ 原来用 `exp = clamp(baseline + delta)` 再断言 `after == exp`
    #   在没有可靠基线时（eval 每条都 goto_idle 归 0）会算错期望
    # ⇒ 改成比变化量：
    #      want_delta = fix(clamp(before + delta)) - before
    #      got_delta  = after - before
    #      assert |got_delta - want_delta| <= tol
    #   这与基线无关，只要产品按同一公式走就一定过
    # ```
    if e.get('op_kind') == 'relative':
        lo, hi = e.get('range') or [0, 0]
        exp = float(baseline) + float(e['delta'])
        if e.get('range_abs'):
            exp = abs(exp)
        exp = min(max(exp, float(lo)), float(hi))
        # 变化量判据：want_delta = 钳后值 - baseline
        exp_delta = exp - float(baseline)
    else:
        exp = float(e['value'])
        exp_delta = None

    pr = ob.play(gtrig)
    started, g2 = wait_until(ob.group, lambda x: (x == gtrig), timeout=3.0)
    if not started:
        return dict(verdict='ERROR', why='播不起来 %r（currentGroup=%r，play 返回 %r）'
                                        % (gtrig, g2, pr),
                    decisive=False, observed={'baseline': baseline, 'play_ret': pr})
    # ═══ 🔴 S815 `state_set` 的观测时机必须改 ═══
    # ## 缺陷（S813/S814 修完 change 通道后仍 FAIL，本轮实测定位）
    # ```
    # S814 后 change 通道确实写入了（__l2ListenerApplied 0 → 1）
    # 但 spec 评估 B-STATESET-034 仍 FAIL（+0.0000 != +3.0000）
    # ⇒ 根因：原观测时机是「**回落待机之后**」
    #   `wait_until(group==idle*)` ⇒ 回 idle 后 idle 曲线接管该参数
    #   ⇒ change 那一刻写入的值**被 idle 曲线覆盖** ⇒ 观测到 0
    # ```
    # ## 真源语义（`live2ddrag.lua` onListenerEvent）
    # ```
    # `listener_data.change` 是**事件驱动的一次性写入**
    #   ⇒ 它的值只在「事件发生 → 被其它源覆盖之前」可见
    #   ⇒ 判据必须在**动作播放期间**采样，取偏离基线最大的那一瞬
    # ```
    # ## 修法（按 spec 类型分流）
    # ```
    # · `state_set`：播放期间每 0.4s 采一次，取"偏离基线最大"的值作为 after
    # · 其它类型：仍按原「回落后观测」（pin 让路语义，真源 :820-830）
    # ```
    _is_state_set = (sp.get('type') == 'state_set')
    _tol_early = float(e.get('tolerance') or TOL)
    if state_wait == 'quick':
        time.sleep(0.35)
        ob.play('idle')
        time.sleep(0.6)
        after = ob.param(pid)
    elif _is_state_set:
        # ═══ 🔴🔴 2026-11-12 S1075（审核第二十七轮 P0-2）：按 spec 自己的 observe_after 分流 ═══
        # ## 旧实现的错
        # ```
        # 一律「**播放期取峰值**」，理由写的是"change 是事件驱动一次性写入，
        # 只在事件发生→被覆盖之前可见"。
        # 但 60 条 state_set 的 `expect.observe_after` **全部写着**
        #   「动作播完并回落待机之后」，而该字段在全文**零消费点**。
        # 实测 7/7 FAIL 的观测值都恰好是**触发组曲线的首值或中途值**：
        #   曲线 首9→末0 / 期望0 / 观测8.9253；首1→末0 / 期望0 / 观测1.0000；…
        # ⇒ 不是产品缺口，是判据在错误的窗口采样（形态 o）
        # ```
        # ## 新实现
        # ```
        # 读 `observe_after`：含「回落 / 之后 / 待机」⇒ 等回 idle 且等 ≥ smooth_ms 再读
        # 缺省 ⇒ 保留播放期取峰值（兼容），但**打印用了哪个窗口**
        # ```
        _obs_after = str((e or {}).get('observe_after') or '')
        _want_idle = any(k in _obs_after for k in ('回落', '之后', '待机'))
        _smooth = 0
        try:
            _smooth = int((sp.get('confounder') or {}).get('smooth_ms')
                          or sp.get('smooth_ms') or 0)
        except Exception:  # noqa: BLE001
            _smooth = 0
        if _want_idle:
            # ① 等回待机
            wait_until(ob.group, lambda x: is_idle_group(x, idle_set), timeout=max_wait)
            # ② 等 tween 走完（smooth_ms 缺省按 800ms 兜底；上限 3.5s）
            time.sleep(min(3.5, max(0.4, (_smooth or 800) / 1000.0 + 0.3)))
            after = ob.param(pid)
            print('    [S1075] observe_after=%r ⇒ **回落后**采样，smooth=%dms，after=%s'
                  % (_obs_after[:24], _smooth, after))
        else:
            _trace = []
            _t0 = time.time()
            _best = None
            while time.time() - _t0 < min(max_wait, 12.0):
                _v = ob.param(pid)
                if isinstance(_v, (int, float)):
                    _trace.append(round(float(_v), 4))
                    if _best is None or abs(float(_v) - float(baseline)) > \
                            abs(float(_best) - float(baseline)):
                        _best = _v
                _g = ob.group()
                if (is_idle_group(_g, idle_set) and _best is not None
                        and abs(float(_best) - float(baseline)) > _tol_early):
                    break
                time.sleep(0.4)
            after = _best
            print('    [S815] state_set 播放期间轨迹(末10): %s ⇒ 取峰值 %s'
                  % (_trace[-10:], after))
    else:
        # 真源语义：pin 在**动作播放期间让路**（前端优先级表；真源 `:820-830` 同义），
        # 所以必须在「动作结束 / 回落待机」之后才观测。
        wait_until(ob.group, lambda x: is_idle_group(x, idle_set), timeout=max_wait)
        time.sleep(0.4)
        after = ob.param(pid)
    tol = float(e.get('tolerance') or TOL)
    if exp_delta is not None:
        # S572 变化量判据（与基线无关）
        want_d = exp_delta
        got_d = (float(after) - float(baseline)) if (after is not None) else None
        if got_d is None:
            v, why, dec = 'ERROR', '观测后读不到参数', False
        elif abs(want_d) <= tol:
            # 期望变化量为 0（真源语义下该触发组不改值）
            if abs(got_d) <= tol:
                v = 'CONFOUNDED'
                why = ('该触发组在真源语义下**变化量为 0**（clamp(%s%+g)=%s）'
                       '⇒ 无法通过"值是否变化"判别；观测也恰好未变' % (baseline, exp_delta, exp))
                dec = False
            else:
                v = 'FAIL'
                why = ('真源该触发组**变化量为 0**（clamp(%s%+g)=%s），'
                       '但产品改了 %+.4f ⇒ 多写' % (baseline, exp_delta, exp, got_d))
                dec = True
        else:
            if abs(got_d - want_d) <= tol:
                v = 'PASS'
                why = ('变化量 %+.4f == 期望 %+.4f（基线 %s，钳后 %s）'
                       % (got_d, want_d, baseline, exp))
                dec = True
            else:
                v = 'FAIL'
                why = ('变化量 %+.4f != 期望 %+.4f（基线 %s，钳后 %s）'
                       % (got_d, want_d, baseline, exp))
                dec = True
    else:
        v, why, dec = verdict_num(exp, baseline, after, tol, sp.get('confounder'))
    return dict(verdict=v, why=why, decisive=dec,
                observed={'baseline': baseline, 'after': after, 'want': exp,
                          'play_ret': pr, 'started_group': g2,
                          'op_kind': e.get('op_kind'),
                          'base_src': base_src})


def run_no_param_write(ob, sp, idle_set, state_wait='natural', max_wait=30.0):
    nav_to_model(ob, getattr(ob, "base_url", DEFAULT_URL), sp.get("model") or "")
    i, e = sp['input'], sp['expect']
    gtrig, names = i['trigger_group'], e['must_not_appear_in_exec_dump']
    ok, g = goto_idle(ob, idle_set)
    if not ok:
        return dict(verdict='ERROR', why='进不了待机态（currentGroup=%r）' % g,
                    decisive=False, observed={})
    ob.play(gtrig)
    wait_until(ob.group, lambda x: (x == gtrig), timeout=3.0)
    wait_until(ob.group, lambda x: is_idle_group(x, idle_set), timeout=max_wait)
    time.sleep(0.4)
    keys = ob.dump_keys()
    if keys is None:
        return dict(verdict='ERROR', why='__l2ExecDump 读不到（写者表不可用）',
                    decisive=False, observed={})
    bad = [n for n in names if n in keys]
    idx = {n: ob.param_index(n) for n in names}
    if bad:
        return dict(verdict='FAIL',
                    why='无参数行把「动作名」当参数写了：%s 出现在 __l2ExecDump 的写者表里'
                        % bad,
                    decisive=True, observed={'dump_keys_sample': keys[:12], 'bad': bad, 'paramIndex': idx})
    return dict(verdict='PASS',
                why='写者表里没有出现 %s（且 core.getParameterIndex<0 ⇒ 这类写入本就不可能）'
                    % names,
                decisive=True, observed={'n_dump_keys': len(keys), 'paramIndex': idx})


def run_costume_map(ob, sp, idle_set):
    """结构断言：产品把「区名 → 参数名」建成 STOGS 的 `{trigger, id}`。

    真源里这两个字段**不一定同名**（全库 circle 252 条里 67 条不同名），
    所以「点了 A 却切了 B」只能靠本类规格抓；它不看数值，因此不受曲线干扰。
    """
    nav_to_model(ob, getattr(ob, "base_url", DEFAULT_URL), sp.get("model") or "")
    i, e = sp['input'], sp['expect']
    # S414 the costume table is filled asynchronously (STOGS = STATE_TOGGLES[sk.key]
    # comes from the optional-table loader). Reading it immediately after model-ready
    # yields an EMPTY list, which then looks like "trigger missing".
    # Verified: an independent probe that waits ~3s sees the exact entries eval reported
    # missing (aerbien_3 has touchdrag6/7/13 all present).
    rows = ob.stogs()
    _t0 = time.time()
    while (rows is None or not rows) and time.time() - _t0 < 8.0:
        time.sleep(0.4)
        rows = ob.stogs()
    if rows is None:
        return dict(verdict='ERROR', why='__stateTogglesInfo 不可用（拿不到装扮表结构）',
                    decisive=False, observed={})
    want_t, want_id = e['trigger'], e['id']
    # S410 compare case-insensitively: spec carries the lowercase area name ('touchdrag6'),
    # while the page export may carry 'TouchDrag6' (mixed case). Exact match
    # silently produced 'no such trigger' for every such entry.
    hit = [o for o in rows if str(o.get('trigger')).lower() == str(want_t).lower()]
    if not hit:
        # 用 id 反查，把「有这条参数但区名对不上」和「整条都丢了」区分开
        by_id = [o for o in rows if str(o.get('id')).lower() == str(want_id).lower()]   # S410
        return dict(verdict='FAIL',
                    why='装扮表里没有 trigger==%r 的条目（按 id=%r 反查：%s）'
                        % (want_t, want_id, [o.get('trigger') for o in by_id] or '无'),
                    decisive=True, observed={'want': e, 'by_id': by_id})
    got = [str(o.get('id')) for o in hit]
    if want_id in got:
        return dict(verdict='PASS',
                    why='区 %r → 参数 %r（表里 %d 条同 trigger 条目，含目标参数）'
                        % (want_t, want_id, len(hit)),
                    decisive=True, observed={'want': e, 'got': got})
    return dict(verdict='FAIL',
                why='区 %r 映射到了 %s，真源要求 %r' % (want_t, got, want_id),
                decisive=True, observed={'want': e, 'got': got})


# ★ S1057：`state_set_by_zone` 与 `state_set` 判据语义逐字相同（差别只在触发方式）
#   实测规格：两者都有 input.param / expect.param / expect.value / expect.op_kind，
#   `state_set_by_zone` 额外有 input.zone_names（点击区名）
#   ⇒ 若该 spec **没有** input.action（只有 zone_names）⇒ 触发方式不同 ⇒ 记 SKIP，
#     不许用 `run_state_set` 以错误方式跑出 PASS（那是把"没实现"洗成"通过"）
def run_state_set_by_zone(ob, sp, idle_set, **kw):
    # ⚠️ 签名必须是 (ob, sp, idle_set, ...) —— 与其余 runner 一致
    #    第一版写成 (spec, ob, **kw) ⇒ 报 "takes 2 positional arguments but 3 were given"
    #    （22 条全 ERROR 就是它；这是 DoD 6.5 的"装了没接线"同型）
    inp = sp.get('input') or {}
    has_action = bool(inp.get('action') or inp.get('action_list')
                      or sp.get('action'))
    if not has_action:
        # ⚠️ 返回格式必须是 **dict**（其余 runner 都是 dict(...)）；
        #    第一版返回 tuple ⇒ 主流程 `r.update(pref)` 报
        #    "AttributeError: 'tuple' object has no attribute 'update'"（22 条全崩）
        return dict(verdict='SKIP',
                    why='state_set_by_zone 的触发是**按区名点**（zone_names=%r），'
                        'runner 只支持动作触发 ⇒ 本类型未实现（不许用 run_state_set 冒充）'
                        % ((inp.get('zone_names') or [])[:3],),
                    decisive=False, observed={})
    return run_state_set(ob, sp, idle_set, **kw)


RUNNERS = {
    'circle_toggle': run_circle,
    'costume_map': run_costume_map,
    'action_trigger': run_action,
    'state_set': run_state_set,
    'state_set_by_zone': run_state_set_by_zone,   # ★ S1057：补上（22 条）
    'no_param_write': run_no_param_write,
}


# ════════════════════════════════════════════════════════════════════════
# 仪器自测 + 阴性对照
# ════════════════════════════════════════════════════════════════════════
# ═══ 🔴 S864 仪器自检改用「页面内 group 日志」，不再读瞬时值 ═══
# ## 缺陷（S861/S863 连续两次 rc=2，审核报告 9 定位）
# ```
# 旧判据：play('touch_idle1') → wait_until(currentGroup=='touch_idle1', timeout=3.0)
# 实测：before='idle' → after='idle2'，play_ret=True
#
# 而 touch_idle1 的数据是：
#   fallback_idle = 2          （build_ship_l2d_map.py，ougen_8 共 22 行有这个字段）
#   Motion Duration = **1.5s** （Output/Live2D/ougen_8/motion/touch_idle1.motion3.json）
# ⇒ after='idle2' **恰好是正确回落**，说明动作播过并正常结束了
# ⇒ 旧判据要求"恰好抓住播放中那一瞬"，3 秒轮询 + 26.6fps 下**必然漏**
# ```
# ## 判据改正（技能 §28.7 同族：「不是没有，是没观测到」）
# ```
# ❌ 读瞬值：漏一次就判仪器坏
# ✅ 页面内记录器：在 play() 之前装一个 group 变化日志，播完读日志
#    ⇒ 帧率再低也不会漏（日志由页面自己每帧写）
# ```
# ## 判据（三条任一不过才算仪器坏）
# ```
# ① play_ret == True          入口可用
# ② 日志里**出现过** 'touch_idle1'   观测通道真的看见了这次播放
# ③ 日志长度 >= 2              确实观测到变化（不是静止）
# ```
_JS_GROUP_LOG_ARM = r"""(()=>{try{
  window.__l2GroupLog=[];
  window.__l2GroupLogOn=true;
  const rd=()=>{ try{ const s=window.__l2StateData&&window.__l2StateData();
    return String((s&&s.actionName)||''); }catch(e){ return ''; } };
  if(window.__l2GroupLogTimer) clearInterval(window.__l2GroupLogTimer);
  let last=null;
  window.__l2GroupLogTimer=setInterval(()=>{
    try{
      if(!window.__l2GroupLogOn) return;
      const g=rd();
      if(g!==last){ last=g; window.__l2GroupLog.push(g); }
    }catch(e){}
  }, 16);
  return 'ARMED';
}catch(e){return 'EXC '+e}})()"""

_JS_GROUP_LOG_PEEK = r"""(()=>{try{
  const L=window.__l2GroupLog||[];
  return JSON.stringify({log:L.slice(), len:L.length});
}catch(e){return '{}'}})()"""


_JS_GROUP_LOG_READ = r"""(()=>{try{
  window.__l2GroupLogOn=false;
  if(window.__l2GroupLogTimer){ clearInterval(window.__l2GroupLogTimer); window.__l2GroupLogTimer=null; }
  const L=window.__l2GroupLog||[];
  return JSON.stringify({log:L, len:L.length});
}catch(e){return 'EXC '+e}})()"""


def selftest(ob, idle_set):
    """**已知必过**的一条：`__l2play('touch_idle1')` 能被观测通道看见。

    ## 为什么改成「日志」而不是「瞬时值」（S864，审核报告 9 定位）
    ```
    touch_idle1 的 Motion Duration = 1.5s，fallback_idle = 2
    ⇒ 播完就回落到 idle2 ⇒ "抓播放中那一瞬"在 26.6fps 下必然漏
    ⇒ 实测 S861/S863 两次 rc=2，after 都是 'idle2'（**正确的回落**，不是故障）
    ```

    ## 判据（三条任一不过才算仪器坏）
    ```
    ① play_ret == True                     入口可用
    ② 日志里出现过 'touch_idle1'            观测通道真的看见了这次播放
    ③ 日志长度 >= 2                        确实观测到变化（不是静止）
    ```
    """
    ok, g0 = goto_idle(ob, idle_set)
    before = ob.group()
    # 装页面内记录器（在 play 之前，且先清空）
    arm = ob.ev(_JS_GROUP_LOG_ARM)
    ret = ob.play('touch_idle1')
    # 等它播完并回落（1.5s 动作 ⇒ 给 4s）
    time.sleep(4.0)
    raw = ob.ev(_JS_GROUP_LOG_READ)
    try:
        d = json.loads(raw) if isinstance(raw, str) else {}
    except Exception:  # noqa: BLE001
        d = {}
    log = d.get('log') or []
    after = ob.group()
    obs = {'before': before, 'after': after, 'play_ret': ret,
           'entered_idle': bool(ok), 'arm': arm, 'log': log[:14], 'log_len': len(log)}

    if ret is not True:
        return dict(ok=False, why='play 返回 %r ⇒ 产品入口不可用' % (ret,), observed=obs)
    if 'touch_idle1' not in log:
        return dict(ok=False,
                    why=('group 日志里从未出现 touch_idle1（日志 %d 条：%r）⇒ '
                         '观测通道或产品入口不可用' % (len(log), log[:8])),
                    observed=obs)
    if len(log) < 2:
        return dict(ok=False, why='group 日志只有 %d 条 ⇒ 没观测到任何变化' % len(log),
                    observed=obs)
    return dict(ok=True,
                why='观测通道有效：日志 %d 条 %r（末态 %r 是正确回落）'
                    % (len(log), log[:6], after),
                observed=obs)


def build_negctls(specs):
    """阴性对照 = 把真规格的期望值**改成与真源相反**。必须全部判 FAIL。

    三条覆盖三种规格类型，且 `negctl-action` 用的是**人类最爱的舒适假设**
    （区名数字 → 动作组数字轮转），真源明确否证它（`TouchIdle9 → touch_idle3`）。
    """
    by_id = {s['id']: s for s in specs}
    out = []

    # ① circle：真源「点一下 ⇒ 变 target」；对照断言「点一下**什么都不变**」
    #    实现方式：把 pre_state 钉在 start_value，然后要求点完仍是 start_value。
    #    真源 `live2ddrag.lua:437-439` 明确会改成 target ⇒ 必然判红。
    # ═══ 🔴 S866 阴性对照必须落在「判据有效」桶（审核报告 12）═══
    # ## 缺陷
    # ```
    # 原取样：`next((s for s in specs if ...), None)` —— 只按类型/方向挑，**不查判据有效性**
    # ⇒ 挑到 nature=='anim' 的条目 ⇒ 它本来就被分流判 NO_DISCRIMINATION
    # ⇒ 阴性对照报"没判红 ⇒ 裁判没有区分力" ⇒ rc=3
    # ⇒ 这是**用一把已知没刻度的尺子去校准尺子**
    # ```
    # ## 判据
    # ```
    # 阴性对照的取样条件里必须含：_curve_nature_of(...) ∈ ('const','NO_CURVE')
    #   'const'    ⇒ 曲线是定值，pin 赢 ⇒ 判据有效
    #   'NO_CURVE' ⇒ 曲线不含该参数，观测只能来自 pin ⇒ 判据最有效
    # 若整池找不到 ⇒ **显式失败**，不许退化成"随便挑一条"
    # ```
    def _judgeable(s):
        try:
            return _curve_nature_of(
                s.get('model'),
                (s.get('input') or {}).get('trigger_group'),
                (s.get('input') or {}).get('param')) in ('const', 'NO_CURVE')
        except Exception:  # noqa: BLE001
            return False

    c = next((s for s in specs if s['type'] == 'circle_toggle' and s['direction'] == 'on'
              and abs(float(s['expect']['value'])) > TOL and _judgeable(s)), None)
    if c:
        n = json.loads(json.dumps(c))
        n['id'] = 'NEGCTL-CIRCLE'
        n['type'] = 'circle_toggle'
        n['direction'] = 'on'
        # S405 a negative control must NOT use a value the baseline can also read.
        # The previous version set expect = start_value AND pre_state = start_value,
        # so 'observed == expect' AND 'baseline == expect' both held => the verdict
        # was CONFOUNDED, not FAIL => the judge had no discriminating power.
        # Rule (already stated at L538): pick a value different from truth, from the
        # no-op value, and from the idle curve value. Here: truth = target, no-op =
        # start_value, so use a third distinct number derived from both.
        _sv = float(n['input']['start_value'])
        _tv = float(n['input']['target'])
        _nope = _sv if abs(_sv) > TOL else 0.0
        _odd = _tv + (_tv - _nope if abs(_tv - _nope) > TOL else 3.5)
        if abs(_odd - _tv) <= TOL:
            _odd = _tv + 3.5
        if abs(_odd - _nope) <= TOL:
            _odd = _nope - 3.5
        n['input'] = dict(n['input'], pre_state=_nope)
        n['expect'] = dict(n['expect'], value=_odd)
        n['_negctl_why'] = ('truth=%s, no-op/baseline=%s, control expects %s (all three distinct)' % (_tv, _nope, _odd))
        # S405 do NOT force explains=True here: that made the control land in CONFOUNDED instead of FAIL.
        out.append(n)

    # ② action：编号轮转（TouchIdleN → touch_idleN）—— 真源在多个区上是错的
    a = next((s for s in specs if s['type'] == 'action_trigger'
              and s['expect']['currentGroup_in']
              and s['expect']['currentGroup_in'][0] != 'touch_idle'
                                      + ''.join(ch for ch in s['input']['click_area'] if ch.isdigit())), None)
    if a:
        area = a['input']['click_area']
        num = ''.join(ch for ch in area if ch.isdigit())
        n = json.loads(json.dumps(a))
        n['id'] = 'NEGCTL-ACTION'
        n['expect'] = {'currentGroup_in': ['touch_idle%s' % num], 'currentGroup_any_of': False}
        n['_negctl'] = ('按「区名数字=动作组数字」轮转猜 %r；真源是 %s'
                        % ('touch_idle' + num, a['expect']['currentGroup_in']))
        out.append(n)

    # ③ state_set：真源 KissShow←touch_idle12 写 7，故意要求一个**谁都不会产出**的值（3.5）。
    #    为什么不改成 0（那才是字面「相反」）：`0` 同时是待机曲线的常量值，
    #    「什么都没发生」也读 0 ⇒ 用 0 作对照时，即使产品完全没实现该机制也会判红，
    #    反之若基线本来就是 0，就会判成 CONFOUNDED —— 那样测出来的不是裁判的区分力。
    #    ⇒ 对照必须取「真值、空转值、曲线值」三者都不等的数。
    # S866 同一条规则：state_set 阴性对照也必须在判据有效的桶里
    st = next((s for s in specs if s['type'] == 'state_set'
               and s['input'].get('op_kind') == 'absolute'
               and abs(float(s['expect'].get('value', 0)) - 0.0) > TOL
               and _judgeable(s)), None)
    if st:
        n = json.loads(json.dumps(st))
        n['id'] = 'NEGCTL-STATESET'
        truth_v = float(st['expect'].get('value'))
        n['expect'] = dict(n['expect'], value=truth_v / 2.0 if truth_v > 1 else truth_v + 3.5)
        n['_negctl'] = ('真源写 %s，这里故意要求 %s（真值/空转值/待机曲线值三者都不等）'
                        % (truth_v, n['expect']['value']))
        n['confounder'] = dict(n.get('confounder') or {}, explains=True)
        out.append(n)
    return out


# ════════════════════════════════════════════════════════════════════════
# 主流程
# ════════════════════════════════════════════════════════════════════════
def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('eval_behavior_spec'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--spec', default=DEFAULT_SPEC)
    ap.add_argument('--url', default=DEFAULT_URL)
    ap.add_argument('--types', default='', help='逗号分隔，限定规格类型')
    ap.add_argument('--limit', type=int, default=0, help='每种类型最多跑几条（0=全部）')
    ap.add_argument('--state-wait', default='natural', choices=['natural', 'quick'],
                    help='state_set 的观测时机；natural=等动作自然播完回落（慢但忠于规格）')
    ap.add_argument('--state-timeout', type=float, default=30.0)
    ap.add_argument('--out', default=OUT_JSON)
    ap.add_argument('--no-negctl', action='store_true')
    ap.add_argument('--skip', type=int, default=0,
                    help='跳过过滤后的前 N 条（分段跑/续跑用）')
    ap.add_argument('--resume', action='store_true',
                    help='读 <out>.ckpt.json 的 done 自动续跑')
    ap.add_argument('--max-consec-err', type=int, default=8,
                    help='连续 N 条 ERROR 即熔断（Chrome 死掉时避免空转），0=关闭')
    ap.add_argument('--ckpt-every', type=int, default=50,
                    help='每 N 条落一次 checkpoint（0=关闭）；'
                         '断在中途可用 <out>.ckpt.json 判定跑到第几条')
    ap.add_argument('--exclude-types', default='',
                    help='逗号分隔：本轮**显式排除**的结构性不可判类型'
                         '（PLAN:283 分项报告模式；排除项必须单列，不得冒充全库）')
    ap.add_argument('--headful', action='store_true')

    a = ap.parse_args()

    if not os.path.isfile(a.spec):
        raise SystemExit('规格表不存在：%s（先跑 build_behavior_spec.py）' % a.spec)
    doc = json.load(open(a.spec, encoding='utf-8'))
    specs = doc['specs']
    _excluded_types, _n_excluded = [], 0
    if getattr(a, 'exclude_types', ''):
        _ex = {x.strip() for x in a.exclude_types.split(',') if x.strip()}
        _before = len(specs)
        specs = [x for x in specs if x.get('type') not in _ex]
        _cut = _before - len(specs)
        _excluded_types = sorted(_ex)
        _n_excluded = _cut
        print('[分项报告] **显式排除** %d 条（类型 %s）'
              % (_cut, sorted(_ex)))
        print('  ⚠️ PLAN:283：排除项必须单列，本轮数字是「分项通过率」，不是「全库通过率」')
    if a.types:
        keep = {t.strip() for t in a.types.split(',') if t.strip()}
        specs = [s for s in specs if s['type'] in keep]
    if a.limit:
        picked, seen = [], {}
        for s in specs:
            k = s['type']
            seen[k] = seen.get(k, 0) + 1
            if seen[k] <= a.limit:
                picked.append(s)
        specs = picked

    # ★ S1074：分段续跑（在 types/limit/exclude 之后，保证顺序稳定可复现）
    _skip = int(getattr(a, 'skip', 0) or 0)
    if getattr(a, 'resume', False):
        try:
            _ckp = os.path.abspath(a.out) + '.ckpt.json'
            _d = json.load(open(_ckp, encoding='utf-8'))
            _skip = max(_skip, int(_d.get('done') or 0))
            print('[续跑] 读 %s ⇒ done=%d，从第 %d 条继续'
                  % (os.path.basename(_ckp), int(_d.get('done') or 0), _skip + 1))
        except Exception:  # noqa: BLE001
            print('[续跑] 无可用 ckpt，从第 1 条开始')
    if _skip:
        _n0 = len(specs)
        specs = specs[_skip:]
        print('[分段] 跳过前 %d 条 ⇒ 本轮 %d / %d 条' % (_skip, len(specs), _n0))

    # ── 起页面（**必须**走 chrome_tree.launch，见 AGENTS.md 的强杀泄漏规则）──
    import cdp_helper
    import cdp_wait
    os.environ.setdefault('AL_GPU', '1')
    t0 = time.time()
    pg = cdp_helper.open_page(a.url, win=(1400, 1000), tag='behspec')
    try:
        ok, secs, last = cdp_wait.wait_ready(pg.ev, a.url, budget=240, flag='window.GALLERY')
        if not ok:
            raise SystemExit('页面就绪失败（%.0fs）：%r' % (secs, last))
        ob = Obs(pg)
        ob.base_url = a.url   # S409d used by nav_to_model
        ready, wsecs, wst = wait_model(ob)
        if not ready:
            raise SystemExit('模型未就绪（%.0fs）：%r —— 此时帧源/参数都不可读' % (wsecs, wst))
        # 帧源解耦 + 闸：headless 下 rAF 会被节流到 1 Hz 甚至停摆，
        # 不先接管帧源，所有逐帧读数都可能是「冻住的最后一帧」。
        pg.detach_frames(fps=60)
        fps = pg.require_frames(seconds=1.5)
        idle_set = ob.idle_set() or []
        print('页面就绪 %.1fs / 模型就绪 %.1fs；帧源 %.1f fps；待机组 %d 个'
              % (secs, wsecs, fps, len(idle_set)))
        print('规格表：%s（%d 条，生成于 %s）'
              % (a.spec, len(specs), doc.get('meta', {}).get('generated_at')))

        # ── 仪器自测 ────────────────────────────────────────────────
        st = selftest(ob, idle_set)
        print('\n[仪器自测] %s — %s' % ('OK' if st['ok'] else 'FAIL', st['why']))
        if not st['ok']:
            print('⇒ 仪器无效，任何通过率都没有意义。退出码 2。')
            json.dump({'selftest': st}, open(a.out, 'w', encoding='utf-8'),
                      ensure_ascii=False, indent=1)
            return 2

        # ── 阴性对照 ────────────────────────────────────────────────
        neg = []
        if not a.no_negctl:
            for n in build_negctls(specs):
                fn = RUNNERS.get(n['type'])
                if not fn:
                    continue
                if n['type'] in ('state_set', 'no_param_write'):
                    r = fn(ob, n, idle_set, a.state_wait, a.state_timeout)
                else:
                    r = fn(ob, n, idle_set)
                r['id'] = n['id']
                r['negctl_expect'] = n.get('_negctl')
                neg.append(r)
            print('\n[阴性对照] 期望值故意与真源相反 ⇒ 必须全部 FAIL')
            for r in neg:
                print('  %-16s %-8s %s' % (r['id'], r['verdict'], r['why'][:120]))
            bad = [r for r in neg if r['verdict'] != 'FAIL']
            if bad:
                print('  ⇒ %d/%d 条没被judged 成 FAIL ⇒ **裁判没有区分力**，通过率作废。退出码 3。'
                      % (len(bad), len(neg)))
                json.dump({'selftest': st, 'negctl': neg},
                          open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
                return 3
            print('  ⇒ %d/%d 全部判红 ⇒ 裁判有区分力' % (len(neg), len(neg)))

        # ── 逐条判 ──────────────────────────────────────────────────
        results = []
        # S571 carry 表：同一 (model,row,param) 的 state_set 连做时沿用上一条 after
        _s571_carry = {}
        print('\n[规格判决]')
        # ★ S1076（审核 P0-1）：**进循环前先钉一个 done=0 的 ckpt**
        #   否则死在第 N 条之前（N = --ckpt-every）会留下零产物，
        #   与「正常完成」不可区分（run1 实测：死在第 33 条、N=40 ⇒ 什么都没留）
        _consec = 0
        _fuse = False
        _CKTMP = os.path.abspath(a.out) + '.ckpt.json'
        try:
            with open(_CKTMP, 'w', encoding='utf-8') as _f0:
                json.dump({'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
                           'done': _skip, 'of': _skip + len(specs),
                           'counts': {}, 'rows': [], 'boot': True}, _f0,
                          ensure_ascii=False)
            with open(os.path.abspath(a.out) + '.progress', 'w',
                      encoding='utf-8') as _f1:
                _f1.write('BOOT %d/%d\n' % (_skip, _skip + len(specs)))
        except Exception:
            pass
        for k, s in enumerate(specs, 1):
            fn = RUNNERS.get(s['type'])
            if not fn:
                results.append(dict(id=s['id'], type=s['type'], verdict='SKIP',
                                    why='无执行器（%s）' % s['type']))
                continue
            pref = dict(id=s['id'], type=s['type'], kind_label=s.get('kind_label'),
                        source_row_id=s.get('source_row_id'),
                        truth=s.get('truth'),
                        confounder=s.get('confounder'),
                        expect=s.get('expect'),
                        # S540 每条记录必须带 model —— 否则输出里恒 None，
                        #      分析时会误判成"unknown model ⇒ 查错表"（本轮踩到）
                        model=s.get('model'),
                        trigger=s.get('trigger') or s.get('input'))
            try:
                if s['type'] in ('state_set', 'no_param_write'):
                    # ═══ 🔴 S571 同一 (model,row,param) 的 state_set **按序连做** ═══
                    # ## 为什么（决定性实测）
                    # ```
                    # 真源相对语义 = `parameterTargetValue + delta`，而 parameterTargetValue
                    # 是**上一条动作留下的目标值**（玩家先点 A 再点 B）。
                    # eval 每条都 goto_idle 归 0 ⇒ baseline 恒 0 ⇒ 期望算错。
                    #
                    # 实测 beilaosenlin_2/dxbz4 change=[[touch_drag3,+1],[touch_idle18,-1]]：
                    #   touch_drag3  v 0→1  got=1  ✅
                    #   touch_idle18 v 1→0  got=0  ✅  ← **依赖上一条刚写的 1**
                    #   而 eval 归零后 want=abs(0-1)=1 ⇒ 报 FAIL，**但产品是对的**
                    # ```
                    # ⇒ 后续触发组沿用上一条的 after 作为 baseline
                    _ck = None
                    if s['type'] == 'state_set':
                        _i567 = s.get('input') or {}
                        _ck = (str(s.get('model') or ''),
                               str(s.get('source_row_id') or ''),
                               str(_i567.get('param') or ''))
                    # S572 撤销 carry（实测它让 81.0% 降到 69.6%：跨触发组复用 baseline 是错的）
                    # ═══ 🔴 S630 修一个真 bug ═══
                    # ## 缺陷（S629 抽样实测）
                    # ```
                    # B-NOPARAM-067/068  ERROR:
                    #   run_no_param_write() got an unexpected keyword argument 'carry'
                    # ⇒ 上面那条 if 覆盖 ('state_set','no_param_write') **两种类型**，
                    #   但我无条件传 carry= ⇒ no_param_write 的签名没有它 ⇒ TypeError ⇒ ERROR
                    # ⇒ **这是我的 bug，把 no_param_write 全变成 ERROR**
                    # ```
                    # ## 修法：只有 state_set 传 carry
                    if s['type'] == 'state_set':
                        r = fn(ob, s, idle_set, a.state_wait, a.state_timeout,
                               carry=None)
                    else:
                        r = fn(ob, s, idle_set, a.state_wait, a.state_timeout)
                    if _ck and r.get('verdict') not in ('ERROR',):
                        _aft = (r.get('observed') or {}).get('after')
                        if _aft is not None:
                            _s571_carry[_ck] = _aft
                else:
                    r = fn(ob, s, idle_set)
            except Exception as e:  # noqa: BLE001
                r = dict(verdict='ERROR', why='执行异常：%s' % str(e)[:160], observed={})
            # ═══ 🔴 S604 依赖「未实现功能」的规格 ⇒ 标 KNOWN_UNIMPL，不进通过率 ═══
            # ## 为什么
            # ```
            # `listener_data.change` 通道因 `execL` 缺陷从未写入（详见 PROJECT_STATUS 2.10.1）
            # ⇒ 依赖它的规格测的是**不存在的功能**
            # ⇒ 它们即使"通过"也是靠 captureActionState + 曲线，不是靠功能本身
            # ⇒ 必须单列，否则通过率会让人误以为功能正常
            # ```
            if s.get('known_unimplemented'):
                r['known_unimpl'] = True
                r['unimpl_reason'] = s.get('unimpl_reason')
                if r.get('verdict') == 'PASS':
                    r['verdict_orig'] = 'PASS'
                    r['verdict'] = 'KNOWN_UNIMPL_PASS'
                elif r.get('verdict') == 'FAIL':
                    r['verdict_orig'] = 'FAIL'
                    r['verdict'] = 'KNOWN_UNIMPL_FAIL'
                else:
                    r['verdict_orig'] = r.get('verdict')
                    r['verdict'] = 'KNOWN_UNIMPL'
            r.update(pref)
            results.append(r)
            if _fuse:
                break
            # ★ S1077：连续失败熔断 —— 实测 Chrome 在第 56 条死后空转了 2333 条
            _mce = int(getattr(a, "max_consec_err", 8) or 0)
            if _mce and r.get("verdict") == "ERROR":
                _consec += 1
                if _consec >= _mce:
                    print("\n[熔断] 连续 %d 条 ERROR ⇒ 判定为仪器失效（Chrome/CDP 死）"
                          "，在第 %d / %d 条处中止（最后错误：%s）"
                          % (_consec, len(results), _skip + len(specs),
                             (r.get("why") or "")[:80]))
                    print("[熔断] 这不是产品结论；请检查 Chrome 存活后 --resume 续跑")
                    _fuse = True
            else:
                _consec = 0
            # ★ S1072：每 N 条落一次 checkpoint（长跑断在中途可判定跑到第几条）
            _ckpt_n = int(getattr(a, "ckpt_every", 50) or 0)
            if _ckpt_n and (len(results) % _ckpt_n == 0):
                try:
                    _ck = {}
                    for _r in results:
                        _v = _r.get("verdict", "?")
                        _ck[_v] = _ck.get(_v, 0) + 1
                    _p = os.path.abspath(a.out) + ".ckpt.json"
                    _tmp = _p + ".tmp"
                    with open(_tmp, "w", encoding="utf-8") as _f:
                        json.dump({"at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                   "done": _skip + len(results), "of": _skip + len(specs),
                                   "counts": _ck, "rows": results},
                                  _f, ensure_ascii=False)
                    os.replace(_tmp, _p)
                    with open(os.path.abspath(a.out) + ".progress", "w",
                              encoding="utf-8") as _f2:
                        _f2.write("%d/%d %s\n" % (len(results), len(specs),
                                                 json.dumps(_ck, ensure_ascii=False)))
                except Exception:
                    pass
            print('  %3d/%3d %-18s %-10s %s' % (k, len(specs), s['id'], r['verdict'],
                                                (r.get('why') or '')[:110]))

        # ── 汇总 ────────────────────────────────────────────────────
        # ═══ 🔴🔴 2026-11-11 S1056（审核第二十二轮 P0-3）：分母必须含 CONFOUNDED/ERROR ═══
        # ## 缺陷
        # ```
        # PLAN_live2d_v2:282 修正 2②：PASS+FAIL+CONFOUNDED+ERROR == 分母
        # 而旧代码 `judged = [PASS, FAIL]` ⇒ CONFOUNDED/ERROR **被排除出分母**
        # ⇒ 一份 90% CONFOUNDED 的表能报到 100%
        # ⇒ 实测差 1.8 倍：报 65.9%(29/44) vs 诚实 36.3%(29/80)
        # ```
        conf = [r for r in results if r['verdict'] == 'CONFOUNDED']
        errs = [r for r in results if r['verdict'] == 'ERROR']
        judged = [r for r in results
                  if r['verdict'] in ('PASS', 'FAIL', 'CONFOUNDED', 'ERROR')]
        passed = [r for r in judged if r['verdict'] == 'PASS']
        failed = [r for r in judged if r['verdict'] == 'FAIL']
        # ═══ 🔴 S605 依赖「未实现功能」的条目单列，不进通过率 ═══
        # ## 为什么（审核裁决）
        # ```
        # `listener_data.change` 通道因 execL 缺陷从未写入 ⇒ 依赖它的规格
        # 测的是**不存在的功能** ⇒ 它们的"通过"靠 captureActionState + 曲线，
        # 不是靠功能本身 ⇒ 混进通过率会让人误以为功能正常
        # ```
        ku_pass = [r for r in results if r['verdict'] == 'KNOWN_UNIMPL_PASS']
        ku_fail = [r for r in results if r['verdict'] == 'KNOWN_UNIMPL_FAIL']
        ku_other = [r for r in results if r['verdict'] == 'KNOWN_UNIMPL']
        by = {}
        for r in results:
            d = by.setdefault(r['type'], {'PASS': 0, 'FAIL': 0, 'CONFOUNDED': 0,
                                          'ERROR': 0, 'SKIP': 0,
                                          'NO_DISCRIMINATION': 0,
                                          'KNOWN_UNIMPL_PASS': 0,
                                          'KNOWN_UNIMPL_FAIL': 0,
                                          'KNOWN_UNIMPL': 0})
            d[r['verdict']] = d.get(r['verdict'], 0) + 1
        rate = (100.0 * len(passed) / len(judged)) if judged else 0.0

        # ═══ 🔴 S855 落地 PLAN 修正 2 的三条闸门（审核报告 3 指出：文档写了、代码没实现）═══
        # ## 为什么必须有（这是「分母造假」的机械防线）
        # ```
        # PLAN 第 6 部分·修正 2 原文：
        #   ① 分母 == 全库可判条数
        #   ② PASS+FAIL+CONFOUNDED+ERROR == 分母（不许有「未评估」静默消失）
        #   ③ 任一条未评估 ⇒ rc=3，**不输出任何通过率数字**
        #
        # 而原代码：rate = passed / judged，judged 只含 PASS+FAIL
        # ⇒ 只要全集里出现 SKIP，分母就悄悄变小，且**不报警**
        # ⇒ 这正是上一轮「谎报全库 100%」的同族机制
        # ```
        # ## 实测触发场景（审核给的）
        # ```
        # state_set_by_zone 类型**没有 runner** ⇒ 全部走 SKIP 分支
        # 400 条分层抽样里放了 18 条 ⇒ 它们静默消失在分母外
        # ```
        skips = [r for r in results if r['verdict'] == 'SKIP']
        nd = [r for r in results if r['verdict'] == 'NO_DISCRIMINATION']
        _n_ku = len(ku_pass) + len(ku_fail) + len(ku_other)
        _sum4 = len(passed) + len(failed) + len(conf) + len(errs)
        gate_ok = True
        print('\n' + '─' * 78)
        print('[PLAN 修正 2 闸门]')
        # 闸门 ②：五类必须覆盖全集（SKIP 单列，不许静默消失）
        _total_covered = _sum4 + len(skips) + len(nd) + _n_ku
        # ★ S1062（审核 P0-3）：还要跟**读盘全量** `doc['specs']` 比 ——
        #    否则 `--limit / --types / --exclude-types` 都能缩 results，
        #    闸门② 仍印"✓ 覆盖全集"（分母造假防线被任何过滤开关绕过）
        _spec_total = len(doc['specs'])
        _flags = []
        if getattr(a, 'types', ''):
            _flags.append('--types=%s' % a.types)
        if getattr(a, 'limit', 0):
            _flags.append('--limit=%s' % a.limit)
        if getattr(a, 'exclude_types', ''):
            _flags.append('--exclude-types=%s' % a.exclude_types)
        if len(results) != _spec_total:
            print('  ⚠️ 本轮只评估了 %d / %d 条（过滤生效：%s）⇒ **这不是全库数字**'
                  % (len(results), _spec_total, _flags or '无'))
        if _total_covered != len(results):
            # S862 失败分支也必须把 nd 列出来
            # （否则看日志会以为"五类数目对不上"，实际是忘了把 nd 加进并集）
            print('  ✗ 闸门②失败：PASS=%d + FAIL=%d + CONF=%d + ERR=%d + ND=%d + SKIP=%d '
                  '+ KU=%d = %d ≠ total=%d'
                  % (len(passed), len(failed), len(conf), len(errs),
                     len(nd), len(skips), _n_ku, _total_covered, len(results)))
            gate_ok = False
        else:
            print('  ✓ 闸门② 六类覆盖全集（PASS %d + FAIL %d + CONF %d + ERR %d + ND %d '
                  '+ SKIP %d + KU %d = %d）'
                  % (len(passed), len(failed), len(conf), len(errs),
                     len(nd), len(skips), _n_ku, len(results)))
        # 闸门 ③：有 SKIP 或 NO_DISCRIMINATION ⇒ 不输出通过率，rc=3
        # ⚠️ NO_DISCRIMINATION 同样会让「通过率」失真：既不是 PASS 也不是 FAIL
        #    ⇒ 算进分母是造假，排除出分母是缩小分母 ⇒ 正确做法是**不输出通过率**
        if nd:
            print('  ⚠️ %d 条 **NO_DISCRIMINATION**（曲线可解释观测值，结构上不可判）'
                  % len(nd))
            for r in nd[:4]:
                print('      %-18s nature=%s' % (r.get('id'),
                      (r.get('observed') or {}).get('nature')))
        if skips:
            print('  ✗ 闸门③失败：%d 条**未评估**（SKIP）⇒ 通过率作废' % len(skips))
            for r in skips[:6]:
                print('      %-18s %s' % (r.get('id'), (r.get('why') or '')[:52]))
            if len(skips) > 6:
                print('      …另 %d 条' % (len(skips) - 6))
            pass
        # ★ S1060（审核第二十三轮 P0-1）：**不允许任何"分项通过率"出口**
        #   PLAN:283 是"任一条未评估 ⇒ rc=3，不输出**任何**通过率数字"
        #   ND 现在应已被删短路消灭；若还剩 ND ⇒ 说明还有别的短路没删 ⇒ 必须拦
        if skips or nd:
            print('  ✗ 闸门③失败：%d 条未评估（SKIP %d / ND %d）⇒ 通过率作废、rc=3'
                  % (len(skips) + len(nd), len(skips), len(nd)))
            for r in (skips + nd)[:6]:
                print('      %-18s %s' % (r.get('id'), (r.get('why') or '')[:80]))
            gate_ok = False
        else:
            print('  ✓ 闸门③ 无 SKIP / 无 ND（全集都已评估且判据有效）')
        if not gate_ok:
            rate = None
        print('─' * 78)

        print('\n' + '=' * 78)
        if rate is None:
            # S855 闸门③ 触发：有未评估条目 ⇒ 按 PLAN 修正 2，**不许输出通过率**
            print('**通过率：不输出**（存在未评估条目，见上方闸门③）')
            print('   仅列出可判部分：PASS %d / FAIL %d / CONFOUNDED %d / ERROR %d'
                  % (len(passed), len(failed), len(conf), len(errs)))
        else:
            _is_full = (len(results) == _spec_total)
            print('**%s通过率 %.1f%%（%d/%d）** —— 分母 = PASS+FAIL+CONFOUNDED+ERROR'
                  '（不含 KNOWN_UNIMPL）'
                  % ('全库' if _is_full else '分项⚠️',
                     rate, len(passed), len(judged)))
            if not _is_full:
                print('   ⚠️ **这不是全库数字**：本轮 %d / 全库 %d 条；过滤：%s'
                      % (len(results), _spec_total, _flags or '无'))
                print('   ⚠️ 引用时必须带这三项，否则读者会当成全库')
        n_ku = len(ku_pass) + len(ku_fail) + len(ku_other)
        if n_ku:
            print('⚠️ 另有 %d 条测的是**未实现功能**（单列，不计入通过率）：' % n_ku)
            print('     KNOWN_UNIMPL_PASS %d（表观通过，实际靠其他机制）'
                  % len(ku_pass))
            print('     KNOWN_UNIMPL_FAIL %d / KNOWN_UNIMPL %d（无法判定）'
                  % (len(ku_fail), len(ku_other))
                  )
            _ku_any = (ku_pass + ku_fail + ku_other)
            _ku_reason = ''
            if _ku_any:
                _ku_reason = (str(_ku_any[0].get('unimpl_reason') or ''))[:90]
            print('     原因: %s' % _ku_reason)
        for t, d in sorted(by.items()):
            print('  %-14s PASS %-3d FAIL %-3d CONF %-3d ERR %-3d | UNIMPL(p/f/-) %d/%d/%d'
                  % (t, d['PASS'], d['FAIL'], d['CONFOUNDED'], d['ERROR'],
                     d['KNOWN_UNIMPL_PASS'], d['KNOWN_UNIMPL_FAIL'],
                     d['KNOWN_UNIMPL']))
        if failed:
            print('\n真缺口（FAIL）：')
            for r in failed:
                print('  %-18s %s' % (r['id'], r['why']))
        if conf:
            print('\n不可归因（CONFOUNDED，**不计入通过率**）：')
            for r in conf:
                print('  %-18s %s' % (r['id'], r['why'][:140]))
        # ★ S1062（审核 P0-4）：**ERROR 不许当绿**
        #   `.diag/spec_zone22.json`（22 条全 ERROR）曾得 gate.ok=true / rc=0
        #   ⇒ 仪器全坏也能过闸门（判据恒绿）
        if errs:
            gate_ok = False
            print('\n前置条件未建立（ERROR，同样不计入）：')
            for r in errs:
                print('  %-18s %s' % (r['id'], r['why'][:140]))

        rep = {
            '_doc': ['本文件由 eval_behavior_spec.py 生成：真源规格 → 产品入口 → 观测 → 判决。',
                     'PASS/FAIL 计入通过率；CONFOUNDED/ERROR 单列，不许静默算成通过。'],
            'meta': {
                     'spec_total': _spec_total,
                     'evaluated': len(results),
                     'filters': _flags,
                     'excluded_types': _excluded_types,
                     'n_excluded': _n_excluded,
                     'spec_file': a.spec, 'url': a.url,
                     'model': doc.get('meta', {}).get('model'),
                     'ran_at': time.strftime('%Y-%m-%dT%H:%M:%S'), 'state_wait': a.state_wait,
                     'fps': round(fps, 1), 'idle_set': idle_set,
                     'elapsed_s': round(time.time() - t0, 1)},
            'selftest': st,
            'negctl': neg,
            'summary': {'total': len(results), 'judged': len(judged),
                        'pass': len(passed), 'fail': len(failed),
                        'confounded': len(conf), 'error': len(errs),
                        'no_discrimination': len(nd),
                        'skip': len(skips),
                        # S855 闸门③：有 SKIP ⇒ pass_rate 记 None（JSON null），
                        # 不许落一个看起来正常的数字
                        'pass_rate': (round(rate, 1) if rate is not None else None),
                        'gate_plan_fix2': {'ok': gate_ok, 'n_skip': len(skips),
                                            'spec_total': _spec_total,
                                            'evaluated': len(results),
                                            'filters': _flags,
            'excluded_types': sorted(_ex) if '_ex' in dir() else [],
            'n_excluded': _cut if '_cut' in dir() else 0,
                                           'n_total': len(results)},
                        'by_type': by},
            'results': results,
        }
        os.makedirs(os.path.dirname(a.out), exist_ok=True)
        json.dump(rep, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('\n→ %s（%.1fs）' % (a.out, time.time() - t0))
        # ★ S1073：正常完成 ⇒ 删 ckpt/progress
        #   三分法判据：正常完成 = 无 .ckpt.json；断在中途 = 有 .ckpt.json 且 done < of
        for _suf in (".ckpt.json", ".progress"):
            try:
                os.remove(os.path.abspath(a.out) + _suf)
            except Exception:
                pass
        # ★ S1061（审核 P0-4）：**ERROR 不许当绿**
    #   `.diag/spec_zone22.json`（22 条全 ERROR）曾得到 gate.ok=true / rc=0
    #   ⇒ 仪器全坏也能过闸门 = 判据恒绿
    # S855 退出码：闸门失败（有未评估）优先于 FAIL
        # ⇒ 3 表示"结果不可作为通过率使用"，1 表示"评估完整但有真缺口"
        if not gate_ok:
            print('退出码 3：PLAN 修正 2 闸门未过 ⇒ 本文件不含可信通过率')
            return 3
        return 0 if not failed else 1
    finally:
        try:
            pg.close()
        except Exception:  # noqa: BLE001
            pass


if __name__ == '__main__':
    sys.exit(main())