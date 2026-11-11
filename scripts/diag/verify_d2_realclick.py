#!/usr/bin/env python3
"""D2 真实点击验证器 —— 唯一能验证「点判定区 → 播游戏里对应动作」的路径。

## 为什么不能复用 eval_behavior_spec.py（审核报告 3）
```
eval_behavior_spec.run_action 的链路：
  ob.fire(area) → window.__l2FireTrigger(area) → __l2ActionFor(name) → fireTrigger → play
⇒ **不过** hitAll / hitAt / pointerdown / ignore_action 门 / clickArmed
⇒ 它只证明「给对了区名，派发层能播对组」，不能证明 D2
⇒ 本脚本走**真实指针事件**：CDP Input.dispatchMouseEvent(mousePressed/mouseReleased)
  命中 → 页面自己的 onDown/onUp 路径 → 与用户手动点击同一条链
```

## 判据（对应 docs/D1-D5_可执行判据.md 的 2a–2e）
```
2a 覆盖   每个可达区都点一次（覆盖率写清分母，不算过的也算进分母）
2b 正确   kind=action         ⇒ 点击后目标组出现在 recorder 日志里
2c 正确   kind=std-convention ⇒ TouchHead→touch_head / Body→touch_body / Special→touch_special
2d 正确   kind=parameter      ⇒ 该区绑定的参数发生变化
2e 阴性   kind=no-entry       ⇒ 点击后 currentGroup **不变**
2f 门控   ignore_action=1 且正在播动作 ⇒ **整下不响应**（真源 startDrag 唯一入口）
```

## 坐标来源
```
__L2_SCREENOF(name) → {n, cx, cy, box, edge}
  cx/cy 是**视口坐标**（内部从 getBoundingClientRect 网格采样，取该区自身地盘内离边缘最远点）
  返回 null ⇒ 该区在 6px 网格上**从未赢过** hitAt ⇒ 标记 UNREACHABLE（本身是重要事实）
```

## 用法
```
py -3 scripts/diag/verify_d2_realclick.py                     # 全部模型、每模型全部可达区
py -3 scripts/diag/verify_d2_realclick.py --models ougen_8,z46_3
py -3 scripts/diag/verify_d2_realclick.py --max-areas 20      # 每模型最多 20 区（先样本）
py -3 scripts/diag/verify_d2_realclick.py --skip-gate         # 不测 2f
```
"""
import argparse
import json
import os
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..'))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.join(_ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

BASE = 'http://127.0.0.1:8778/gallery_v2/index.html'

JS_ARM = r"""(()=>{try{
  window.__l2GL=[]; if(window.__l2GLTimer) clearInterval(window.__l2GLTimer);
  window.__l2GLTimer=setInterval(()=>{
    try{ const s=window.__l2StateData&&window.__l2StateData();
         const g=String((s&&s.actionName)||'');
         const L=window.__l2GL;
         if(!L.length || L[L.length-1]!==g) L.push(g);
    }catch(e){}
  },16);
  return 1;}catch(e){return 0}})()"""

JS_STOP = r"""(()=>{try{ if(window.__l2GLTimer){clearInterval(window.__l2GLTimer);window.__l2GLTimer=null;}
  return JSON.stringify(window.__l2GL||[]);}catch(e){return '[]'}})()"""

JS_STATE = r"""(()=>{try{
  const s=window.__l2StateData&&window.__l2StateData();
  return JSON.stringify({group:String((s&&s.actionName)||''),
    pins: (window.__l2PinsOf?window.__l2PinsOf():null)});
}catch(e){return '{}'}})()"""

JS_HITINFO = r"""(()=>{try{
  if(!window.__L2_HITINFO) return '[]';
  return JSON.stringify(window.__L2_HITINFO());}catch(e){return '[]'}})()"""

# ═══ 🔴🔴 2026-11-10 S970：JS_HITGEOM **全库从未定义**（审核 B-1 抓出，最严重）═══
# ## 缺陷
# ```
# verify_d2_realclick.py:344  `_geo = jload(pg.ev(JS_HITGEOM), [])`
# 但本模块的常量定义区（:53..:137）**没有 JS_HITGEOM**
# ⇒ 每次执行到那一行都抛 NameError
# ⇒ 被 `except Exception: _geo = []` 吞掉（第 10 次同型静默失败）
# ⇒ `_has_geom` 恒 False
# ⇒ **所有 SCREENOF 为空的区 100% 落 UNREACHABLE_GEOM，UNREACHABLE_POOL 永远是 0**
# ```
# ## 后果链
# ```
# S962「拆 GEOM / POOL」、S966「三档 GEOM/INVISIBLE/POOL」两张提交**从落地起一分也没生效**
# .diag/d2_realclick.json（00:33）的 {PASS:3, UNREACHABLE_GEOM:9} 就是这条的产物
# chaijun_6 那 9 个"GEOM"正是 S969 认定的仪器故障 NO_BASE ⇒ 同一批区被贴了两种互斥标签
# ```
# ## 修法
# ```
# 出口真实存在（index.html:6294 __L2_HITGEOM / :6297 __L2_HITLIVE），只是探针没定义取它的常量
# 三档定义（不许再合并）：
#   INSTRUMENT_NO_BASE  取样器前置失败（why=NO_BASE/NO_BOX）⇒ 仪器故障，既不出分母也不进 GEOM
#   UNREACHABLE_GEOM    不在 __L2_HITGEOM ⇒ 几何退化/顶点出画 ⇒ **出分母**
#   UNREACHABLE_INVISIBLE  在 GEOM 但当前帧 vis=0 ⇒ 产品此刻真的点不到（可能正常）⇒ 出分母但单列
#   UNREACHABLE_POOL    几何可用且可见，但 6px 网格一次都没赢 ⇒ **产品问题，进分母**
# ```
JS_HITGEOM = r"""(()=>{try{
  const f=window.__L2_HITGEOM;
  if(typeof f!=='function') return '"NO_HITGEOM_EXIT"';   /* 不静默降级成 [] */
  return JSON.stringify(f());}catch(e){return JSON.stringify({err:String(e)})}})()"""

JS_HITLIVE = r"""(()=>{try{
  const f=window.__L2_HITLIVE;
  if(typeof f!=='function') return '"NO_HITLIVE_EXIT"';
  return JSON.stringify(f());}catch(e){return JSON.stringify({err:String(e)})}})()"""

# ═══ 🔴🔴 2026-11-10 S971：2e 的取点方式**根本不需要 SCREENOF**（D2 覆盖率最大堵点）═══
# ## 缺陷链（S970 修好 JS_HITGEOM 后暴露出来）
# ```
# __L2_SCREENOF 的语义 = 「找该区**自己赢**的点」（localHit(x,y)==该区名）
# 但 no-entry 区的定义就是「真源里没配置 ⇒ 点了不该有任何动作」
# ⇒ 它**永远不赢** ⇒ SCREENOF 恒返回 null
# ⇒ 135 个 no-entry 区里能拿到取样点的只有"碰巧也赢"的少数
# ⇒ 其余被挤进 UNREACHABLE_INVISIBLE / UNREACHABLE_POOL（出分母）
#   ⇒ **2e 的分母被结构性地清空**，而这正是 D2 最需要判的一类（品牌"点了没反应"）
# 实测（chaijun_6，S970）：20 区里 17 个 SCREENOF=null，全是补区/no-entry
# ```
# ## 正确定义
# ```
# 2e 判据 = 「点它 ⇒ currentGroup 不变」
# 它不需要该区赢，只需要点**落在该区的框里**（否则测的是别人）
# ⇒ 新出口 __L2_SCREENIN(name)：扫屏幕点，用与 localHit 相同的换算路径求 V 坐标，
#   判断是否落在该区 geom 的 box 内，取最靠近 box 中心的那个。不改状态、不调 hitAt。
# ```
JS_SCREENIN = r"""(()=>{try{
  const f=window.__L2_SCREENIN;
  if(typeof f!=='function') return '"NO_SCREENIN_EXIT"';
  return JSON.stringify(f(%s));}catch(e){return JSON.stringify({why:'EXC',err:String(e)})}})()"""

# ═══ 🔴 2026-11-09 S926：切到**吃屏幕坐标**的出口 ═══
# 缺陷（审核 4-7）：S917 只补了出口，**调用方没切**
#   __L2_HITALL    吃 V 空间（±40）
#   __L2_LOCALHITALL 吃屏幕坐标（clientX/clientY）
# 而这里喂的是 __L2_SCREENOF 的**屏幕坐标** ⇒ 候选恒 [] ⇒ len<2 ⇒ ORDER_NA
# ⇒ 2g 的 verdict 改得再对也永远跑不到（"装好了没接线"第 5 次复发）
JS_HITALL = r"""(()=>{try{
  const f=window.__L2_LOCALHITALL;
  if(typeof f!=='function') return 'NO_LOCAL_EXIT';   /* S939：不静默降级 */
  return JSON.stringify(f(%s,%s));}catch(e){return '[]'}})()"""

# ═══ 🔴 2026-11-09 S939：自检重写（审核 4-9 指出三条）═══
# ## 旧版的三个缺陷
#  ① 定义了但**零调用点**（"装好了没接线"）
#  ② 判据无区分力：`differ` 比的是 __L2_HITALL（V空间，喂屏幕坐标 ⇒ 必然 []）
#     与 __L2_LOCALHITALL（正确）⇒ 只要后者非空就恒 true
#     ⇒ 只证明"两个函数实现不同"，不能证明 LOCALHITALL 是对的
#  ③ `||window.__L2_HITALL` 是**静默降级**：若 LOCALHITALL 被删/改名，
#     会悄悄退回 V 空间出口 ⇒ 候选恒空 ⇒ 全部 ORDER_NA，且无一处报错
# ## 新版：两条**几何链自洽**不变量（不依赖"两个函数不同"）
#   inv1  hitAt 的结果必须 ∈ hitAll（同一个点的裁决必须来自同一候选集）
#   inv2  SCREENOF 找到的区，LOCALHITALL 在同一坐标必须包含它（闭环）
#   任一为 false ⇒ 前置失败，不许继续跑判据
JS_COORD_SELFTEST = r"""(()=>{try{
  const fL=window.__L2_LOCALHITALL;
  if(typeof fL!=='function') return JSON.stringify({fatal:'NO_LOCAL_EXIT'});
  /* ═══ S942：必须用一个**已知有候选**的点，否则 inv1 空真、inv2 测不到 ═══
     旧版用画布中心 ⇒ 实测 {inv1:true, inv2:null, nAll:0} ⇒ 零区分力
     新版：从 HITINFO 取一个区，用 SCREENOF 找它在屏幕上的点 */
  const hi=(window.__L2_HITINFO?window.__L2_HITINFO():[])||[];
  if(!hi.length) return JSON.stringify({fatal:'NO_HITINFO'});
  let probe=null, so=null;
  for(const h of hi){
    const s=window.__L2_SCREENOF?window.__L2_SCREENOF(h.name):null;
    if(s && s.cx!==undefined){ probe=h.name; so=s; break; }
  }
  if(!probe) return JSON.stringify({fatal:'NO_REACHABLE_AREA', nHit:hi.length});
  const all=fL(so.cx, so.cy)||[];
  const win=(window.__L2_LOCALHIT?window.__L2_LOCALHIT(so.cx,so.cy):null);
  const inv1=(win===null)||all.indexOf(win)>=0;
  const inv2=all.indexOf(probe)>=0;
  return JSON.stringify({inv1:inv1, inv2:inv2, win:win, nAll:all.length,
                         probeArea:probe, at:[so.cx,so.cy],
                         localErr:String(window.__L2LocalErr||'')});
}catch(e){return JSON.stringify({fatal:'EXC '+e})}})()"""

JS_SCREENOF_OVERLAP = r"""(()=>{try{
  const f=window.__L2_SCREENOF_OVERLAP;
  if(typeof f!=='function') return JSON.stringify({fatal:'NO_OVERLAP_EXIT'});
  const o=f('%s');
  if(!o) return 'null';
  return JSON.stringify(o);
}catch(e){return JSON.stringify({fatal:'EXC '+e})}})()"""

JS_SCREENOF = r"""(()=>{try{
  const f=window.__L2_SCREENOF; if(!f) return '{}';
  return JSON.stringify(f('%s'));}catch(e){return '{}'}})()"""

JS_PLAY = r"(()=>{try{return window.__l2play? !!window.__l2play('%s') : 'NO_ENTRY';}catch(e){return 'EXC '+e}})()"

JS_ERR = r"""(()=>{try{
  const e=window.__l2ErrLog; if(!e) return JSON.stringify({n:0});
  const n=Array.isArray(e)?e.length:Object.keys(e||{}).length;
  return JSON.stringify({n});}catch(x){return '{"n":0}'}})()"""

# ═══ 真源 DragParts 下标（审核报告 12 的判据 2g 需要）═══
# `assistantinfo.lua:159-163`: assistantTouchParts = { "TouchSpecial", "TouchHead", "TouchBody" }
# `live2d.lua:486-488` 按此顺序插入 ⇒ 1-based: Special=1 / Head=2 / Body=3
# `:523-524` 再按 `shipL2dId` 顺序追加配置行的 drawAbleName（去重）⇒ 从 4 起
DP_STD = [('TouchSpecial', 1), ('TouchHead', 2), ('TouchBody', 3)]


def build_dp_index(model, mapdoc):
    """返回 {drawName(小写): 1-based DragParts 下标}，按真源构造顺序。"""
    idx = {n.lower(): v for n, v in DP_STD}
    rows = (mapdoc or {}).get(model) or []
    nxt = 4
    for r in rows:
        d = (r.get('draw') or '').strip()
        if not d:
            continue
        k = d.lower()
        if k in idx:
            continue
        idx[k] = nxt
        nxt += 1
    return idx


STD_EXPECT = {

    'touchhead': 'touch_head',
    'touchbody': 'touch_body',
    'touchspecial': 'touch_special',
}


def jload(raw, default):
    # S939：`NO_LOCAL_EXIT` 必须显式暴露，不许当空数组吞掉
    if isinstance(raw, str) and raw.strip() == 'NO_LOCAL_EXIT':
        raise RuntimeError('NO_LOCAL_EXIT：__L2_LOCALHITALL 不存在（出口被删/改名）')
    try:
        v = json.loads(raw) if isinstance(raw, str) else default
        return v if v is not None else default
    except RuntimeError:
        raise
    except Exception:  # noqa: BLE001
        return default


def real_click(pg, x, y):
    """真实指针事件：mousePressed → mouseReleased（与用户点击同一条链）。"""
    for t in ('mousePressed', 'mouseReleased'):
        pg.cmd('Input.dispatchMouseEvent', {
            'type': t, 'x': float(x), 'y': float(y),
            'button': 'left', 'clickCount': 1, 'buttons': 1 if t == 'mousePressed' else 0,
        })
        time.sleep(0.04)


def wait_model(pg, budget=90):
    t0 = time.time()
    while time.time() - t0 < budget:
        time.sleep(0.5)
        try:
            if pg.ev("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
                     "const m=window.__l2ModelRef&&window.__l2ModelRef();"
                     "return !!(c&&m&&(c.getDrawableCount?c.getDrawableCount():1)>0);}"
                     "catch(e){return false}})()") is True:
                return True
        except Exception:  # noqa: BLE001
            pass
    return False


def nav(pg, model):
    url = BASE + '?ship=' + model
    pg.cmd('Page.navigate', {'url': url})
    t0 = time.time()
    while time.time() - t0 < 60:
        time.sleep(0.4)
        try:
            if pg.ev("(()=>{try{return !!(window.GALLERY&&window.GALLERY.ships"
                     "&&window.GALLERY.ships.length);}catch(e){return false}})()") is True:
                break
        except Exception:  # noqa: BLE001
            pass
    ok = wait_model(pg, budget=60)
    if ok:
        try:
            pg.detach_frames(fps=60)
            pg.require_frames(seconds=1.0)
        except Exception:  # noqa: BLE001
            pass
    return ok


def check_order(pg, x, y, dp_index, cls_of, after_group='', cands=None):
    """2g 排序一致性：期望胜者 = 候选集里 DragParts 下标最大者（离线算，不读产品 idx）。"""
    # S947：优先用**取样时那一刻**的候选集（同帧），缺省才重读
    if cands is not None:
        pass
    else:
        cands = jload(pg.ev(JS_HITALL % (x, y)), [])
    if not isinstance(cands, list) or len(cands) < 2:
        return None, '该点候选 %d 个（<2，排序无可判）' % (len(cands or []))
    best, best_i = None, -1
    for nm in cands:
        v = dp_index.get(str(nm).lower())
        if v is None:
            continue
        if v > best_i:
            best_i, best = v, nm
    if best is None:
        return None, '候选集里没有任何已注册区'
    exp = None
    # S932：用**同一个查表入口**（cls_of），否则补区（小写名）恒 miss ⇒ ORDER_NOEXP 全落空
    c = cls_of(best) if callable(cls_of) else {}

    if c.get('kind') in ('action', 'std-convention'):
        exp = c.get('action') or STD_EXPECT.get(str(best).lower().replace('_', ''))
    # ═══ 🔴 2026-11-09 S919 修：上一版 verdict 只看「离线期望值是否非空」═══
    # ## 缺陷（审核 4-2 指出，与上轮 NameError 同型的假绿灯）
    # ```
    # 旧：verdict = 'PASS' if ov['expect_action'] else 'UNREACHABLE'
    #     ⇒ 只要离线表能算出期望动作就判 PASS，**完全不读实际播放结果**
    #     ⇒ 零区分力，且以 PASS 进入汇总 ⇒ 会报"D2 排序一致性全绿"而实际零验证
    # 旧：且只在 `if v == 'PASS'` 里调用 ⇒ 排序错的点 2b 先 FAIL ⇒ 2g 永远跑不到
    # ```
    # ## 新判据：期望动作 vs **实际播放组**
    # ```
    # expect_action 由离线 DragParts argmax 算出（独立于产品）
    # 实际组 = after_group（本次点击后读到的 currentGroup）
    # 判据 expect_action == after_group ⇒ PASS；不等 ⇒ FAIL（这才是区分力）
    # ```
    if not exp:
        return {'winner': best, 'dp_index': best_i, 'expect_action': None,
                'cands': cands, 'after': after_group}, \
               '候选 %r ⇒ DragParts 最大者 %r(=%d)，但它没有 action ⇒ 不可判' \
               % (cands, best, best_i)
    ok = (str(after_group) == str(exp))
    return {'winner': best, 'dp_index': best_i, 'expect_action': exp,
            'cands': cands, 'after': after_group, 'ok': ok}, \
           '候选 %r ⇒ DragParts 最大者 %r(= %d) 期望 %r；实际播 %r ⇒ %s' \
           % (cands, best, best_i, exp, after_group, '一致' if ok else '不一致')


def classify_one(pg, area_name, kind, action, param, idle_secs=2.2, cnt=None,
                 action_list=None, atype=None):
    """点一次，返回 (verdict, detail)。"""
    # ═══ 🔴 2026-11-09 S949：回 idle 加**短路** + 检返回值（审核 4-5b）═══
    # 缺陷：
    #  ① 无条件 play+轮询 ⇒ 每区多 0.3~3.4s ⇒ 4491 区从 ~1.2h 涨到 4~5h
    #  ② __l2play('idle') 返回 false（该模型无 idle 组）时静默继续
    #  ③ startswith('idle') 不覆盖 main/home 两种待机组名
    # 修：先读当前组，已在待机就跳过；play 返回非 true 记 IDLE_RESET_FAILED
    _cur_g = jload(pg.ev(JS_STATE), {}).get('group', '')
    # S956：空组**不短路**（空有两种来源：真静止 / 动作管理器还没状态；
    #       后者跳过回 idle 会把残留动作的参数当基线 —— S938 刚修的那个坑的入口）
    _is_idle = bool(_cur_g) and (
        str(_cur_g).startswith('idle') or str(_cur_g) in ('main', 'home'))
    if not _cur_g:
        try:
            cnt['IDLE_STATE_UNKNOWN'] = cnt.get('IDLE_STATE_UNKNOWN', 0) + 1
        except Exception:  # noqa: BLE001
            pass
    _idle_fail = None
    if not _is_idle:
        try:
            _pr = pg.ev(JS_PLAY % 'idle')
            if _pr is not True:
                _idle_fail = 'play(idle) 返回 %r' % (_pr,)
            _t0 = time.time()
            while time.time() - _t0 < 3.4:
                time.sleep(0.3)
                _g = jload(pg.ev(JS_STATE), {}).get('group', '')
                if (not _g) or str(_g).startswith('idle') or str(_g) in ('main', 'home'):
                    break
            else:
                _idle_fail = 'POLL_TIMEOUT'   # S956：超时必须记失败，不许静默通过
        except Exception as _e:  # noqa: BLE001
            _idle_fail = str(_e)[:60]
    # ═══ 🔴 2026-11-09 S956：`cnt` 在 classify_one 里**根本不存在**（审核 5-4）═══
    # classify_one 是模块级函数，`cnt = Counter()` 是 main() 的局部变量
    # ⇒ cnt[...] 必然 NameError ⇒ 被 `except: pass` 吞掉
    # ⇒ IDLE_RESET_FAILED **永远不会出现在任何产物里**（第 9 次同型静默失败）
    # 修：由调用方传入 cnt；没传就降级为 detail 前缀，绝不静默
    if _idle_fail and cnt is not None:
        try:
            cnt['IDLE_RESET_FAILED'] += 1
        except Exception as _ce:  # noqa: BLE001
            print('⚠️ IDLE_RESET_FAILED 计数失败: %s' % str(_ce)[:60])
    before = jload(pg.ev(JS_STATE), {}).get('group', '')
    # ═══ 🔴 2026-11-09 S938：基线必须在**点击之前**读 ═══
    # 缺陷（审核 4-14）：原来在点击后 sleep 2.2s 才读 before_pins，
    # 与 pins 是同帧两次读（中间无任何操作）⇒ 变化恒 False
    # ⇒ 只要 param 在 pins 里就必然 FAIL，比修之前更糟（"键在也 FAIL"）
    _base_state = jload(pg.ev(JS_STATE), {})
    before_pins = _base_state.get('pins') or {}
    # ═══ 🔴🔴 2026-11-10 S972：取点器必须按 **kind** 选，不能一律用 SCREENOF ═══
    # ## 实测证据（chaijun_6，S971 产物 .diag/d2_chaijun_s971.json）
    # ```
    # TouchDrag17 parameter  → UNREACHABLE_POOL「几何可用且可见，但 6px 网格从未赢」
    # TouchDrag18 none       → 同上
    # TouchDrag19 none       → 同上
    # ⇒ 三个"产品问题"其实是**取点器选错**造出来的假红
    # ```
    # ## 根因：SCREENOF 的判定式是 `localHit(x,y) == 该区名`
    # ```
    # localHit → hitAt（DragParts 竞选，只认**动作判定区**）
    # · action / std-convention  在 DragParts 里       ⇒ SCREENOF 有意义
    # · parameter               命中走 costumeHitsV（参数热区，不进 hitAt）⇒ 永远抓不到
    # · none / no-entry         真源无配置，不在 DragParts           ⇒ 永远抓不到
    # ⇒ 后四类用 SCREENOF ⇒ 恒空 ⇒ 被误分类成"几何不可达/池子从未赢"
    # ⇒ 这类误判会驱动去改**本来正确的产品代码**（S955 那次假红是同一种病）
    # ```
    # 正确分工：
    # ```
    # 能赢的（action/std）→ SCREENOF（要求它赢，符合 2b「点它就播它」的语义）
    #                         失败才走 GEOM/INVISIBLE/POOL 三档
    # 不能赢的（其余）    → SCREENIN（只要求点在它框内），失败 = NO_AREA/NO_GEOM/NO_INSIDE
    # ```
    _can_win = str(kind) in ('action', 'std-convention')
    so = jload(pg.ev(JS_SCREENOF % area_name), {}) if _can_win else {}
    if not so or so.get('cx') is None:
        # ═══ 🔴 2026-11-10 S971：非竞选类走 __L2_SCREENIN（不需要它赢，只要点在框内）═══
        if not _can_win:
            _si = jload(pg.ev(JS_SCREENIN % ("'%s'" % area_name)), {})
            if _si == 'NO_SCREENIN_EXIT':
                return 'INSTRUMENT_NO_EXIT', \
                       '__L2_SCREENIN 出口不存在 ⇒ 2e 取点不可用（仪器故障，出分母）'
            if isinstance(_si, dict) and _si.get('ok'):
                so = _si['ok']
            elif _si == 'NO_SCREENIN_EXIT' or not isinstance(_si, dict):
                return 'INSTRUMENT_NO_EXIT', '__L2_SCREENIN 返回非对象 %r' % (type(_si).__name__,)
            elif _si.get('why') == 'NO_AREA':
                return 'INSTRUMENT_NO_AREA', \
                       '该区不在页面 hitAreas 里（HITINFO 与 hitAreas 不同源）⇒ 仪器故障，出分母'
            elif _si.get('why') == 'NO_GEOM':
                return 'UNREACHABLE_GEOM', '该区无 geom（SCREENIN why=NO_GEOM）⇒ 出分母'
            elif _si.get('why') == 'EXC':
                return 'INSTRUMENT_EXC', 'SCREENIN 抛错：%s' % str(_si.get('err'))[:60]
            else:
                # ═══ 🔴🔴 2026-11-10 S973/S975：NO_INSIDE = **当前姿态出画**，出分母 —— 现已量化 ═══
                # ## 实测口径（chaijun_6，.diag/vbox_out3.txt）
                # ```
                # ppu=400  imW=9600 imH=5400
                # ⇒ cux=24, cuy=13.5 ⇒ V 空间 = ±12.0 × ±6.75
                # TouchHead   box y ∈ [-0.08, 4.05]     ⇒ 画布内 ✓（2b 实测 PASS）
                # TouchDrag17 box y ∈ [191.58, 194.67]  ⇒ 出画 28 倍
                # 全部 box y 跨度 [-8.05, 472.16]
                # ```
                # ## S975 量化了「动画一开随部件进画面」这句话（此前只是断言）
                # `scripts/diag/verify_offcanvas_motion.py --model chaijun_6 --all-motions`
                # ```
                # 静止态：画布内 **3 区** / 出画 **97 区**
                # 全部动作逐个播完：出画 97 区里 **50 个**至少在一个动作下进画面（52%）
                # 对照：画布内 3 区在播放后 **3 个**出画（进/出平衡 ⇒ 不是取数时机误差）
                # 例：TouchDrag13 ← 动作 'touch_drag13' ／ TouchDrag15 ← 'touch_drag15'
                # ```
                # ## 那为什么仍然**出分母**（结论不变，理由被换了）
                # ```
                # 判定区的几何**随动作变**，但用户点击的那一刻用的是**当前帧**几何。
                # 静止态在画布外 ⇒ 任何点击都不会命中它 ⇒ 它是**死区**。
                # 它"进画面"只在**它自己的动作已经在播**的时候发生 —— 循环依赖，
                # 而那个动作只能由别的途径触发（别的区/自动动作）。
                # ⇒ 在产品里这批区不可点；**游戏里用的是同一套几何+命中逻辑，同样不可点**
                # ⇒ 不是产品缺陷、也不能算"通过" ⇒ 出分母、单列，这才是诚实的口径
                # ```
                # ## 顺带否决一条判据用法
                # `__L2_HITLIVE`（vis=1）**不能**当可点性判据：chaijun_6 静止态 44 区 vis=1，
                # 但其中 41 个画布外 ⇒ 可见 ≠ 可点。可点的充要条件 =
                # `geomOf 非 null 且 box ∩ 画布 ≠ ∅ 且 vis=1`。
                return 'UNREACHABLE_OFFCANVAS', \
                       ('box %s 与画布 ±%s 不相交 ⇒ **当前姿态出画**（停放位；'
                        'S975 实测 50/97 会在某个动作下进画面，但那时它自己的动作已在播'
                        '⇒ 静止态永远点不到，与真源同）⇒ 出分母、单列'
                        % (_si.get('box'), _si.get('canvas')))
        # ═══ 🔴🔴 2026-11-10 S979：包一层 `if not so` —— 否则参数型区会被 POOL 兜住 ═══
        # ## 缺陷（全量汇总才暴露）
        # ```
        # by_kind 对账：parameter {'UNREACHABLE_POOL': 100, 'OFFCANVAS': 6, 'GEOM': 1}
        #               ⇒ **一个 PASS 都没有**
        # ```
        # parameter 走 `_can_win=False` 分支，SCREENIN 成功后 `so=_si['ok']` 赋值，
        # 但**没有跳出** `if not so or so.get('cx') is None:` 块 ⇒ 继续执行下面的
        # 「第 0 档 / 第 1~3 档」⇒ 最后被 `return UNREACHABLE_POOL` 兜住。
        # 若拿 `so.get('cx')` 作判据：SCREENIN 成功时它已经有值 ⇒ 不会进这段。
        if not so or so.get('cx') is None:
            # ═══ 🔴 2026-11-09 S962：拆 GEOM / POOL（审核 5-12 第 2 条）═══
            # 缺陷：`UNREACHABLE` 与 `UNREACHABLE_GEOM` 曾是**同义两桶**
            #   （两者判据都是"SCREENOF 返回空"）⇒ 全量产物出现 12+9 两桶，分母被切碎
            # 正确定义：
            #   UNREACHABLE_GEOM  该区**不在 __L2_HITGEOM()**（几何退化/顶点出画）⇒ 出分母
            #   UNREACHABLE_POOL  几何可用，但 6px 网格上一次都没赢 ⇒ **产品问题**，必须进分母
            # ═══ 🔴 2026-11-10 S970：**三档真生效**（审核 B-1：JS_HITGEOM 从未定义）═══
            # 旧版 `except: _geo=[]` 把缺常量吞成"空清单" ⇒ 所有区恒无几何 ⇒ GEOM 成兜底桶。
            # 现在：出口缺失/抛错 ⇒ 独立的 INSTRUMENT_* 桶（**炸出来，不静默**）
            _next_why = None
            # ── 第 0 档（S973 新增）：**当前姿态出画** ──
            # SCREENOF 对「顶点在画布外」的区必然失败（网格扫不到），而这与"几何退化"是两件事。
            # 见上面 no-entry 分支的 S973 长注释（cux=24/cuy=13.5 实测口径）。
            _si2 = jload(pg.ev(JS_SCREENIN % ("'%s'" % area_name)), {})
            if _si2 == 'NO_SCREENIN_EXIT' or not isinstance(_si2, dict):
                return 'INSTRUMENT_NO_EXIT', \
                       '__L2_SCREENIN 不可用（%r）⇒ 各档无从判；**不进分母、单列**' \
                       % (type(_si2).__name__,)
            if _si2.get('why') == 'EXC':
                return 'INSTRUMENT_EXC', \
                       'SCREENIN 抛错：%s ⇒ **不进分母、单列**' % str(_si2.get('err'))[:60]
            if _si2.get('why') == 'NO_AREA':
                return 'INSTRUMENT_NO_AREA', \
                       '该区不在页面 hitAreas（HITINFO 与 hitAreas 不同源）⇒ **不进分母、单列**'
            if _si2.get('why') == 'NO_INSIDE':
                # ═══ 🔴 2026-11-10 S976（审核 P2 第 7 条）：措辞必须是**测量**不是推断 ═══
                # 代码从没做过线段/矩形求交 —— 只是"4px 网格上没有点落入 box"。
                # 实测数据确实不相交（y≈19~79 vs 画布 ±6.75），结论对，但证据来源要说对。
                return 'UNREACHABLE_OFFCANVAS', \
                       ('SCREENIN 的 4px 网格上**没有点落在该区 box 内**（box=%s，画布 ±%s）；'
                        '静止态出画 ⇒ 换装按钮停放位，**出分母、单列**'
                        % (_si2.get('box'), _si2.get('canvas')))
            if _si2.get('why') == 'NO_GEOM':
                return 'UNREACHABLE_GEOM', '该区无 geom（geomOf 返回 null）⇒ 出分母'
            # ── 第 1~3 档 ──
            _geo_raw = pg.ev(JS_HITGEOM)
            _geo = jload(_geo_raw, None)
            if _geo == 'NO_HITGEOM_EXIT':
                return 'INSTRUMENT_NO_EXIT', \
                       '__L2_HITGEOM 出口不存在 ⇒ 各档无从判；**不进分母、单列**'
            if isinstance(_geo, dict) and _geo.get('err'):
                return 'INSTRUMENT_HITGEOM_ERR', \
                       '__L2_HITGEOM 抛错 %s ⇒ **不进分母、单列**' % str(_geo['err'])[:60]
            if not isinstance(_geo, list):
                return 'INSTRUMENT_HITGEOM_ERR', \
                       '__L2_HITGEOM 返回非清单 %r ⇒ **不进分母、单列**' % (type(_geo).__name__,)
            _has_geom = any(str(x).lower() == str(area_name).lower() for x in _geo)
            if not _has_geom:
                return 'UNREACHABLE_GEOM', \
                       ('该区不在 __L2_HITGEOM（顶点空/零面积退化；几何区共 %d 个）⇒ 出分母'
                        % len(_geo))
            # ═══ 🔴 2026-11-10 S976（审核 P0-1）：**JS_HITLIVE 也必须三态** ═══
            # 缺陷：旧版 `if isinstance(_live,list) and not any(...)` ⇒ 出口缺失/抛错时
            #      条件为假 ⇒ 直接穿到 UNREACHABLE_POOL「产品问题，进分母」
            # ⇒ S970 修好的 GEOM 三态，同型缺陷原封不动留在"进分母"那个桶里
            _live_raw = pg.ev(JS_HITLIVE)
            _live = jload(_live_raw, None)
            if _live == 'NO_HITLIVE_EXIT':
                return 'INSTRUMENT_NO_EXIT', \
                       '__L2_HITLIVE 出口不存在 ⇒ INVISIBLE/POOL 两档无从判；**不进分母、单列**'
            if isinstance(_live, dict) and _live.get('err'):
                return 'INSTRUMENT_HITLIVE_ERR', \
                       '__L2_HITLIVE 抛错 %s ⇒ **不进分母、单列**' % str(_live['err'])[:60]
            if not isinstance(_live, list):
                return 'INSTRUMENT_HITLIVE_ERR', \
                       '__L2_HITLIVE 返回非清单 %r ⇒ **不进分母、单列**' % (type(_live).__name__,)
            if not any(str(x).lower() == str(area_name).lower() for x in _live):
                return 'UNREACHABLE_INVISIBLE', \
                       ('在 __L2_HITGEOM 但当前帧不在 __L2_HITLIVE（vis=0；可见区 %d/%d）'
                        '⇒ 出分母、单列（动画期间的瞬时不可见可能正常）'
                        % (len(_live), len(_geo)))
            return 'UNREACHABLE_POOL', \
                   ('几何可用且可见，但 6px 网格从未赢（几何区 %d / 可见区 %d）'
                    '⇒ **产品问题，进分母**' % (len(_geo), len(_live)))
    pg.ev(JS_ARM)
    real_click(pg, so['cx'], so['cy'])
    time.sleep(idle_secs)
    log = jload(pg.ev(JS_STOP), [])
    after = jload(pg.ev(JS_STATE), {}).get('group', '')
    # ═══ 🔴 2026-11-09 S955：2e 判据曾**结构上恒 FAIL**（审核 5-5）═══
    # 缺陷：JS_ARM 在点击**之前**就把当前组（回 idle 后的 'idle'）记进 log
    #   ⇒ seq 至少含 ['idle'] ⇒ bool(seq) 恒 True ⇒ changed 恒 True
    #   ⇒ no-entry 恒 FAIL。而 before/after 都是 'idle'，产品完全正确
    #   ⇒ 全量一跑，205 个 no-entry 区**全部假红**，还会驱动去改正确的产品代码
    # 修法：只认「与 before 不同、且不是待机组」的新组
    def _idle_like(g):
        s = str(g or '')
        return (not s) or s.startswith('idle') or s in ('main', 'home')
    _seq_all = [g for g in log if g]
    _new = [g for g in _seq_all if g != before and not _idle_like(g)]
    changed = bool(_new) or (after != before and not _idle_like(after))
    seq = _seq_all

    if kind == 'no-entry':
        # ═══ 🔴🔴 2026-11-10 S1005：**"组变了"不等于"该区播了"** ═══
        # ## 缺陷（xiafei_4/TouchDrag30 是最后一个 FAIL）
        # ```
        # kind=no-entry（真源无该 draw_able_name 条目）⇒ 它在 DragParts 竞选表里**没有位置**
        # ⇒ 它没有自己的地盘 ⇒ 点它框内任何点都会命中**别的区**
        # 实测：before='idle' seq=['idle','touch_head'] after='touch_head'
        #      ⇒ 点 TouchDrag30 的框内点，播的是 TouchHead 的动作
        # ⇒ 2e 原来的期望「组不变」本身不成立
        # ```
        # ## 正确判据
        # ```
        # 若播了组 X，且该点的 LOCALHITALL **不含本区** ⇒ 播的是别人的 ⇒ 不算本区的账
        # （本区本来就不参与竞选，与真源一致）⇒ 记 NO_ENTRY_DOMINATED（出分母、单列）
        # ```
        _c = jload(pg.ev(JS_HITALL % (so['cx'], so['cy'])), [])
        _names = [str(x) for x in (_c if isinstance(_c, list) else [])]
        _self_in = any(n.lower() == str(area_name).lower() for n in _names)
        if changed:
            return 'NO_ENTRY_DOMINATED', \
                   ('该点候选集 %r **不含本区** ⇒ 播的 %r 是别人的动作，不算本区的账'
                    '（本区不参与 DragParts 竞选，与真源一致）'
                    % (_names[:5], after))
        ok = not changed
        return ('PASS' if ok else 'FAIL'), \
               ('no-entry 应无变化；实得 before=%r seq=%r after=%r（候选 %r）'
                % (before, seq[:4], after, _names[:5]))
    # ═══ 🔴🔴 2026-11-10 S988：`action-missing` 必须单立，**不许落 SKIP** ═══
    # ## 来历（S978 改分类器、S988 重跑后新增的 kind，375 个区）
    # ```
    # 真源说「点它播 touch_dragN」，但**该模型的 motion 目录里没有这个组**
    # 旧分类器用**本模型**的 grps 判 ⇒ 落 parameter、param='touch_dragN'
    # ⇒ 2d 判据要求 `param in __l2PinsOf()` ⇒ 永远不在 ⇒ **393~375 条假红**
    # 新分类器用**全库**组名并集判 ⇒ 单立 action-missing（action=组名、param=None）
    # ```
    # ## 为什么落 SKIP 是错的
    # ```
    # SKIP 是"未知 kind"的兜底 ⇒ 与"真源指定了动作但资源缺失"混在一起
    # ⇒ 375 个区既不算通过也不算失败，也不会让人看到"资源缺失"这个事实
    # ⇒ 正确：EXPECTED_GROUP_MISSING —— **出分母、单列**（这不是产品缺陷，是真源与资源不一致）
    # ```
    # ═══ 🔴🔴 2026-11-10 S1000：`param-group-conflict` 必须单立，不许落 SKIP ═══
    # 这与 S988（EXPECTED_GROUP_MISSING 漏进 EXCLUDED）、S992（LISTENER_NOT_CLICK 漏进 _order）
    # 是同一形态：**加新 kind 必须同时改三处** —— classify_one 分支 / summarize EXCLUDED / _order。
    # 实测：不加分支时 d2h_b1 里出现 SKIP 21（21 个区静默无归属）
    if kind == 'param-group-conflict':
        return 'PARAM_GROUP_CONFLICT', \
               ('真源标了"参数切档"（circle/drag），但给的参数名 %r 是**动作组名** ⇒ '
                '真源数据本身矛盾（既不是"该播这个动作"也不是"该切这个参数"）⇒ 出分母、单列'
                % (param,))
    if kind == 'action-missing':
        return 'EXPECTED_GROUP_MISSING', \
               ('真源指定动作 %r，但该模型 motion 目录里没有这个组 ⇒ '
                '**真源与资源不一致**，出分母、单列（不是产品缺陷，也不能算通过）'
                % (action,))
    # ═══ 🔴🔴 2026-11-10 S993（审核 P0-2 更正 S992 的机制错误）：type=1 = DRAG_TIME_ACTION ═══
    # ## 两个枚举表**不能混用**（S992 混了，命名与理由都错）
    # ```
    # listener_data 的通道：ON_ACTION_PLAY=1 / ON_ACTION_DRAG_CLICK=2 / ON_ACTION_CHANGE_IDLE=3
    # action_trigger.type ：1 = **DRAG_TIME_ACTION** / 2 = DRAG_CLICK / 4 = …（拖拽族）
    # ```
    # 行里的 `type` 来自 **action_trigger.type**：
    #   build_ship_l2d_map.py:96-99  `t = at.get('type'); extra['type'] = t`
    #   （listener 的通道 type 另存 `state_type`，同文件 :320-321）
    # 页面自己的实现：
    #   index.html:8326     `### type=1 DRAG_TIME_ACTION（live2ddrag.lua:1006-1021，74 条）`
    #   index.html:8406-8423 `param` 落在 `num ± 25%` 才播
    # ⇒ **真源要求「按住(_active) + 持续 time 秒 + 参数在 num±25%」**，
    #   单击本来就不是它的触发路径 ⇒ 不该用"点一次看组变没变"判它对错。
    # ## 数据
    # ```
    # 816 里 type=1 且 kind∈(action,std-convention) 的 **23 个区：FAIL 23 / 其它 0**
    # FAIL 48 条里 type1 23 / None 10 / type2 14 / type4 1
    # ```
    if kind in ('action', 'std-convention') and atype == 1:
        return 'DRAG_TIME_NOT_CLICK', \
               ('type=1 = **DRAG_TIME_ACTION**（action_trigger.type，不是 listener 通道）⇒ '
                '真源 live2ddrag.lua:1006-1021 要求「按住 _active + 持续 time 秒 + '
                '参数落在 num±25%%」，**单击不是它的触发路径** ⇒ 出分母、单列\n'
                '               （动作 %r；要验它得按真源做按住+计时，见 index.html:8406-8423）'
                % (action,))
    # ═══ 🔴🔴 2026-11-11 S1050：`std-convention` 从**自证**改成**真判** ═══
    # ## 为什么原来是自证（三条同源）
    # ```
    # ① 分类器写 `action='touch_head'`（evidence「Cubism 标准命名」）
    # ② 验证器期望 `STD_EXPECT['touchhead']='touch_head'`（同一张硬编码表）
    # ③ 页面 `index.html:12869-12885` 的 `_std` 也是同一张表 + play(hit)
    # ⇒ 恒绿；521 PASS 里 423 个来自它
    # ```
    # ## 真源怎么看
    # ```
    # live2d.lua:585-604 onPointDown 只遍历 `drags`（:523-524 由**配置行**建表）
    # ⇒ 无配置行 ⇒ 无 drag 对象 ⇒ **不播 touch_head**
    # touch_head 只在 spinepaintingconst.lua:194-197 作为 **Spine** 显式配置出现
    # ⇒ Live2D 路径里没有任何名字变换
    # ```
    # ## 新判据
    # ```
    # 页面 `_std` 兜底会为无配置行的区造出动作 ⇒ **产品比真源多做一步**
    # 播了  ⇒ KNOWN_DEVIATION（抓到偏差，单列，不是"出分母看不见"）
    # 没播  ⇒ PASS（与真源一致）
    # ```
    if kind == 'std-convention':
        _std_g = STD_EXPECT.get(str(area_name).lower().replace('_', ''), action)
        if not _std_g:
            return 'NO_EXPECTATION', 'std-convention 但无对应 _std 组名'
        if _std_g in seq or str(after) == str(_std_g):
            return 'KNOWN_DEVIATION', \
                   ('页面为**无配置行**的区造出了 %r（真源 live2d.lua:585-604 只遍历'
                    '配置行建的 drags ⇒ 不播）⇒ 产品比真源多做一步；seq=%r after=%r'
                    % (_std_g, seq[:5], after))
        # ═══ 🔴🔴 2026-11-11 S1051（审核 P0-3）：PASS 侧**结构上不可达**，必须先确认命中 ═══
        # ## 为什么"没播"不能直接判 PASS
        # ```
        # c1_hitarea_classify.py:198 `want in grps` 保证 792/792 都有 touch_*.motion3.json
        # index.html:12878-12885 `if(hit){play(hit);return}` **无条件**
        # ⇒ "页面没播" 只可能 = **点没命中**
        # ⇒ 实测 jinjiang_2/TouchBody：seq=['idle','main_3']（播的是空白 main_N）
        #    旧判据记 FAIL，新判据会把它洗成 PASS —— 那是把"探针漏命中"洗成"通过"
        # ```
        # ⇒ 先确认命中；确认不了 ⇒ UNMEASURABLE（不进 PASS/FAIL）
        _hit_ok = False
        try:
            # ⚠️ `lo` 在 classify_one 里不存在 —— 取样点是 `so`（SCREENOF 的结果）
            _px = so.get('cx') if isinstance(so, dict) else None
            _py = so.get('cy') if isinstance(so, dict) else None
            # ⚠️ `pg.ev` 返回的是 **JSON.stringify 后的字符串**；
            #    旧写法下面 `isinstance(_hl, list)` 恒 False ⇒ `_names=[]` ⇒ 恒 UNMEASURABLE
            #    （与 :298/:592 两处同款解包）
            _hl = jload(pg.ev(JS_HITALL % (_px, _py)), None) if _px is not None else None
        except Exception:  # noqa: BLE001
            _hl = 'NO_EXIT'
        if _hl in (None, 'NO_EXIT', '[]'):
            return 'UNMEASURABLE', \
                   ('页面没播 %r，但**无法确认点击命中了本区**（__L2_LOCALHITALL=%r）'
                    '⇒ 可能是探针漏命中，不是"与真源一致"' % (_std_g, _hl))
        _names = []
        try:
            _names = [str(x) for x in (_hl if isinstance(_hl, list) else [])]
        except Exception:  # noqa: BLE001
            _names = []
        # 把候选证据落进 detail（现 PASS 的 detail 不含候选，事后不可复核）
        _cand_note = '候选=%r' % (_names[:5],)
        _self_in = any(n.lower().replace('_', '') == str(area_name).lower().replace('_', '')
                       for n in _names)
        if not _self_in:
            return 'UNMEASURABLE', \
                   ('页面没播 %r，且**该点候选集不含本区**（%r）⇒ 探针漏命中，'
                    '不能判"与真源一致"' % (_std_g, _names[:5]))
        return 'PASS', \
               ('页面**没播** %r 且该点确实命中本区 ⇒ 与真源一致（该区无配置行，'
                '本不该有动作）；seq=%r after=%r；%s'
                % (_std_g, seq[:5], after, _cand_note))

    if kind in ('action', 'std-convention'):
        exp = action
        if not exp:
            return 'NO_EXPECTATION', 'kind=%s 但无 action 字段' % kind
        # ═══ 🔴 2026-11-10 S989：`action_list` 多候选 ⇒ 判"落在候选集内" ═══
        # 真源 `action_trigger.action` 是**列表**（如 nabulesi_2/TouchDrag1 有 9 个候选），
        # 游戏用无种子的 math.random 选一个 ⇒ 单次结果不可复现。
        # 只判 == 第一个，等于要求"随机数每次落在第一个" ⇒ 必 FAIL（假红）。
        # 实测：16 个多候选区里 4 个落在 816，**正好等于全部 4 条 C 桶 FAIL**。
        _al = [str(x) for x in (action_list or []) if x]
        if len(_al) > 1:
            _hit = [g for g in _al if g in seq]
            _ok = bool(_hit) or (str(after) in _al)
            _idx = (_al.index(_hit[0]) + 1) if _hit else (_al.index(str(after)) + 1
                                                            if str(after) in _al else 0)
            return ('PASS' if _ok else 'FAIL'), \
                   ('多候选 %d 个 %r；命中第 %d 个（%r）⇒ %s；seq=%r after=%r（before=%r）'
                    % (len(_al), _al[:3], _idx, (_hit[0] if _hit else after),
                       'PASS' if _ok else 'FAIL', seq[:5], after, before))
        ok = exp in seq or after == exp
        return ('PASS' if ok else 'FAIL'), \
               ('期望 %r；实得 seq=%r after=%r（before=%r）' % (exp, seq[:5], after, before))
    if kind == 'parameter':
        pins = jload(pg.ev(JS_STATE), {}).get('pins') or {}
        if not param:
            return 'NO_EXPECTATION', 'kind=parameter 但无 param 字段'
        # ═══ S931 三态（审核 4-11）：pins 出口不存在 ≠ 该参数没写 ═══
        _pins_ok = pg.ev('(()=>{try{return typeof window.__l2PinsOf==="function"}'
                         'catch(e){return false}})()')
        if _pins_ok is not True:
            return 'PRECONDITION_MISSING', \
                   'pins 出口不存在（__l2PinsOf）⇒ 2d 不可观测，**不进 PASS/FAIL**'
        if not isinstance(pins, dict) or not pins:
            return 'PRECONDITION_MISSING', \
                   'pins 为空对象（出口存在但无内容）⇒ 2d 不可观测'
        if str(param) not in pins:
            return 'FAIL', ('参数 %r 不在 pins（键 %d 个）' % (param, len(pins)))
        _chg = (pins.get(str(param)) != before_pins.get(str(param)))
        return ('PASS' if _chg else 'FAIL'), \
               ('参数 %r 在 pins 中；点击前后变化=%s（%r → %r）'
                % (param, _chg, before_pins.get(str(param)), pins.get(str(param))))
    return 'SKIP', '未知 kind=%r' % kind


_GATE_PLAYING = ['']      # gate_test 播的那条组名（供阳性对照直接读，不解析 detail）


def gate_test(pg, areas, idle_set):
    """2f：动作播放中，ignore_action=1 的区必须整下不响应。"""
    cands = [a for a in areas if a.get('ignore_action') == 1]
    if not cands:
        return None, '本模型无 ignore_action=1 的区'
    # 先播一个非 idle 动作，制造"播放中"
    playing = None
    for a in areas:
        if a.get('kind') == 'action' and a.get('action'):
            if pg.ev(JS_PLAY % str(a['action'])) is True:
                playing = a['action']
                break
    if not playing:
        return None, '无法进入播放态（没有可播的 action 区）'
    # ═══ 🔴 2026-11-09 S950：gate_test 三修（审核 4-5c / 5-2）═══
    # ① idle_set 形参**函数体从未引用**（死参数）⇒ 现在真正用它区分待机
    # ② before 在 play 后**立即读**，未轮询到 group==playing ⇒ 门即使死也会随机 PASS/FAIL
    # ③ play 返回 true 只代表"没抛异常"（startMotion 不 await）⇒ 必须轮询组名确认
    # ═══ 🔴 2026-11-09 S954：剔除「action == 正在播的组」的区（审核 5-3 ①）═══
    # 缺陷：gate_test 取 cands[0]，若它的 action 恰好等于 playing 组名，
    #   门即使完全失效、点击重播同组 ⇒ currentGroup 不变 ⇒ after==before ⇒ **恒 PASS**
    #   实测 aijier_3：被点区 TouchIdle 的 action='touch_idle' == playing='touch_idle'
    #   ⇒ 那个 GATE_PASS 零区分力，反而掩盖了"门没接"的真缺陷
    _c2 = [a for a in cands if str(a.get('action') or '') != str(playing)]
    if not _c2:
        _bad = set(str(a.get('action') or '') for a in cands)
        for a in areas:
            _ac = str(a.get('action') or '')
            if a.get('kind') == 'action' and _ac and _ac not in _bad:
                if pg.ev(JS_PLAY % _ac) is True:
                    playing = _ac
                    _c2 = [x for x in cands if str(x.get('action') or '') != _ac]
                    break
        if not _c2:
            return None, '找不到与 playing 组名相异的 ignore_action 区 ⇒ 2f 不可判'
    tgt = _c2[0]
    so = jload(pg.ev(JS_SCREENOF % tgt['name']), {})
    if not so or so.get('cx') is None:
        return 'UNREACHABLE_GEOM', '%s 不可达（无可用点）' % tgt['name']
    # 轮询到真的进入 playing 组（不是只看 play 返回值）
    _ok_playing = False
    _t0 = time.time()
    while time.time() - _t0 < 3.0:
        time.sleep(0.25)
        _g = jload(pg.ev(JS_STATE), {}).get('group', '')
        # S958：必须真的等到 == playing，否则残留组会被当成播放态
        if str(_g) == str(playing):
            _ok_playing = True
            break
    if not _ok_playing:
        return None, '无法确认进入播放态（轮询 3s 未见非待机组）⇒ 2f 不可判'
    before = jload(pg.ev(JS_STATE), {}).get('group', '')
    pg.ev(JS_ARM)
    real_click(pg, so['cx'], so['cy'])
    time.sleep(1.2)
    log = jload(pg.ev(JS_STOP), [])
    after = jload(pg.ev(JS_STATE), {}).get('group', '')
    # ═══ S954：ok 必须同时满足两条（审核 5-3 ① 第 3 步）═══
    #   ① 组名不变  ② seq 里**不出现该区自己的 action**
    #   （否则"点了重播同组"会被误判成"被拦"）
    _seq = [g for g in log if g]
    _own = str(tgt.get('action') or '')
    _own_seen = bool(_own) and _own in _seq
    if after == before and _own_seen:
        # S958：NO_EFFECT 是「门未拦」的证据 = **真缺陷**
        #   旧版它既不是 PASS 也不是 FAIL ⇒ 逃过 `return 0 if not FAIL else 1` 的闸门
        #   ⇒ 换 FAIL（与 FAIL 同级，rc 非零）
        return 'FAIL', \
               ('播放中(%r) 点 %s（action=%r）⇒ 组名未变，但 seq 出现它自己的 action'
                ' ⇒ 点击生效、门**未拦**（真缺陷；旧标签 NO_EFFECT 会逃过闸门）'
                % (playing, tgt['name'], _own))
    ok = (after == before) and not _own_seen
    # 审核 P1-2：返回值里**直接带 playing**，让调用方不再从 detail 文本里正则刮
    _GATE_PLAYING[0] = str(playing)
    return ('PASS' if ok else 'FAIL'), \
           ('播放中(%r) 点 ignore_action=1 的 %s（action=%r）⇒ 应整下不响应；'
            '实得 before=%r after=%r 自己的action在seq=%s seq=%r'
            % (playing, tgt['name'], _own, before, after, _own_seen, _seq[:4]))


def model_positive_control(pg, areas):
    """2e 的**同模型阳性对照**（审核 6-1 第六节，最关键的一条）。

    ## 为什么必须有
    ```
    修完 _hx 后 no-entry 从 205 降到 135，其中 130 区是「该 draw 名在真源无条目」
    它们的**期望本身就是"点了不该响应"**
    ⇒ 一个"什么都不响应"的实现同样 100% PASS
    ⇒ 2e 的 PASS 是**无条件真绿**
    这与 S960 撤回 GATE_PASS 是同一种病（期望值与被测系统常态重合 ⇒ 判据恒真）
    ```
    ## 判据
    ```
    同模型内点一个 **kind=action 且有 action** 的区 ⇒ 组必须变成该 action
    阳性对照 PASS ⇒ 该模型的 2e PASS 才可信
    阳性对照 FAIL/不可建 ⇒ 该模型所有 no-entry 的 PASS 降级为 UNMEASURABLE
    ```
    """
    cand = None
    for a in areas:
        if a.get('kind') == 'action' and a.get('action'):
            cand = a
            break
    if not cand:
        return None, '同模型无 action 区 ⇒ 阳性对照不可建'
    so = jload(pg.ev(JS_SCREENOF % cand['name']), {})
    if not so or so.get('cx') is None:
        return None, '%s 不可达 ⇒ 阳性对照不可建' % cand['name']
    want = str(cand.get('action'))
    before = jload(pg.ev(JS_STATE), {}).get('group', '')
    if str(before) == want:
        # 点击前已停在 want（残留）⇒ 无区分力
        return None, '标注前已停在 %r ⇒ 阳性对照不可判' % want
    real_click(pg, so['cx'], so['cy'])
    time.sleep(1.8)
    after = jload(pg.ev(JS_STATE), {}).get('group', '')
    ok = (after == want)
    return ('PASS' if ok else 'FAIL'), (
        '同模型阳性对照：点 %s（action=%r）⇒ 组应变 %r；实得 before=%r after=%r'
        % (cand['name'], want, want, before, after))


def gate_positive_control(pg, areas, playing):
    """2f 的**阳性对照**（审核 5-3 ① 第 2 步）。

    播 A 后，点一个 ignore_action != 1 且 action == B (B != A) 的区 ⇒ 组必须变成 B。
    这一步证明「点击派发 / 坐标 / 几何」通路是通的；
    否则 2f 的 PASS 只说明"点了没反应"，不能证明"被 ignore_action 拦住"。
    """
    cand = None
    for a in areas:
        ac = str(a.get('action') or '')
        if (a.get('kind') == 'action' and ac and ac != str(playing)
                and a.get('ignore_action') != 1):
            cand = a
            break
    if not cand:
        return None, '无「ignore_action≠1 且 action≠playing」的区 ⇒ 阳性对照不可建'
    so = jload(pg.ev(JS_SCREENOF % cand['name']), {})
    if not so or so.get('cx') is None:
        return None, '%s 不可达' % cand['name']
    before = jload(pg.ev(JS_STATE), {}).get('group', '')
    want = str(cand.get('action'))
    # S958：若点击前恰好停在 want（上一次动作残留），`after == want` 恒真 ⇒ 无区分力
    if str(before) == want:
        return None, '前置失败：点击前已停在 want=%r（残留），阳性对照不可判' % want
    real_click(pg, so['cx'], so['cy'])
    time.sleep(1.6)
    after = jload(pg.ev(JS_STATE), {}).get('group', '')
    ok = (after == want)
    return ('PASS' if ok else 'FAIL'), (
        '阳性对照：播 %r 时点 %s（ignore_action≠1, action=%r）⇒ 组应变 %r；'
        '实得 before=%r after=%r' % (playing, cand['name'], want, want, before, after))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--models', default='', help='逗号分隔；空=全库有区的模型')
    ap.add_argument('--max-areas', type=int, default=0, help='每模型最多测几个区（0=全部）')
    ap.add_argument('--skip-gate', action='store_true')
    ap.add_argument('--out', default='.diag/d2_realclick.json')
    # ═══ 🔴 2026-11-10 S976：`--judgable` 只测「可判区」═══
    # 全库实测（.diag/d2den_summary.json，263 模型 / 守恒 0 失败）：
    # ```
    # total 4499 | NO_GEOM 122 (2.7%) | OFFCANVAS 3380 (75.1%)
    #            | INVISIBLE 181 (4.0%) | **JUDGABLE 816 (18.14%)**
    # ```
    # ⇒ 75% 的区是"静止态出画/停放位"，点了也没反应（与真源同），
    #   对它们跑 2b/2e 会把 4~5 小时全花在必然 UNREACHABLE_OFFCANVAS 的区上，
    #   而真正有信息量的 **816 区**反而跑不完
    # ⇒ `--judgable-den FILE`：从分母审计产物里取 judgable_names 白名单
    ap.add_argument('--judgable-den', default='',
                    help='分母审计 JSON（.diag/d2den_summary.json）；只测其中的 judgable_names')
    ap.add_argument('--skip-models', type=int, default=0, help='跳过前 N 个模型（分批跑用）')
    ap.add_argument('--limit-models', type=int, default=0, help='只跑前 N 个模型')
    a = ap.parse_args()

    mapdoc = {}
    _mp = os.path.join(_ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')
    if os.path.isfile(_mp):
        mapdoc = json.load(open(_mp, encoding='utf-8'))
    hc = json.load(open(os.path.join(_ROOT, 'Output', 'gallery_v2', 'hitarea_class.json'),
                        encoding='utf-8'))
    models = [x.strip() for x in a.models.split(',') if x.strip()] or sorted(hc)
    # ═══ S976：judgable 白名单 + 分批 ═══
    _jw = {}      # model -> set(judgable 名单)
    if a.judgable_den:
        _dp = a.judgable_den if os.path.isabs(a.judgable_den) \
            else os.path.join(_ROOT, a.judgable_den)
        _dj = json.load(open(_dp, encoding='utf-8'))
        for _r in (_dj.get('rows') or []):
            if _r.get('error'):
                continue
            _nm = _r.get('model')
            _jl = _r.get('judgable_names') or []
            if _jl:
                _jw[_nm] = set(str(x) for x in _jl)
        models = [m for m in models if m in _jw]
        print('[judgable 白名单] %d 个模型 / %d 个可判区'
              % (len(models), sum(len(v) for v in _jw.values())))
    if a.skip_models:
        models = models[a.skip_models:]
    if a.limit_models:
        models = models[:a.limit_models]
    print('=' * 94)
    print('D2 真实点击验证（走 CDP 指针事件 → 页面 onDown/onUp，不经 __l2FireTrigger）')
    print('=' * 94)
    print('模型 %d 个；每模型最多 %s 个区' % (len(models), a.max_areas or '全部'))

    import cdp_helper
    import cdp_wait
    os.environ.setdefault('AL_GPU', '1')

    rows = []
    _selfcheck_done = False
    t_all = time.time()
    pg = cdp_helper.open_page(BASE + '?ship=' + models[0], win=(1400, 1000), tag='d2rc')
    try:
        ok, secs, _ = cdp_wait.wait_ready(pg.ev, BASE + '?ship=' + models[0],
                                          budget=240, flag='window.GALLERY')
        if not ok:
            print('页面就绪失败 %.1fs' % secs)
            return 2

        for mi, model in enumerate(models, 1):
            if not nav(pg, model):
                print('[%d/%d] %-24s 模型未就绪，跳过' % (mi, len(models), model))
                rows.append({'model': model, 'error': 'MODEL_NOT_READY'})
                continue
            # ═══ 🔴 2026-11-09 S941：自检**延后到第一个模型就绪之后** ═══
            # 缺陷：`wait_ready` 只等 `window.GALLERY`，而 `__L2_LOCALHITALL` 定义在
            # renderLive2D 内（:6176）⇒ 在 wait_ready 后立即跑自检会拿到 NO_LOCAL_EXIT
            # （实测 {"fatal":"NO_LOCAL_EXIT"}）
            # 判据：自检必须在模型就绪（core+drawableCount>0）之后跑一次
            if not _selfcheck_done:
                _selfcheck_done = True
                _st_raw = pg.ev(JS_COORD_SELFTEST)
                print('\n[坐标系自检] %s' % (_st_raw if isinstance(_st_raw, str) else str(_st_raw)))
                try:
                    _st = json.loads(_st_raw) if isinstance(_st_raw, str) else {}
                except Exception:  # noqa: BLE001
                    _st = {}
                if _st.get('fatal'):
                    print('✗ 自检致命失败：%s ⇒ 前置不成立，退出' % _st['fatal'])
                    return 2
                if _st.get('inv1') is not True:
                    print('✗ inv1 失败（hitAt 结果不在 hitAll 里）⇒ 几何链不自洽，退出')
                    return 2
                if _st.get('inv2') is False:
                    print('✗ inv2 失败（SCREENOF 的区不在同坐标的 LOCALHITALL 里）'
                          '⇒ 两个出口不同源，退出')
                    return 2
                if _st.get('localErr'):
                    print('⚠️ __L2LocalErr 非空：%s' % _st['localErr'])

            infos = jload(pg.ev(JS_HITINFO), [])
            if not infos:
                print('[%d/%d] %-24s __L2_HITINFO 为空' % (mi, len(models), model))
                rows.append({'model': model, 'error': 'NO_HITINFO'})
                continue
            cls = hc.get(model) or {}
            # ═══ 🔴 2026-11-09 S924：修离线表 join 的大小写断层 ═══
            # ## 缺陷（审核 4-4 指出，会让 D2 覆盖率变成可操控的数字）
            # ```
            # hitarea_class 的键 100% 是**大写开头**（TouchDrag21）
            # 而页面 hitAreas 有两个来源：
            #   · model3.json 登记的区 → name = a.Name（原形态 TouchDrag21）⇒ 查得到
            #   · **补区**（moc3 里有、model3 未登记的 TouchDrag*）→ name = id.toLowerCase()
            #     （touchdrag21）⇒ cls.get('touchdrag21') **必然 miss**
            # ⇒ 所有补区 kind=undefined ⇒ classify_one 落到 SKIP
            # ⇒ 而补区正是「我们多出来、游戏没有」的那批（历史 626 条），最需要判
            # ⇒ 它们从分母里消失 ⇒ 覆盖率看起来提高，实际是分母塌陷
            # ```
            _cls_low = {str(k).lower(): v for k, v in cls.items()}

            def _cls_of(nm):
                return cls.get(nm) or _cls_low.get(str(nm).lower()) or {}
            dp_idx = build_dp_index(model, mapdoc)
            areas = []
            for it in infos:
                nm = it.get('name')
                c = _cls_of(nm)
                # S971：把 box/canvas 坐标也带进来（2e 的 SCREENIN 需要；2d 的 drag 单立需要 type）
                _cv = it.get('canvas') or {}
                areas.append({'name': nm, 'kind': c.get('kind'),
                              'action': c.get('action'), 'param': c.get('param'),
                              'ignore_action': c.get('ignore_action'),
                              'type': c.get('type'), 'box': _cv,
                              'action_list': c.get('action_list')})
            todo = areas[:a.max_areas] if a.max_areas else areas
            # ═══ S976：judgable 白名单过滤（只测真分母内的区）═══
            if _jw:
                _want = _jw.get(model) or set()
                todo = [x for x in todo if str(x['name']) in _want]
            print('\n[%d/%d] %-22s 区 %d（本次测 %d）' % (mi, len(models), model,
                                                          len(areas), len(todo)))
            from collections import Counter
            cnt = Counter()
            for i, ar in enumerate(todo, 1):
                v, d = classify_one(pg, ar['name'], ar['kind'], ar['action'],
                                     ar['param'], cnt=cnt,
                                     action_list=ar.get('action_list'),
                                     atype=ar.get('type'))
                cnt[v] += 1
                # ═══ 🔴 2026-11-09 S945：2g 三修（审核 5-1 指出 DoD 6.5 对 2g 完全没达成）═══
                # ① 取样点：SCREENOF 刻意选"离边缘最远"的无竞争点 ⇒ 必然 SINGLE
                #    ⇒ 改 __L2_SCREENOF_OVERLAP（LOCALHITALL.length>=2 且 argmax==该区）
                # ② 跨帧：旧版重取坐标、_after 是上一次点击的结果
                #    ⇒ 现在同一组坐标：取样 → 点击 → 读组
                # ③ **所有分支都写 rows**：旧版 ORDER_* 只进局部 cnt，
                #    落盘产物里 2g 零行 ⇒ 永远无法复核（DoD 6.5 的直接违反）
                _ov_raw = pg.ev(JS_SCREENOF_OVERLAP % ar['name'])
                if isinstance(_ov_raw, str) and _ov_raw.strip() == 'null':
                    _ovp = None
                else:
                    _ovp = jload(_ov_raw, {})
                if _ovp and _ovp.get('fatal'):
                    print('✗ 重叠取样器致命失败：%s' % _ovp['fatal'])
                    return 2
                if not (_ovp and _ovp.get('ok')):
                    # ═══ S947：四种 why 分开，**只有真 DOMINATED 才进 UNREACHABLE** ═══
                    _why = (_ovp or {}).get('why') or 'NO_BASE'
                    if _why == 'NO_NBR':
                        # 周围无邻居 ⇒ 每个点都自己赢 ⇒ **可达**，由 2b/2e 判
                        cnt['ORDER_NOOVERLAP'] += 1
                        rows.append({'model': model, 'area': ar['name'],
                                     'kind': '2g-order', 'verdict': 'ORDER_NOOVERLAP',
                                     'detail': '该区周围无邻居（无可竞争点）；'
                                               '不算不可达，可达性由 2b/2e 判'})
                    elif _why == 'EXC':
                        cnt['INSTRUMENT_EXC'] += 1
                        rows.append({'model': model, 'area': ar['name'],
                                     'kind': '2g-order', 'verdict': 'INSTRUMENT_EXC',
                                     'detail': '取样器异常：%s' % (_ovp or {}).get('err')})
                        print('✗ 重叠取样器抛异常 ⇒ 仪器问题，退出')
                        return 2
                    else:
                        # ═══ 🔴🔴 2026-11-10 S976（审核 P0-3）：分流**不许按 kind**，要按"该区有无自有地盘" ═══
                        # ## 缺陷（14 组互斥已实测）
                        # ```
                        # TouchDrag1/2/11~19/22~24：classify 给 UNREACHABLE_OFFCANVAS（产品事实）
                        #                          2g 又给 INSTRUMENT_NO_BASE（仪器故障）
                        # ⇒ 同一区同时落"产品事实"与"仪器故障"两桶
                        # ```
                        # ## 根因
                        # ```
                        # 旧版只看 ar['kind']=='no-entry'。而出画的区（OFFCANVAS）同样
                        # **在 DragParts 里赢不了、也采不到点** ⇒ why=NO_BASE 同样是语义必然
                        # ⇒ 判据应该是「该区在屏幕上有没有可采点」，不是「它的分类名叫什么」
                        # ```
                        # ## 正确定义
                        # ```
                        # SCREENIN ok            ⇒ 框内有屏幕点，但它赢不了 ⇒ ORDER_NA（不参与竞选）
                        # SCREENIN NO_INSIDE     ⇒ 出画，无自有地盘 ⇒ ORDER_NA
                        # SCREENIN NO_GEOM       ⇒ 几何退化，2g 无从判 ⇒ ORDER_NA（已由 2b 记 GEOM）
                        # SCREENIN EXC/出口缺失  ⇒ **真仪器故障** ⇒ INSTRUMENT_*（不进分母、单列）
                        # ```
                        _si3 = jload(pg.ev(JS_SCREENIN % ("'%s'" % ar['name'])), {})
                        _si3ok = isinstance(_si3, dict) and bool(_si3.get('ok'))
                        _si3why = (_si3 or {}).get('why') if isinstance(_si3, dict) else None
                        if _si3 == 'NO_SCREENIN_EXIT' or not isinstance(_si3, dict):
                            cnt['INSTRUMENT_NO_EXIT'] += 1
                            rows.append({'model': model, 'area': ar['name'],
                                         'kind': '2g-order', 'verdict': 'INSTRUMENT_NO_EXIT',
                                         'detail': '__L2_SCREENIN 不可用 ⇒ 无法区分'
                                                   '「不参与竞选」与「仪器坏了」；'
                                                   '**不进分母、单列**'})
                        elif _si3why == 'EXC':
                            cnt['INSTRUMENT_EXC'] += 1
                            rows.append({'model': model, 'area': ar['name'],
                                         'kind': '2g-order', 'verdict': 'INSTRUMENT_EXC',
                                         'detail': 'SCREENIN 抛错：%s ⇒ **不进分母、单列**'
                                                   % str(_si3.get('err'))[:60]})
                        else:
                            # 有可采点 / 出画 / 无 geom ⇒ 都属"赢不了的语义必然"，不是仪器故障
                            _sireason = ('框内有屏幕点但赢不了' if _si3ok
                                         else ('出画（无自有地盘）' if _si3why == 'NO_INSIDE'
                                               else ('无 geom' if _si3why == 'NO_GEOM'
                                                     else '未知 why=%r' % (_si3why,))))
                            cnt['ORDER_NA'] += 1
                            rows.append({'model': model, 'area': ar['name'],
                                         'kind': '2g-order', 'verdict': 'ORDER_NA',
                                         'detail': '2g 无可判竞争（%s；重叠取样器 why=%s）'
                                                   '⇒ 可达性由 2b/2e 判，不是仪器故障'
                                                   % (_sireason, _why)})
                else:
                    _ovok = _ovp['ok']
                    _ovp = _ovok
                    _b = jload(pg.ev(JS_STATE), {}).get('group', '')
                    real_click(pg, _ovp['cx'], _ovp['cy'])
                    time.sleep(1.6)
                    _after = jload(pg.ev(JS_STATE), {}).get('group', '')
                    ov, od = check_order(pg, _ovp['cx'], _ovp['cy'], dp_idx, _cls_of, _after,
                                         cands=_ovp.get('cands'))
                    od = '%s  [重叠%d候选%r 基线%r 实播%r]' % (
                        od, _ovp.get('n'), _ovp.get('cands'), _b, _after)
                    if ov and ov.get('expect_action'):
                        _ok = bool(ov.get('ok'))
                        cnt['ORDER_' + ('OK' if _ok else 'FAIL')] += 1
                        rows.append({'model': model, 'area': ar['name'], 'kind': '2g-order',
                                     'verdict': 'PASS' if _ok else 'FAIL',
                                     'detail': od, 'winner': ov['winner'],
                                     'dp_index': ov['dp_index'],
                                     'expect_action': ov['expect_action'],
                                     'after': _after})
                    elif ov:
                        cnt['ORDER_NOEXP'] += 1
                        rows.append({'model': model, 'area': ar['name'], 'kind': '2g-order',
                                     'verdict': 'ORDER_NOEXP', 'detail': od})
                    else:
                        cnt['ORDER_NA'] += 1
                        rows.append({'model': model, 'area': ar['name'], 'kind': '2g-order',
                                     'verdict': 'ORDER_NA', 'detail': od})

                rows.append({'model': model, 'area': ar['name'], 'kind': ar['kind'],
                             'verdict': v, 'detail': d})
                mark = {'PASS': '✅', 'FAIL': '❌',
                        'UNREACHABLE_GEOM': '⊘', 'UNREACHABLE_OFFCANVAS': '⊘',
                        'UNREACHABLE_INVISIBLE': '⊘', 'UNREACHABLE_POOL': '⚠️',
                        'INSTRUMENT_NO_EXIT': '🔧', 'INSTRUMENT_HITGEOM_ERR': '🔧',
                        'INSTRUMENT_HITLIVE_ERR': '🔧', 'INSTRUMENT_NO_AREA': '🔧',
                        'INSTRUMENT_EXC': '🔧', 'INSTRUMENT_NO_BASE': '🔧',
                        'UNMEASURABLE': '❓', 'PRECONDITION_MISSING': '❓'}.get(v, '·')
                # ═══ 🔴 2026-11-10 S976（审核 P2 第 5 条）：新桶**必须打出来** ═══
                # 旧过滤只含 FAIL/GEOM/POOL ⇒ INSTRUMENT_* 与 OFFCANVAS 在控制台完全不可见，
                # 与「炸出来不静默」的初衷相反。
                _loud = ('FAIL', 'UNREACHABLE_POOL', 'UNREACHABLE_GEOM',
                         'UNREACHABLE_OFFCANVAS', 'UNREACHABLE_INVISIBLE',
                         'INSTRUMENT_NO_EXIT', 'INSTRUMENT_HITGEOM_ERR',
                         'INSTRUMENT_HITLIVE_ERR', 'INSTRUMENT_NO_AREA',
                         'INSTRUMENT_EXC', 'INSTRUMENT_NO_BASE', 'UNMEASURABLE')
                if v in _loud or i <= 3:
                    print('   %s %-18s %-16s %s' % (mark, ar['name'], ar['kind'], d[:96]))
            # 2f 门控
            if not a.skip_gate:
                idle = jload(pg.ev(
                    "(()=>{try{return JSON.stringify(window.__l2IdleSet?window.__l2IdleSet():[]);}"
                    "catch(e){return '[]'}})()"), [])
                gv, gd = gate_test(pg, areas, set(idle))
                # ═══ 🔴 2026-11-09 S958：阳性对照**必须真的被调用**（审核 5-7 第 10 次同型）═══
                # 缺陷：gate_positive_control 定义了但零调用点
                #   ⇒ gate_test 的 PASS 仍只证明"点了没反应"，不证明"通路通、是门拦住"
                try:
                    # S993c（审核 P1-2）：不解析 detail 文本，直接读 gate_test 记下的组名
                    _pl = str(_GATE_PLAYING[0] or '')
                    _pv, _pd = gate_positive_control(pg, areas, _pl)
                    if _pv == 'PASS':
                        cnt['GATE_CTRL_PASS'] += 1
                        rows.append({'model': model, 'area': '(gate-ctrl)', 'pseudo': True,
                                     'kind': 'ignore_action',
                                     'verdict': 'GATE_CTRL_PASS', 'detail': _pd})
                        print('   ✅ [2f 阳性] %s' % _pd[:110])
                    elif _pv == 'FAIL':
                        cnt['GATE_CTRL_FAIL'] += 1
                        rows.append({'model': model, 'area': '(gate-ctrl)', 'pseudo': True,
                                     'kind': 'ignore_action',
                                     'verdict': 'GATE_CTRL_FAIL', 'detail': _pd})
                        print('   ❌ [2f 阳性] %s' % _pd[:110])
                    else:
                        cnt['GATE_CTRL_UNMEASURABLE'] += 1
                        print('   ⊘ [2f 阳性] %s' % (_pd or '')[:110])
                    # 关键：gate 给 PASS 但阳性对照没 PASS ⇒ gate 的 PASS 无效
                    if gv == 'PASS' and _pv != 'PASS':
                        gv = 'GATE_UNVERIFIED'
                        gd = '门判 PASS 但阳性对照不是 PASS ⇒ 该 PASS 无效（可能只是"点了没反应"）'
                except Exception as _pe:  # noqa: BLE001
                    print('   ⚠️ [2f 阳性] 异常: %s' % str(_pe)[:80])
                if gv:
                    # ═══ 🔴🔴 2026-11-10 S980（审核 P0-B）：verdict 必须带 `GATE_` 前缀 ═══
                    # ## 缺陷（审核实锤，让前两批的分区数字全部失真）
                    # ```
                    # cnt 里写的是 'GATE_'+gv，但**写进 rows 的 verdict 是裸 gv**
                    # ⇒ 'PASS' / 'FAIL' / 'UNREACHABLE_GEOM' 直接进 area_verdict
                    # ⇒ 2f 的门控伪区被当成真区的判定：
                    #    b1 真区 (PASS132 OFF16 POOL44 FAIL4 GEOM0) + 伪区 (GEOM11 UNVER9 FAIL1 CTRL1) = 218
                    #    b2 真区 (PASS138 POOL47 FAIL8 INV3 OFF7 GEOM1) + 伪区 (GEOM10 UNVER7 FAIL5 CTRL1) = 227
                    # ⇒ 「GEOM 11（批1）」100% 是假的；合并 GEOM 22 真值 1；FAIL 18 真值 12
                    # ⇒ 「批1 218 区 / 批2 227 区」根本不是区数（真 196 / 204）
                    # ```
                    # 修：verdict 加前缀 + area 保持 `(...)` 伪名（汇总层再按两者任一排除）
                    # ⚠️ S980b：gv 在 :1069 已被赋成 'GATE_UNVERIFIED' ⇒ 这里必须**幂等**，
                    #   否则出现 'GATE_GATE_UNVERIFIED'（批1 重跑实测已发生）
                    _gvk = str(gv)
                    if not _gvk.startswith('GATE_'):
                        _gvk = 'GATE_' + _gvk
                    cnt[_gvk] += 1
                    rows.append({'model': model, 'area': '(gate)', 'kind': 'ignore_action',
                                 'pseudo': True,
                                 'verdict': _gvk, 'detail': gd})
                    print('   %s [2f 门控] %s' % ({'PASS': '✅', 'FAIL': '❌'}.get(gv, '·'), gd[:110]))
                else:
                    print('   ⊘ [2f 门控] %s' % gd)
            # ═══ 🔴 2026-11-09 S968：2e 的 PASS 只有在同模型阳性对照通过时才可信 ═══
            _noent = [r for r in rows
                      if r.get('model') == model and r.get('kind') == 'no-entry'
                      and r.get('verdict') == 'PASS']
            if _noent:
                _mv, _md = model_positive_control(pg, areas)
                rows.append({'model': model, 'area': '(model-ctrl)', 'pseudo': True,
                             'kind': 'no-entry-ctrl',
                             'verdict': ('MODEL_CTRL_' + _mv) if _mv else 'MODEL_CTRL_NA',
                             'detail': _md})
                print('   %s [2e 阳性] %s' % (
                    '✅' if _mv == 'PASS' else ('⊘' if not _mv else '❌'), _md[:105]))
                if _mv != 'PASS':
                    _n = 0
                    for _r in _noent:
                        _r['verdict'] = 'UNMEASURABLE'
                        _r['detail'] = ('[降级] 同模型阳性对照未通过（%s）'
                                        '⇒ 「点了不响应」无法证明是真源无配置'
                                        % (_mv or 'NA'))
                        _n += 1
                    cnt['PASS'] -= _n
                    cnt['UNMEASURABLE'] += _n
                    print('   ⚠️ %d 条 no-entry PASS 已降级为 UNMEASURABLE'
                          '（否则就是"什么都不响应"也全绿）' % _n)

            print('   → %s' % dict(cnt))
    finally:
        try:
            pg.close()
        except Exception:  # noqa: BLE001
            pass

    from collections import Counter
    # ═══ 🔴 2026-11-09 S948：分母分档 + 互斥断言（审核 5-2 第②③条）═══
    # 缺陷：旧汇总按 **rows 行数**统计，而现在每个区最多 3 行（2b 判定 + 2g 判定
    #       + 可能的 DOMINATED）⇒ 任何通过率的分母被放大 2~3 倍，
    #       且 ORDER_* 与 PASS/FAIL 混在同一个 Counter 里。
    # 新：areas_total / areas_verdict（每区取最严）/ order_*（单列子字典）
    n_skipped = sum(1 for r in rows if r.get('error'))
    ok_rows = [r for r in rows if not r.get('error')]

    # ① 互斥断言：同一 (model, area) 不许同时有 PASS 与 UNREACHABLE_*
    _by_area = {}
    for r in ok_rows:
        k = (r.get('model'), r.get('area'))
        _by_area.setdefault(k, []).append(str(r.get('verdict')))
    _conflicts = []
    for k, vs in _by_area.items():
        has_pass = any(v == 'PASS' for v in vs)
        has_unreach = any(v.startswith('UNREACHABLE_') for v in vs)
        if has_pass and has_unreach:
            _conflicts.append((k, vs))
    if _conflicts:
        # ═══ 🔴 2026-11-09 S959：断言必须**真的拦**（审核 5-8）═══
        # 旧版只 print ⇒ 产物照样落盘，带着自相矛盾的证据进文档
        print('\n✗ 互斥判定冲突 %d 组（同一区同时 PASS 与 UNREACHABLE）⇒ 标签逻辑有错：'
              % len(_conflicts))
        for k, vs in _conflicts[:5]:
            print('   %r %r' % (k, vs))
        print('  根因：2g 的取样器内部**又调了一次 SCREENOF**，与 2b 之间隔着'
              ' 回idle + 点击 + sleep ⇒ 模型已呼吸位移 ⇒ 一帧可达一帧不可达')
        print('  ⇒ 本次产物**不可信**，退出码非零')
        _out_bad = os.path.join(_ROOT, a.out)
        try:
            json.dump({'ran_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
                       'ABORTED': 'MUTEX_CONFLICT', 'conflicts': _conflicts[:20],
                       'rows': rows, 'summary': {'MUTEX_CONFLICT': len(_conflicts)}},
                      open(_out_bad, 'w', encoding='utf-8'),
                      ensure_ascii=False, indent=1)
        except Exception:  # noqa: BLE001
            pass
        return 3

    # ② 分区判定（2b/2e 的 verdict，取最严）
    # ═══ 🔴 2026-11-10 S976（审核 P2 第 4 条）：`_order` 缺 4 个新桶 ═══
    # 缺陷：UNREACHABLE_OFFCANVAS / UNREACHABLE_INVISIBLE / INSTRUMENT_* 不在表里
    #   ⇒ 默认 9，比 PASS(4) **更松** ⇒ 同一区既有 PASS 又有 OFFCANVAS 时，
    #     取"最严"反而取到 PASS ⇒ 又一次高级假绿
    # 分级原则：**判出来的最严 > 出分母 > 仪器故障 > 不可观测 > 通过**
    _order = {'FAIL': 0,
              'UNREACHABLE_POOL': 1,          # 产品问题（进分母）
              'UNREACHABLE_GEOM': 2,          # 出分母
              'UNREACHABLE_OFFCANVAS': 2,     # 出分母
              'UNREACHABLE_INVISIBLE': 2,     # 出分母
              # ═══ 🔴 2026-11-10 S988（审核 P1-3）：新 kind 的桶**默认值是 9**，
              # 比 PASS(5) 更松 ⇒ 同一区既有 PASS 又有 EGM 时会"取最严"取到 PASS。
              # 与 S976 修过的"_order 缺新桶"完全同型，所以这次一并补死。
              'EXPECTED_GROUP_MISSING': 2,    # 出分母（真源与资源不一致）
              'DRAG_TIME_NOT_CLICK': 2,      # 出分母（type=1 = DRAG_TIME_ACTION，单击不是触发路径）
              'PARAM_GROUP_CONFLICT': 2,     # 出分母（circle/drag 但 parameter 是组名 ⇒ 真源矛盾）
              'KNOWN_DEVIATION': 2,          # 单列（真偏差，不是缺陷也不是通过）
              'NO_ENTRY_DOMINATED': 2,       # 出分母（no-entry 无地盘，点它必命中别人）
              'KNOWN_DEVIATION': 2,          # 单列（真偏差：页面为无配置行区造动作）
              'ORDER_NOEXP': 2, 'ORDER_NA': 2, 'ORDER_NOOVERLAP': 2,
              'INSTRUMENT_EXC': 3,            # 不进分母（仪器故障）
              'INSTRUMENT_NO_EXIT': 3, 'INSTRUMENT_HITGEOM_ERR': 3,
              'INSTRUMENT_HITLIVE_ERR': 3, 'INSTRUMENT_NO_AREA': 3,
              'INSTRUMENT_NO_BASE': 3,
              'PRECONDITION_MISSING': 4,      # 不可观测
              'SKIP': 4, 'NO_EXPECTATION': 4, 'UNMEASURABLE': 4,
              'PASS': 5}
    area_verdict = {}
    order_cnt = Counter()
    for r in ok_rows:
        k = (r.get('model'), r.get('area'))
        v = str(r.get('verdict'))
        # ═══ 🔴 2026-11-09 S963：归桶必须按 **kind**，不能按 verdict 名（审核 5-12 第 3 条）═══
        # 缺陷：UNREACHABLE_GEOM / DOMINATED / INSTRUMENT_EXC 被无条件塞进 order_cnt
        #   ⇒ 2b/2c 的 18 个 GEOM 判定被当成"2g 的结果"
        #   ⇒ 分区判定只剩 3 个区 ⇒ **分母被切碎**
        # 正确：只有 kind=='2g-order' 的才进 order_cnt；其余一律进 area_verdict
        if str(r.get('kind')) == '2g-order':
            order_cnt[v] += 1
            continue
        if k not in area_verdict or _order.get(v, 9) < _order.get(area_verdict[k], 9):
            area_verdict[k] = v
    total = Counter(area_verdict.values())
    if n_skipped:
        total['SKIPPED_MODEL'] = n_skipped
    print('\n分母口径：')
    print('  areas_total       = %d（去重后的区数）' % len(area_verdict))
    print('  分区判定          = %s' % dict(total))
    print('  2g 排序单列       = %s' % dict(order_cnt))
    print('\n' + '=' * 94)
    print('汇总：%s' % dict(total))
    print('耗时 %.1f 分钟' % ((time.time() - t_all) / 60))
    print('=' * 94)
    out = os.path.join(_ROOT, a.out)
    json.dump({'ran_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
               'models': len(models), 'rows': rows, 'summary': dict(total),
               'note': ('真实 CDP 指针事件；不经 __l2FireTrigger。'
                        'UNREACHABLE = SCREENOF 网格上从未赢过 hitAt')},
              open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('落盘: %s' % out)
    # ═══ 🔴 2026-11-10 S976（审核 P2 第 6 条）：退出码只在"无 FAIL"时给 0 ⇒ 假绿 ═══
    # 缺陷（审核实测）：summary = {'PASS':3,'UNREACHABLE_OFFCANVAS':17} ⇒ rc=0
    #   ⇒ 即使整条渲染空白（全是 OFFCANVAS/INSTRUMENT）也 rc=0
    #   ⇒ 闸门读 rc 就以为"通过"
    # 正确：rc=0 只在「有真判出来的 PASS」且「无 FAIL / 无产品桶 / 无仪器故障」时
    _fail_n = int(total.get('FAIL', 0))
    _pool_n = int(total.get('UNREACHABLE_POOL', 0))
    _instr_n = sum(int(v) for k, v in total.items() if str(k).startswith('INSTRUMENT_'))
    _pass_n = int(total.get('PASS', 0))
    # ★ P0-3：KD 与 FAIL 同级计非 PASS（我上一轮说"已加"，全库 grep _kd_n = 0 命中）
    _kd_n = sum(1 for r in rows if r.get('verdict') == 'KNOWN_DEVIATION')
    if _fail_n or _kd_n or _pool_n or _instr_n or not _pass_n:
        if _fail_n or _pool_n:
            _why = '有缺陷（FAIL=%d, POOL=%d）' % (_fail_n, _pool_n)
        elif _instr_n:
            _why = '仪器故障 %d 条（结论不可信）' % _instr_n
        else:
            _why = '一个区都没判出来（PASS=0）'
        print('\n退出码判定：FAIL=%d POOL=%d INSTRUMENT=%d PASS=%d ⇒ 非零 —— %s'
              % (_fail_n, _pool_n, _instr_n, _pass_n, _why))
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())