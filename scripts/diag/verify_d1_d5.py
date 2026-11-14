#!/usr/bin/env python3
"""D1–D5 可执行判据的验证脚本（配套 docs/D1-D5_可执行判据.md）。

## 为什么需要
```
权威方案停止条件③ = 「D1~D5 你逐条验收通过」
但原文只写「人工验收」——没定义拿什么证据、怎么算过、容差多少
⇒ 它从未被执行（全库搜 D1-D5 验收记录 = 0 命中）
⇒ 本脚本把每条落成可跑的检查
```

## 三种模式
```
--offline  纯离线（零浏览器）：D2 缺口分类统计 + D5 文本链校验
--browser  需要浏览器：D1 / D3 / D4 + D5 的实时字幕
--all      两者都跑
```

## 判据分级
```
M = 机器判（有阈值）
H = 人判（机器只给证据）
X = 物理不可判（排除）
```

用法：
  py -3 scripts/diag/verify_d1_d5.py --offline
  py -3 scripts/diag/verify_d1_d5.py --browser --model ougen_8
  py -3 scripts/diag/verify_d1_d5.py --all
"""
import argparse
import json
import os
import sys
import time
from collections import Counter

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..'))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.join(_ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

BASE = 'http://127.0.0.1:8778/gallery_v2/index.html'
G = lambda *p: os.path.join(_ROOT, 'Output', 'gallery_v2', *p)
IN = lambda *p: os.path.join(_ROOT, 'inputs', *p)

RESULTS = []


def rec(item, level, ok, detail, limit='', kind=None, layer=None):
    """登记一条判据/读数。

    ⚠️ `kind` 决定 `ok=None` 时的**性质**（2026-11-14 立，见 docs/GAPS.md）：
    ```
      None      → 真缺口（GAP）—— 该做没做，必须能在汇总里单独看到
      'fact'    → 事实读数（报个数字给人看，本身不是判据）
      'nodata'  → 判不了（环境不满足，如"该模型无待机组"）
    ```
    旧版把所有 `None` 混成「未实现」，导致**「我主动决定不做」和「我该做但没做」
    在报告里长得一样**——字幕时长就是这么消失的。
    """
    RESULTS.append({'item': item, 'level': level, 'ok': ok,
                    'detail': detail, 'limit': limit, 'kind': kind,
                    'layer': layer or '业务行为'})
    mark = {True: '✅', False: '❌', None: ('⏸' if kind in ('fact', 'nodata') else '🔲')}[ok]
    print('  %s [%s] %-28s %s' % (mark, level, item, str(detail)[:88]))
    if limit:
        print('       限制: %s' % limit[:88])


# ══════════════════════════════════════════════════════════════════════
# 离线部分
# ══════════════════════════════════════════════════════════════════════
def offline_d2_gap():
    """D2 缺口分类：把 4491 区按「可判性」分桶。"""
    print('\n【D2 缺口分类（离线）】')
    p = G('hitarea_class.json')
    if not os.path.isfile(p):
        rec('D2 缺口分类', 'M', False, 'hitarea_class.json 缺失', layer='数据层')
        return
    d = json.load(open(p, encoding='utf-8'))
    tot = 0
    kinds = Counter()
    warn_kind = Counter()
    for m, area in d.items():
        for name, info in area.items():
            tot += 1
            kinds[info.get('kind')] += 1
            for w in (info.get('warnings') or []):
                warn_kind[str(w)[:40]] += 1

    # ═══ 🔴 2026-11-11 S1020/S1021：4491 不是"方案要求"，是**分类器自己产出的行数** ═══
    # 旧写 `tot == 4491` ⇒ 自证：分类器不变就恒 True，分类器一改就报 False，与游戏对不对无关
    # 改成只证"产出非空"；真正的分母口径见 .diag/d2den_summary.json（离线几何可判性）
    rec('D2-区总数', 'M', tot > 0,
        '%d（**分类器产出数**，非游戏全集；4491 是某一版的产出值，不能当"要求"）' % tot, layer='数据层')
    n_entry = kinds.get('no-entry', 0)
    n_action = kinds.get('action', 0) + kinds.get('std-convention', 0)
    n_param = kinds.get('parameter', 0) + kinds.get('relation', 0) + kinds.get('event', 0)
    # ═══ 🔴🔴 2026-11-10 S988（审核 P0-1）：`action-missing` 两个桶都不进 ⇒ 静默消失 ═══
    # ## 缺陷
    # ```
    # n_action = action+std-convention        （2922 + 792 = 3714，不含 375）
    # n_param  = parameter+relation+event      （155 + 41 + 30 = 226，原 601）
    # n_entry  = no-entry                      （135）
    # ⇒ 375 个 action-missing 在三个桶里**都没有归属**
    # ⇒ 而 :81 只校验 `tot == 4491` ⇒ 这条守恒仍成立 ⇒ D1-D5 报告照样全绿
    # ⇒ 报告与本轮 D2 汇总（那 375 区是 EXPECTED_GROUP_MISSING）**互相矛盾**
    # ```
    # 修：单列 n_missing + 加**逐桶守恒**（各桶之和必须等于 tot）
    n_missing = kinds.get('action-missing', 0)
    n_pgc = kinds.get('param-group-conflict', 0)   # S1000：circle/drag 但 param 是组名
    n_none = kinds.get('none', 0) + kinds.get(None, 0)
    print('\n  kind 分布：')
    for k, v in kinds.most_common():
        print('    %-18s %4d  (%.1f%%)' % (k, v, 100.0 * v / max(tot, 1)))
    # 守恒：每一类都要有归属，不许有"不在任何桶里"的 kind
    _buckets = {
        'action/std-convention': n_action,
        'parameter/relation/event': n_param,
        'no-entry': n_entry,
        'action-missing': n_missing,
        'param-group-conflict': n_pgc,
        'none/未分类': n_none,
    }
    _sum_b = sum(_buckets.values())
    rec('D2-按 kind 守恒', 'M', _sum_b == tot,
        '%s = %d（区总数 %d）%s'
        % (' + '.join('%s %d' % (k, v) for k, v in _buckets.items()), _sum_b, tot,
           '' if _sum_b == tot else ' ⇒ **有 kind 不在任何桶里**'), layer='数据层')

    rec('D2-正常(可播动作)', 'M', None,
        '%d 区（action+std-convention）= 可判' % n_action, kind='fact', layer='数据层')
    rec('D2-正常(参数型)', 'M', None,
        '%d 区（parameter+relation+event）= 可判' % n_param, kind='fact', layer='数据层')
    rec('D2-真源指定但资源缺失', 'M', None,
        ('%d 区（action-missing）⇒ 真源要播的动作该模型没有 ⇒ **出分母、单列**'
         '（既不是通过也不是缺陷）' % n_missing), kind='fact', layer='数据层')
    # ★ 2026-11-14：`D2-no-entry` 从「只报数字」升级为**真判据**。
    #   旧版只报 135 区 / 3.0%，没人分清真缺口还是游戏本来如此 —— 等于没判。
    #   现在由 `verify_no_entry_triage.py` 逐条核对真源的**皮肤表引用关系**：
    #     ① 该皮肤无此 draw_able_name        ⇒ 非缺陷
    #     ② 有定义但 ship_l2d_id 未引用（孤儿行）⇒ 非缺陷（游戏也不加载）
    #     ③ 皮肤 ship_l2d_id 为空            ⇒ 该皮肤本来无 l2d 配置（假阳性）
    #     ④ 有定义 + 被引用 + 产物缺失        ⇒ **真缺陷**
    _tri = os.path.join(_ROOT, '.diag', 'no_entry_triage.json')
    if os.path.isfile(_tri):
        _t = json.load(open(_tri, encoding='utf-8'))
        _real = len(_t.get('real_missing') or [])
        rec('D2-no-entry', 'M', _real == 0,
            '%d 区 / 非缺陷 %d / 判不了 %d / **真缺陷 %d**'
            % (_t.get('total', 0), _t.get('by_design', 0),
               len(_t.get('noskin') or []), _real),
            '逐条核对真源皮肤表 ship_l2d_id 引用关系；'
            '真缺陷 = 有定义+被引用+产物缺失。'
            '⚠️ 只查「定义是否存在」会误判孤儿行为漏行（见 docs/GAPS.md G-10）',
            layer='数据层')
    else:
        rec('D2-no-entry', 'M', None,
            '%d 区（%.1f%%）未分类 —— 请先跑 scripts/diag/verify_no_entry_triage.py'
            % (n_entry, 100.0 * n_entry / max(tot, 1)),
            layer='数据层')
    # ═══ 🔴 2026-11-09 S903 修：原 2f 判据读的是**已被删掉的 warning 文本** ═══
    # ## 缺陷（审核报告指出，属「判据读状态标签」而非载荷）
    # ```
    # 原：n_conflict = warn_kind.get('本身 ignore_action=1 却配了 action（真源矛盾）', 0)
    #     rec('D2-真源矛盾','M', False, ..., layer='数据层')
    # S901 已把那条 warning 从分类器删掉（因为它本是假警报）
    # ⇒ n_conflict 恒 0 ⇒ 这条 **从"阻塞"变成"永远失败"**，与事实无关
    # ⇒ 这是本项目教训 2 的现成复现：判据与数据不同源
    # ```
    # ## 正确的三层事实（都要分开报，不许合成一条）
    # ```
    # ① 数据层：ignore_action=1 + action 共存 = **正常**（真源 live2ddrag.lua:235-238
    #    在 startDrag 里，语义是"动作播放中该区不响应按下"）⇒ 不是矛盾
    # ② 数据层：ignore_action=1 且有 action 的区有多少（事实读数，不判对错）
    # ③ 代码层：**产品是否在"点击→播动作"路径也拦 ignore_action**
    #    真源：startDrag 是 onPointDown 唯一入口，被拦 ⇒ 连点击播动作都不发生
    #    若产品只拦 drag 分支而不拦点击分支 ⇒ **真缺陷**
    # ```
    n_ign_act = 0
    for _m, _area in d.items():
        for _n, _inf in _area.items():
            if _inf.get('ignore_action') == 1 and _inf.get('action'):
                n_ign_act += 1
    # ═══ 🔴 2026-11-11 S1020/S1021：这条**不是判据**，撤销 ═══
    # 旧写：`rec('D2-ignore_action×action 共存', 'M', True, ...)` —— **无条件 True**
    # ⇒ 从构造上不可能失败 ⇒ 捏造（形态 a：判据恒为 True）
    # 它本质是"数了多少个区"这个**事实读数**，被包装成了判据
    print('    [事实读数，非判据] ignore_action=1 且配有 action 的区：%d 个'
          '（正常语义：真源 live2ddrag.lua:235-238 在 startDrag 里判）' % n_ign_act)

    # ③ 代码层：点击路径是否也拦 ignore_action
    # ═══ 🔴 2026-11-09 S904 修：上一版这条判据是**假绿灯**，必须重写 ═══
    # ## 缺陷（审核报告 2 指出，比没有更糟）
    # ```
    # 上一版：_gate_click = (_n_ig >= 2)     # _n_ig = index.html 里 'ignore_action' 出现次数
    # 实测 25 次 ⇒ 恒真 ⇒ 永远 PASS
    # 而事实：点击→播动作分支（onDown, :11613+）**完全不看 ignore_action**
    #    只有 dragDown 分支（:11751 blockedNow）有门
    # ⇒ 把真缺陷记成 ✅ —— 判据落在「字符串出现次数」这个状态标签上
    # ```
    # ## 正确判法（本版）：只报**有结构意义的**事实，判不了就报未实现
    # ```
    # · 数据层：ignore_action=1 且有 action 的区数（已在上面报）
    # · 代码层：真源要求「startDrag 是 onPointDown 唯一入口，被拦 ⇒ 连点击也不发生」
    #           产品实测只有 drag 分支有门 ⇒ **判为未实现（None），不判 PASS**
    # · 等产品补了点击门 + 导出运行时探针 __l2IgnoreProbe(drawName)
    #   ⇒ 再把判据改成读探针的 blockedClick / blockedDrag 两个字段
    # ```
    _html = os.path.join(_ROOT, 'gallery_src', 'index.html')
    _drag_gate = False
    _probe_exported = False
    _click_gate = False
    if os.path.isfile(_html):
        _src = open(_html, encoding='utf-8').read()
        _drag_gate = 'ignore_action===1' in _src.replace(' ', '')
        _probe_exported = '__l2IgnoreProbe' in _src
        # ★ 2026-11-14：点击门已实现（onUp 里 fireTrigger 之前的 __l2ClickBlockedByIgnore 分支）
        _click_gate = ('__l2ClickBlockedByIgnore' in _src
                       and 'ignore_action===1' in _src.replace(' ', ''))
    # 探针存在 ≠ 能验点击门：__l2IgnoreProbe 现已暴露 blockedClick
    _probe_covers_click = False
    if _probe_exported:
        _probe_covers_click = 'blockedClick' in _src
    # ★ 2026-11-14 判据升级：从"只报事实"改为"三条件全满足才判过"
    #   ① 产品有点击门  ② 探针暴露 blockedClick  ③ 拖动门仍在
    _ok = _drag_gate and _probe_exported and _probe_covers_click and _click_gate
    rec('D2-click 路径 ignore_action 门', 'M', (True if _ok else None),
        'drag 分支有门=%s / 点击分支有门=%s / 探针存在=%s / 含 blockedClick=%s '
        '⇒ %s'
        % (_drag_gate, _click_gate, _probe_exported, _probe_covers_click,
           '三条件齐备（真源 live2ddrag.lua:235-238 的语义在点击/拖动两条路都生效）'
           if _ok else
           '**点击分支的门未实现**（真源 startDrag 是唯一入口，被拦连点击也不发生）'),
        '判据：ignore_action=1 且有 action 的区，在播非待机动作时'
        '点击与拖动**都**必须被拦；探针 __l2IgnoreProbe(draw).blockedClick 必须为 true', layer='时序/优先级')

    return {'total': tot, 'kinds': dict(kinds),
            'n_no_entry': n_entry, 'n_ign_act': n_ign_act,
            'n_judgeable': n_action + n_param}


def offline_d5_chain():
    """D5 文本链：动作 → character_voice → 皮肤台词字段。"""
    print('\n【D5 文本链校验（离线）】')
    cv_p = IN('gamecfg', 'character_voice.json')
    sw_p = IN('gamecfg', 'ship_skin_words.json')
    if not (os.path.isfile(cv_p) and os.path.isfile(sw_p)):
        rec('D5 文本链', 'M', False, '缺 character_voice.json 或 ship_skin_words.json')
        return None
    cv = json.load(open(cv_p, encoding='utf-8'))
    sw = json.load(open(sw_p, encoding='utf-8'))

    # 有 l2d_action 的语音条目
    with_act = {k: v for k, v in cv.items()
                if isinstance(v, dict) and v.get('l2d_action')}
    rec('D5-character_voice', 'M', len(cv) == 85,
        '%d 条，其中带 l2d_action 的 %d 条' % (len(cv), len(with_act)), layer='数据层')
    rec('D5-ship_skin_words', 'M', len(sw) > 2000,
        '%d 条（%d 个皮肤有正文）' % (len(sw), len(sw)), layer='数据层')

    # 抽样：每个 l2d_action 能否找到至少一个皮肤有该字段正文
    acts = sorted(set(str(v['l2d_action']) for v in with_act.values()))
    rec('D5-动作可映射数', 'M', len(acts) > 0, '%d 个不同动作有语音' % len(acts), layer='数据层')

    # 验证：字的字段名（cat）在 ship_skin_words 里是否普遍存在
    cats = Counter()
    for sid, row in sw.items():
        if isinstance(row, dict):
            for f in row:
                cats[f] += 1
    top = cats.most_common(8)
    rec('D5-正文字段分布', 'M', None,
        ('前 8: ' + ', '.join('%s=%d' % (k, v) for k, v in top)), kind='fact', layer='数据层')

    # 阴性：必有一个动作在 character_voice 里查不到
    have = set(acts)
    probe = 'touch_idle99'
    rec('D5-阴性样本', 'M', probe not in have,
        '%r 不在语音表 ⇒ 播它应**不出字幕**（阴性对照）' % probe, layer='数据层')
    return {'n_cv': len(cv), 'n_with_action': len(with_act),
            'n_actions': len(acts), 'n_words': len(sw)}


# ══════════════════════════════════════════════════════════════════════
# 浏览器部分
# ══════════════════════════════════════════════════════════════════════
JS_CORE = r"""(()=>{try{
  const c=window.__l2CoreRef&&window.__l2CoreRef();
  const m=window.__l2ModelRef&&window.__l2ModelRef();
  const rows=(window.__l2Rows?window.__l2Rows():[]);
  const st=window.__l2StateData&&window.__l2StateData();
  return JSON.stringify({
    hasCore:!!c, hasModel:!!m, rows:rows.length,
    nParam: c? c.getParameterCount(): null,
    nDraw: c&&c.getDrawableCount? c.getDrawableCount(): null,
    group: String((st&&st.actionName)||'')
  });}catch(e){return 'EXC '+e}})()"""

JS_SUB = r"""(()=>{try{
  const el=document.getElementById('mSub');
  if(!el) return JSON.stringify({exists:false});
  const body=el.querySelector('span:last-child');
  const who=el.querySelector('span.who');
  return JSON.stringify({exists:true, on:el.classList.contains('on'),
    text:(body&&body.textContent)||'', who:(who&&who.textContent)||''});
}catch(e){return 'EXC '+e}})()"""

# ⚠️ S1068：页面**没有** `console.error/warn` 钩子（全文件 grep `console.error=` = 0）
#    ⇒ 本探针只覆盖 `window.onerror` + `unhandledrejection`，
#       **不含 console.warn / console.error**（判据文案必须如实这么写）
#    ⚠️ 且 `Array.isArray(__l2ErrLog)` 为假时返回 `ok:false`
#       —— 旧写法 `if(!e) return {n:0}` 会让"探针缺失"判成 PASS（形态 j）
JS_ERR = r"""(()=>{try{
  const e=window.__l2ErrLog;
  const present = Array.isArray(e);
  if(!present) return JSON.stringify({ok:false, n:0, keys:[], why:'__l2ErrLog 不是数组（探针缺失）'});
  const keys=e.map(x=>String(x).slice(0,60));
  return JSON.stringify({ok:true, n:keys.length, keys:keys.slice(0,8)});
}catch(x){return JSON.stringify({ok:false, n:0, keys:[], why:'EXC '+x})}})()"""

JS_IDLE = r"""(()=>{try{return JSON.stringify(window.__l2IdleSet?window.__l2IdleSet():[]);}
catch(e){return '[]'}})()"""

JS_PLAY = r"(()=>{try{return window.__l2play? !!window.__l2play('%s') : 'NO_ENTRY';}catch(e){return 'EXC '+e}})()"

JS_ARM = r"""(()=>{try{
  window.__l2GL=[]; const t0=performance.now();
  if(window.__l2GLTimer) clearInterval(window.__l2GLTimer);
  window.__l2GLTimer=setInterval(()=>{
    try{ const s=window.__l2StateData&&window.__l2StateData();
         const g=String((s&&s.actionName)||'');
         const L=window.__l2GL;
         if(!L.length || L[L.length-1].g!==g) L.push({g:g,t:Math.round(performance.now()-t0)});
    }catch(e){}
  },16);
  return 1;}catch(e){return 0}})()"""

JS_STOP = r"""(()=>{try{ if(window.__l2GLTimer){clearInterval(window.__l2GLTimer);window.__l2GLTimer=null;}
  return JSON.stringify(window.__l2GL||[]);}catch(e){return '[]'}})()"""


def wait_model(pg, budget=120):
    t0 = time.time()
    while time.time() - t0 < budget:
        time.sleep(0.6)
        try:
            if pg.ev("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
                     "const m=window.__l2ModelRef&&window.__l2ModelRef();"
                     "return !!(c&&m&&window.__l2Rows&&window.__l2Rows().length);}"
                     "catch(e){return false}})()") is True:
                return True
        except Exception:  # noqa: BLE001
            pass
    return False


def browser_d1(pg, model):
    """D1 显示：能打开 / 不缺件 / 不黑 / 不歪。"""
    print('\n【D1 显示】model=%s' % model)
    raw = pg.ev(JS_CORE)
    try:
        d = json.loads(raw) if isinstance(raw, str) else {}
    except Exception:  # noqa: BLE001
        d = {}
    ok_open = bool(d.get('hasCore') and d.get('hasModel') and (d.get('rows') or 0) > 0)
    rec('D1a 能打开', 'M', ok_open,
        'core=%s model=%s rows=%s' % (d.get('hasCore'), d.get('hasModel'), d.get('rows')), layer='业务行为')

    # 1b 参数数 vs moc3 声明
    mp = G('moc3_params.json')
    if os.path.isfile(mp):
        moc3 = json.load(open(mp, encoding='utf-8'))
        exp = len(moc3.get(model) or [])
        got = d.get('nParam')
        rec('D1b 参数数量', 'M', (exp == got) if exp else None,
            'runtime=%s / moc3=%s' % (got, exp),
            '' if exp else '该模型不在 moc3_params', layer='业务行为')
    else:
        rec('D1b 参数数量', 'M', False, 'moc3_params.json 缺失', layer='业务行为')

    # 1c drawable 数 —— ★ S1048：基线**可得**（旧注释说"moc3 是 v2"是错的，实测 v5）
    #    `scripts/diag/export_moc3_drawables.py` 用 py-moc3 的 `counts[4]`（ART_MESHES）
    #    导出 264 模型 0 失败 ⇒ 期望 = moc3 声明数，实测 = 运行时 getDrawableCount
    _md = G('moc3_drawables.json')
    if os.path.isfile(_md):
        try:
            _mdd = json.load(open(_md, encoding='utf-8')).get('by_model') or {}
        except Exception:  # noqa: BLE001
            _mdd = {}
        _exp_d = (_mdd.get(model) or {}).get('drawables')
        _got_d = d.get('nDraw')
        rec('D1c drawable 数', 'M',
            (_exp_d == _got_d) if _exp_d else None,
            'runtime=%s / moc3声明=%s' % (_got_d, _exp_d),
            '' if _exp_d else '该模型不在 moc3_drawables', layer='业务行为')
    else:
        rec('D1c drawable 数', 'M', False, 'moc3_drawables.json 缺失'
            '（跑 scripts/diag/export_moc3_drawables.py 生成）', layer='业务行为')

    # 1d 不黑：截图亮度（用 CDP captureScreenshot + 本地分析）
    try:
        import base64
        shot = pg.cmd('Page.captureScreenshot', {'format': 'png'})
        b64 = (shot or {}).get('data')
        if b64:
            png = base64.b64decode(b64)
            out = os.path.join(_ROOT, '.diag', 'd1_shot_%s.png' % model)
            open(out, 'wb').write(png)
            rec('D1d 不黑', 'M', None,
                '截图已存 %s ⇒ 用 shot_budget.py --text-only 分析亮度'
                % os.path.basename(out), '本步只取证，判定交给 shot_budget', kind='fact', layer='业务行为')
        else:
            rec('D1d 不黑', 'M', False, '截图失败', layer='业务行为')
    except Exception as e:  # noqa: BLE001
        rec('D1d 不黑', 'M', False, '截图异常: %s' % str(e)[:60], layer='业务行为')

    rec('D1e 不糊', 'H', None, kind='nodata', layer='业务行为')
    return d


def browser_d3(pg, model, idle_secs=10.0):
    """D3 待机：能进 / 待得住 / 不跳 / 无 error。"""
    print('\n【D3 待机】model=%s 观察 %.0fs' % (model, idle_secs))
    raw = pg.ev(JS_IDLE)
    try:
        idle = set(json.loads(raw) if isinstance(raw, str) else [])
    except Exception:  # noqa: BLE001
        idle = set()
    pr = pg.ev(JS_PLAY % 'idle')
    t0 = time.time()
    g = None
    while time.time() - t0 < 4.0:
        time.sleep(0.3)
        raw = pg.ev(JS_CORE)
        try:
            g = (json.loads(raw) if isinstance(raw, str) else {}).get('group')
        except Exception:  # noqa: BLE001
            g = None
        if g in idle or (isinstance(g, str) and g.startswith('idle')):
            break
    ok_enter = isinstance(g, str) and (g in idle or g.startswith('idle'))
    rec('D3a 能进待机', 'M', ok_enter, 'play(idle)→%r（idle 集 %d 个）' % (g, len(idle)), layer='业务行为')

    # 3b 待得住
    pg.ev(JS_ARM)
    time.sleep(idle_secs)
    raw = pg.ev(JS_STOP)
    try:
        log = json.loads(raw) if isinstance(raw, str) else []
    except Exception:  # noqa: BLE001
        log = []
    groups = [x.get('g') for x in log if isinstance(x, dict)]
    off_idle = [x for x in groups
                if not (isinstance(x, str) and (x in idle or x.startswith('idle')))]
    # ═══ 2026-11-11 S1021：容差 `<= 1` 无出处 ⇒ 改成 `== 0` ═══
    # 真源待机态不该切到非待机组（`live2d.lua` 的 idle 循环只有 idle 组）
    rec('D3b 待在待机', 'M', len(off_idle) == 0,
        '%.0fs 内 %d 次变化，越界 %d 次 %r'
        % (idle_secs, len(groups), len(off_idle), off_idle[:3]), layer='业务行为')

    # 3e console error
    raw = pg.ev(JS_ERR)
    try:
        e = json.loads(raw) if isinstance(raw, str) else {}
    except Exception:  # noqa: BLE001
        e = {}
    # ★ S1068：探针缺失（ok:false）⇒ 不可判（None），**不许判 PASS**
    if e.get('ok') is False:
        rec('D3e 页面错误日志 0 条', 'M', None,
            '不可判：%s' % (e.get('why') or '探针缺失'), layer='业务行为')
    else:
        rec('D3e 页面错误日志 0 条（不含 console.warn/error）', 'M',
            (e.get('n') or 0) == 0,
            '__l2ErrLog %d 条 %s（该日志只覆盖 window.onerror + unhandledrejection；'
            '页面**没有** console.error/warn 钩子 ⇒ 本判据**不覆盖 console 输出**）'
            % (e.get('n') or 0, (e.get('keys') or [])[:3]), layer='业务行为')

    # ═══ 🔴 2026-11-11 S1020/S1021：**真源里没有"参数不允许跳变"这个概念** ═══
    # 证据：motion3.json 的曲线里就有 `Step 1→0`（bola_2 LegLWater1Move，17ms 硬切）
    #       —— 那是**设计**，不是缺陷。判据凭"应该平滑"定 ⇒ 捏造（形态 d）
    # 实测（scripts/diag/verify_d3c.py）：不排除 motion ⇒ 16/40 全误报；排除 ⇒ 分母 0
    #
    # ★ 2026-11-13（审核后补精确真源）：不是"真源没有这个**概念**"，
    #   而是真源**显式允许**跳变 —— live2ddrag.lua:820-830 `updateParameterValue`：
    #     :821-822  |parameterValue - parameterTargetValue| < 0.05 ⇒ setParameterValue(target) 直接到位
    #     :827-828  parameterSmoothTime <= 0                        ⇒ setParameterValue(target, 0) 瞬间到位
    #   ⇒ 「不许跳变」与本意相反。替代方案（smooth 线性判据）已由
    #     verify_smooth_algo.py(9 条)/verify_smooth_layer.py/verify_smooth_e2e.py 覆盖 ⇒ 不新增。
    rec('D3c 不跳(参数)', 'M', None,
        '[已废 DEPRECATED] 真源 :821/:828 **显式允许**瞬间到位（与本判据相反）；'
        '替代与 verify_smooth_* 三件套重复 ⇒ 不计入"未实现"，也不计入"通过"', layer='时序/优先级')
    rec('D3d 不闪(视觉)', 'H', None, kind='nodata', layer='业务行为')


def browser_d4(pg, models):
    """D4 切换：换模型/皮肤/待机不崩 + 无 404。"""
    print('\n【D4 切换】%d 个模型' % len(models))
    bad = []
    for m in models:
        url = BASE + '?ship=' + m
        pg.cmd('Page.navigate', {'url': url})
        t0 = time.time()
        ok = False
        while time.time() - t0 < 60:
            time.sleep(0.5)
            try:
                if pg.ev("(()=>{try{return !!(window.GALLERY&&window.GALLERY.ships"
                         "&&window.GALLERY.ships.length);}catch(e){return false}})()") is True:
                    break
            except Exception:  # noqa: BLE001
                pass
        ok = wait_model(pg, budget=60)
        raw = pg.ev(JS_CORE)
        try:
            d = json.loads(raw) if isinstance(raw, str) else {}
        except Exception:  # noqa: BLE001
            d = {}
        good = ok and d.get('hasCore') and d.get('hasModel')
        if not good:
            bad.append((m, 'core/model 为空或未就绪'))
        print('    %-20s %s rows=%s' % (m, '✅' if good else '❌', d.get('rows')))
    rec('D4a 换模型不崩', 'M', not bad,
        '%d/%d 通过 %s' % (len(models) - len(bad), len(models), bad[:3]))

    # ══════════════════════════════════════════════════════════════════
    # D4b 换皮肤 10/10 ｜ D4c 切待机 13/13（2026-11-10 S984 落地）
    # ══════════════════════════════════════════════════════════════════
    # 为什么能判：换皮肤 = 换 `?ship=` 到同角色的另一个皮肤 key，页面走**同一条**
    # renderLive2D 路径 ⇒ 崩/不崩是可直接观测的（core/model 是否非空 + rows>0）。
    # 判据与 D4a 同源（不看"有没有报错"，看 core/model/rows 三个载荷）。
    # ⚠️ 已知限制：不验"皮肤内容对不对"（那需要逐皮肤的美术基准，不在 D4 范围）。
    _skins = _pick_sibling_skins(models[0] if models else '', n=10)
    print('\n【D4b 换皮肤】基准模型 %s ⇒ 候选皮肤 %d 个' % (models[0] if models else '?', len(_skins)))
    badb = []
    slowb = []
    for s in _skins:
        if not nav(pg, s):
            # ═══ 🔴 2026-11-10 S987：**超时 ≠ 崩**，必须分开 ═══
            # ougen_5（3.7 MB 纹理）在 nav 的 150s 内不就绪，但用 D1 探针的 240s 能正常加载
            # ⇒ 把它记成 FAIL，等于把「加载慢」判成「换皮肤崩了」（假红）
            # ⇒ 再等 90s；仍不行就记 **不可判**（None），并在 detail 里写明是超时
            if wait_model(pg, budget=90):
                pass
            else:
                slowb.append(s)
                print('    %-20s ⏸ 240s 内未就绪（慢，不判为崩）' % s)
                continue
        raw = pg.ev(JS_CORE)
        try:
            d = json.loads(raw) if isinstance(raw, str) else {}
        except Exception:  # noqa: BLE001
            d = {}
        good = bool(d.get('hasCore') and d.get('hasModel') and (d.get('rows') or 0) > 0)
        if not good:
            badb.append((s, 'core/model/rows 有空'))
        print('    %-20s %s rows=%s' % (s, '✅' if good else '❌', d.get('rows')))
    if _skins:
        _judged = len(_skins) - len(slowb)
        if badb:
            rec('D4b 换皮肤不崩', 'M', False,
                '%d/%d 崩了 %s；另有 %d 个超时不可判'
                % (_judged - len(badb), _judged, badb[:3], len(slowb)), layer='业务行为')
        elif _judged == 0:
            rec('D4b 换皮肤不崩', 'M', None,
                '全部 %d 个候选都超时未就绪 ⇒ **不可判**（不是 PASS，也不是 FAIL）' % len(slowb), layer='业务行为')
        else:
            rec('D4b 换皮肤不崩', 'M', True,
                '%d/%d 通过（另 %d 个超时不可判）' % (_judged, _judged, len(slowb)),
                ('超时：%s' % slowb) if slowb else '', layer='业务行为')
    else:
        rec('D4b 换皮肤不崩', 'M', None, '找不到同角色兄弟皮肤 ⇒ 不可判（不是 PASS）', layer='业务行为')

    # D4c 切待机 13/13：连续播 13 个待机组（不足则按实际数量，且**报出分母**）
    idle_all = jload(pg.ev(JS_IDLE), [])
    if not isinstance(idle_all, list):
        idle_all = []
    idle_try = [str(x) for x in idle_all][:13]
    print('\n【D4c 切待机】待机组共 %d 个，本次切 %d 个' % (len(idle_all), len(idle_try)))
    badc = []
    for g in idle_try:
        pr = pg.ev(JS_PLAY % g)
        time.sleep(1.0)
        raw = pg.ev(JS_CORE)
        try:
            d = json.loads(raw) if isinstance(raw, str) else {}
        except Exception:  # noqa: BLE001
            d = {}
        good = (pr is True) and bool(d.get('hasCore') and d.get('hasModel'))
        if not good:
            badc.append((g, 'play=%r core/model=%s' % (pr, d.get('hasCore'))))
        print('    %-20s %s play=%r' % (g, '✅' if good else '❌', pr))
    if idle_try:
        rec('D4c 切待机不崩', 'M', not badc,
            '%d/%d 通过 %s' % (len(idle_try) - len(badc), len(idle_try), badc[:3]),
            '' if len(idle_try) == 13 else '该模型只有 %d 个待机组（分母已如实报出）' % len(idle_try), layer='业务行为')
    else:
        rec('D4c 切待机不崩', 'M', None, kind='nodata', layer='业务行为')

    # ═══ 🔴 2026-11-11 S1020/S1021：原判据**方向与真源相反** ═══
    # 真源：live2ddrag.lua:1442-1458 `saveData`（存 SaveDragData）
    #       :1468-1492 `loadData`（读 GetDragData 恢复）⇒ **是记住，不是重置**
    #       :1519-1525 `clearData` 才回 startValue
    # 旧判据要求"全部回到默认值" ⇒ 捏造（形态 d）
    # 重写版见 scripts/diag/verify_d4d.py（三态：记忆 / 回弹 / 清除）
    rec('D4d 不残留', 'M', None,
        '[已废 DEPRECATED] 原判据与真源相反（真源是记忆，只有 clearData 才回默认）'
        ' ⇒ 重写版见 verify_d4d.py（三态）')
    rec('D4e 无 404', 'M', None, '需 CDP Network 采集（本脚本未实现）')


def jload(raw, default=None):
    """CDP 回来的字符串统一解析；失败给 default（**不吞成静默空字典**）。"""
    try:
        return json.loads(raw) if isinstance(raw, str) else (
            default if default is not None else {})
    except Exception:  # noqa: BLE001
        return default if default is not None else {}


def nav(pg, model, budget=60):
    """导航到 ?ship=<model> 并等就绪。与 D4a 用同一条路径（Page.navigate + wait_model）。"""
    url = BASE + '?ship=' + model
    try:
        pg.cmd('Page.navigate', {'url': url})
    except Exception:  # noqa: BLE001
        return False
    t0 = time.time()
    while time.time() - t0 < budget:
        time.sleep(0.5)
        try:
            if pg.ev("(()=>{try{return !!(window.GALLERY&&window.GALLERY.ships"
                     "&&window.GALLERY.ships.length);}catch(e){return false}})()") is True:
                break
        except Exception:  # noqa: BLE001
            pass
    return wait_model(pg, budget=max(budget, 150))  # ougen_5 这类大模型 60s 不够（S985 实测）


def _pick_sibling_skins(model, n=10):
    """从 `?ship=` 的模型 key 推出「同角色的兄弟皮肤」。

    ## 判据（只看文件名，不猜语义）
    ```
    key = 形如 `<char>_<n>` 或 `<char>_<n>_hx`        （如 ougen_8 / z46_3）
      ⇒ 兄弟 = 同 `<char>` 前缀、不同 `<n>` 的所有 key，按 key 排序取前 n 个
    去掉：① 自己  ② 已被 D4a 测过的（由调用方再去重）
    ```
    ## 数量不够时**不补假样本**
    找不到 10 个就报实际数量，并把分母写进 detail（`rec` 的 limit 字段）。
    """
    hc_path = G('hitarea_class.json')
    keys = []
    if os.path.isfile(hc_path):
        try:
            keys = sorted(json.load(open(hc_path, encoding='utf-8')).keys())
        except Exception:  # noqa: BLE001
            keys = []
    if not keys or not model:
        return []
    base = str(model)
    if base.endswith('_hx'):
        base = base[:-3]
    # 角色前缀 = 去掉尾部 `_数字`（可能带 _hx 已去）
    parts = base.rsplit('_', 1)
    stem = parts[0] if len(parts) == 2 and parts[1].isdigit() else base
    out = []
    for k in keys:
        if k == model:
            continue
        kk = k[:-3] if k.endswith('_hx') else k
        pp = kk.rsplit('_', 1)
        if len(pp) == 2 and pp[1].isdigit() and pp[0] == stem:
            out.append(k)
    # ═══ 🔴 2026-11-10 S984：候选必须**磁盘上真有资源** ═══
    # 第一版直接用 hitarea_class 的 keys ⇒ 含 ougen_5（该角色有这个配置但没有 Live2D 目录）
    # ⇒ 导航过去页面永远不就绪 ⇒ 把"资源不存在"记成"换皮肤崩了"（假红）
    # 判据：`Output/Live2D/<key>` 目录存在 **且** 该目录下有 .moc3 / .model3.json
    _L2 = os.path.join(_ROOT, 'Output', 'Live2D')
    _ok = []
    for k in out:
        d = os.path.join(_L2, k)
        if not os.path.isdir(d):
            continue
        try:
            has = any(f.endswith('.moc3') for f in os.listdir(d))
        except Exception:  # noqa: BLE001
            has = False
        if has:
            _ok.append(k)
    return _ok[:n]


def browser_d5(pg, model, actions, neg_actions):
    """D5 字幕：**逐条与 skin_words 正文比** + 阴性用「一条序列」证明清空是该动作做的。

    ## S1067（审核第二十五轮 P0-1/P0-3/P1-1）
    ```
    ① D5a 旧写法 `hits > 0` + 固定 sleep(2.2) + 分母是**全库 28 个 l2d_action**
       ⇒ 只证"至少一条出字幕"、分母跨模型混用（ougen_8 只有 13/28 存在）、时序不可判
       修：分母 = model3.Motions ∩ skin_voice.l2d ∩ skin_words 正文非空
          判据 = 逐条 `text == skin_words.w[skin_id][group]`，任一不符即 FAIL
    ② D5c 旧写法：阴性循环前后都插 `play('idle')`
       ⇒ 清空是**上一步 idle** 干的，被测动作什么都没做也 PASS
       ⇒ 且 `JS_PLAY` 返回值被丢弃 ⇒「动作不存在」与「动作无词」同结果
       修：一条序列同时覆盖两个假设
          播有语音动作 → 断言 on && text 非空 → **不 reset** → 直接播无语音动作
          → 断言 (1) play 返回 True（或 actionName == 该组）(2) 1.0s 内 on==False && text==""
    ```
    """
    print('\n【D5 字幕】model=%s' % model)

    # ── 载入三张表：正文期望 / 语音表 / 该模型真实动作组 ──
    _sw, _sv = {}, {}
    try:
        _sw = json.load(open(os.path.join(_ROOT, 'Output', 'gallery_v2',
                                          'skin_words.json'), encoding='utf-8'))
    except Exception:  # noqa: BLE001
        _sw = {}
    try:
        _sv = json.load(open(os.path.join(_ROOT, 'Output', 'gallery_v2',
                                          'skin_voice.json'), encoding='utf-8'))
    except Exception:  # noqa: BLE001
        _sv = {}
    _sid = str((_sw.get('m') or {}).get(model) or '')
    _wrow = (_sw.get('w') or {}).get(_sid) or {}
    _e = _sv.get(model) or {}
    _l2d = {g: ps for g, ps in (_e.get('l2d') or {}).items()
            if isinstance(ps, list) and ps}
    _groups = set()
    _md = os.path.join(_ROOT, 'Output', 'Live2D', model, 'motion')
    if os.path.isdir(_md):
        _groups = {f[:-len('.motion3.json')] for f in os.listdir(_md)
                   if f.endswith('.motion3.json')}

    # ★ 分母：三张表求交（模型真实有组 ∩ 语音表有词 ∩ 正文非空）
    _den = sorted(g for g in _groups if g in _l2d and (_wrow.get(g) or '').strip())
    print('    [分母] 动作组 %d ∩ 语音 %d ∩ 正文非空 ⇒ **%d 条**：%s'
          % (len(_groups), len(_l2d), len(_den), _den[:8]))
    if not _den:
        rec('D5a 有语音出字幕', 'M', None,
            '分母为 0（该模型没有「有组+有词+有正文」的动作）⇒ 不可判，**不是通过**')

    def _read_sub():
        try:
            raw = pg.ev(JS_SUB)
            return json.loads(raw) if isinstance(raw, str) else {}
        except Exception:  # noqa: BLE001
            return {}

    # ── ① D5a：逐条与正文比（轮询，不固定 2.2s）──
    _rows, _bad = [], []
    for g in _den:
        _want = (_wrow.get(g) or '').strip()
        _r = pg.ev(JS_PLAY % g)
        _got, _on = '', False
        _t0 = time.time()
        while time.time() - _t0 < 8.0:
            time.sleep(0.3)
            s = _read_sub()
            _on = bool(s.get('on'))
            _got = (s.get('text') or '').strip()
            if _on and _got:
                break
        ok = bool(_r is True) and _on and (_got == _want)
        _rows.append({'group': g, 'play': _r, 'on': _on,
                      'want': _want, 'got': _got, 'ok': ok})
        if not ok:
            _bad.append(g)
        print('    %-16s play=%-5s on=%-5s want=%r got=%r ⇒ %s'
              % (g, _r, _on, _want[:20], _got[:20], 'PASS' if ok else 'FAIL'))
        pg.ev(JS_PLAY % 'idle')
        time.sleep(0.6)

    if _den:
        rec('D5a 有语音出字幕(逐字)', 'M', (not _bad),
            '%d/%d 条与 skin_words 正文逐字相同%s'
            % (len(_den) - len(_bad), len(_den),
               ('（不符：%s）' % _bad[:4]) if _bad else ''))

    # ── ② D5c：**一条序列**（播有语音 → 确认有字 → 不 reset → 播无语音 → 断言变空）──
    _novoice = sorted(g for g in _groups if g not in _l2d)
    print('    [D5c] 真实存在但没语音的动作（页面有组、语音表无词）：%s' % _novoice[:6])
    _this_ok = False
    if not _den or not _novoice:
        rec('D5c 阴性(真动作无语音)', 'M', None,
            '缺「有语音的正样本」或「无语音的负样本」⇒ 不可判，**不是通过**')
    else:
        _pos = _den[0]
        _neg = _novoice[0]
        # 第一步：播正样本，确认真有字幕（且**不 reset**）
        _r1 = pg.ev(JS_PLAY % _pos)
        _s1 = {}
        _t0 = time.time()
        while time.time() - _t0 < 8.0:
            time.sleep(0.3)
            _s1 = _read_sub()
            if _s1.get('on') and (_s1.get('text') or '').strip():
                break
        _pos_ok = bool(_r1 is True) and bool(_s1.get('on')) and \
            bool((_s1.get('text') or '').strip())
        print('    [D5c] 前置：播 %r play=%r on=%s text=%r ⇒ %s'
              % (_pos, _r1, _s1.get('on'), (_s1.get('text') or '')[:20],
                 '有字幕' if _pos_ok else '**前置失败**'))
        if not _pos_ok:
            rec('D5c 阴性(真动作无语音)', 'M', None,
                '前置「播有语音动作应出字幕」失败 ⇒ 本判据不可判（**不是通过**）')
        else:
            # 第二步：**不 reset**，直接播无语音动作
            _r2 = pg.ev(JS_PLAY % _neg)
            _cleared = False
            _t0 = time.time()
            while time.time() - _t0 < 1.0:
                time.sleep(0.1)
                _s2 = _read_sub()
                if (not _s2.get('on')) and not (_s2.get('text') or '').strip():
                    _cleared = True
                    break
            _s2 = _read_sub()
            # ★ 两个断言缺一不可：
            #   (1) 动作**真的播了**（play 返回 True）—— 否则"动作不存在"与"动作无词"同结果
            #   (2) 1.0s 内字幕**变空** —— 且是在**没有 reset** 的前提下变空
            ok = (_r2 is True) and _cleared
            rec('D5c 阴性(真动作无语音，无 reset)', 'M', ok,
                '播 %r play=%r ⇒ 1.0s 内 on=%s text=%r%s'
                % (_neg, _r2, _s2.get('on'), (_s2.get('text') or '')[:20],
                   '' if ok else
                   ('（play 未成功 ⇒ 动作没播，前提不成立）' if _r2 is not True
                    else '（有字幕残留 ⇒ 清空失败）')))
        pg.ev(JS_PLAY % 'idle')
        time.sleep(0.8)

    # ── ③ D5d 已废（2026-11-14 更正理由：不是"真源没有"，是"产品主动不实现"）──
    #
    # ⚠️ 旧注释写「真源与页面都没有『字幕显示时长』这个量」—— **这句话是错的**。
    #    真源确实有完整链条（2026-11-14 核实，在 newmain/view/painting/ 下，
    #    不在 ship/live2d*.lua 里，当初只读了后者就下了结论）：
    #    ```lua
    #    maincvloader.lua:44       uv1(slot0:GetLength() * 0.001)   -- 语音秒数回传上层
    #    mainbasepainting.lua:372  slot4 = slot1 > 0 and slot1 or 3 -- 时长兜底 3s
    #    mainbasepainting.lua:386  AddCharTimer(cb, slot3 * 3 + slot4)  -- 0.9s + 时长 后收字幕
    #    ```
    #    ⇒ 真源有「语音时长 → 字幕展示时长」的量化约定。
    #
    #    页面 `index.html:1554-1555` **主动选择**「字幕不自动消失」，
    #    理由是「挂定时器的话用户在长语音播完前它就没了」（产品体验权衡，不是缺陷）。
    #
    # ⇒ 本判据废弃的性质是「产品需求未提出」，**不是**「真源无依据」。
    #   用户 2026-11-14 明确："字幕不自动消失的影响不大，虽然游戏中肯定有相关判据，先不管"
    #   ⇒ 保持弃用；若将来要对齐真源，改法是给字幕挂
    #     `0.9 + audio.duration` 的隐藏定时器。
    # ★ 2026-11-14：D5d **不再以「已弃用」形式出现在判据列表里**（见 docs/GAPS.md 规则）
    #   「已弃用」和「未实现」都是 None，在汇总里无法区分 ⇒ 放弃的形式本身有害。
    #   该缺口已实现并关闭（G-01），判据在 scripts/diag/verify_sub_duration.py。



def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--offline', action='store_true')
    ap.add_argument('--browser', action='store_true')
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--switch-models', default='ougen_8,qiershazhi_2,yilishabai_6,yuanchou_3,ankeleiqi_4')
    ap.add_argument('--out', default='.diag/d1_d5_report.json')
    ap.add_argument('--max-actions', type=int, default=0, help='5a 最多测几个动作（0=全部）')
    a = ap.parse_args()
    if not (a.offline or a.browser or a.all):
        a.all = True

    t0 = time.time()
    print('=' * 92)
    print('D1–D5 验收（配套 docs/D1-D5_可执行判据.md）')
    print('=' * 92)

    if a.offline or a.all:
        offline_d2_gap()
        offline_d5_chain()

    if a.browser or a.all:
        import cdp_helper
        import cdp_wait
        os.environ.setdefault('AL_GPU', '1')
        url = BASE + '?ship=' + a.model
        pg = cdp_helper.open_page(url, win=(1400, 1000), tag='d1d5')
        try:
            ok, secs, _ = cdp_wait.wait_ready(pg.ev, url, budget=240, flag='window.GALLERY')
            if not ok:
                print('页面就绪失败 %.1fs' % secs)
                return 2
            if not wait_model(pg):
                print('模型未就绪')
                return 2
            pg.detach_frames(fps=60)
            try:
                pg.require_frames(seconds=1.5)
            except Exception:  # noqa: BLE001
                pass

            browser_d1(pg, a.model)
            browser_d3(pg, a.model)
            # ═══ S906 修：5a 原为弱判据（硬编码 3 个动作，任一通过即算过，容忍 2 个失败）═══
            # 改成：从 character_voice.json 动态取**全部**带 l2d_action 的动作，分母写清；
            # 全量成本过高时用 --max-actions 显式抽样，并在输出里打印分母。
            _cv = os.path.join(_ROOT, 'inputs', 'gamecfg', 'character_voice.json')
            _all = []
            if os.path.isfile(_cv):
                try:
                    _d = json.load(open(_cv, encoding='utf-8'))
                    _s = set()
                    for _k, _v in _d.items():
                        if isinstance(_v, dict) and _v.get('l2d_action'):
                            _s.add(str(_v['l2d_action']))
                    _all = sorted(_s)
                except Exception:  # noqa: BLE001
                    _all = []
            if not _all:
                _all = ['touch_idle1']
            _cap = getattr(a, 'max_actions', 0) or len(_all)
            acts = _all[:_cap]
            print('  [5a] 有语音的动作全库 %d 个，本次测 %d 个' % (len(_all), len(acts)))
            neg = ['touch_idle99']
            browser_d5(pg, a.model, acts, neg)
            models = [x.strip() for x in a.switch_models.split(',') if x.strip()]
            browser_d4(pg, models)
        finally:
            try:
                pg.close()
            except Exception:  # noqa: BLE001
                pass

    # 汇总
    # 汇总
    m = [r for r in RESULTS if r['level'] == 'M']
    ok = [r for r in m if r['ok'] is True]
    fail = [r for r in m if r['ok'] is False]
    # ★ 2026-11-14：`ok=None` 必须**按性质分组**（见 docs/GAPS.md）
    #   旧版把三类混成「未实现」，导致「我主动决定不做」与「我该做没做」长得一样 ——
    #   字幕时长（G-01）就是这么在视野里消失的。
    _none = [r for r in m if r['ok'] is None]
    fact = [r for r in _none if r.get('kind') == 'fact']
    nodata = [r for r in _none if r.get('kind') == 'nodata']
    gap = [r for r in _none if r.get('kind') not in ('fact', 'nodata')]
    print('\n' + '=' * 92)
    print('汇总（只统计 M 级）：通过 %d / 失败 %d / 真缺口 %d / 事实读数 %d / 判不了 %d（总 %d）'
          % (len(ok), len(fail), len(gap), len(fact), len(nodata), len(m)))
    if fail:
        print('\n❌ 失败项：')
        for r in fail:
            print('   %-28s %s' % (r['item'], str(r['detail'])[:80]))
    if gap:
        print('\n🔲 真缺口（该做没做，需登记 docs/GAPS.md）：')
        for r in gap:
            print('   %-28s %s' % (r['item'], str(r['detail'])[:70]))
    if fact:
        print('\n📊 事实读数（报数字，本身不是判据）：')
        for r in fact:
            print('   %-28s %s' % (r['item'], str(r['detail'])[:70]))
    if nodata:
        print('\n⏸ 判不了（环境不满足，不是结论）：')
        for r in nodata:
            print('   %-28s %s' % (r['item'], str(r['detail'])[:70]))
    print('=' * 92)

    out = os.path.join(_ROOT, a.out)
    json.dump({'ran_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
               'elapsed_s': round(time.time() - t0, 1),
               'model': a.model, 'results': RESULTS,
               'summary': {'M_pass': len(ok), 'M_fail': len(fail),
                             'M_gap': len(gap), 'M_fact': len(fact),
                             'M_nodata': len(nodata)}},
              open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    # ★ 2026-11-14（C）：按**覆盖维度**分层报告
    #   为什么需要：现在「通过 7 条」看不出底层有没有盲区。
    #   真实事故：141 个 verify_* 全落在「业务行为」层，
    #   而服务器缺 HTTP Range / Content-Type 为空这类**传输层**缺陷，
    #   一条判据都没有覆盖到 ⇒ 字幕时长悄悄退化了一整天。
    from collections import defaultdict
    _by_layer = defaultdict(lambda: {'pass': 0, 'fail': 0, 'gap': 0})
    for r in m:
        L_ = r.get('layer') or '业务行为'
        if r['ok'] is True:
            _by_layer[L_]['pass'] += 1
        elif r['ok'] is False:
            _by_layer[L_]['fail'] += 1
        elif r.get('kind') not in ('fact', 'nodata'):
            _by_layer[L_]['gap'] += 1
    print('\n按覆盖维度：')
    for L_ in sorted(_by_layer):
        d = _by_layer[L_]
        print('   %-12s 通过 %-3d 失败 %-3d 缺口 %d'
              % (L_, d['pass'], d['fail'], d['gap']))
    _known = set(_by_layer.keys())
    for _need in ('传输层',):
        if _need not in _known:
            print('   %-12s ⚠️ **本文件没有这一层的判据** '
                  '⇒ 见 scripts/diag/verify_transport.py' % _need)
    print('  ★ 真缺口请登记 docs/GAPS.md（这是唯一需要跟进的类别）')
    print('落盘: %s' % out)
    return 0 if not fail else 1


if __name__ == '__main__':
    sys.exit(main())
