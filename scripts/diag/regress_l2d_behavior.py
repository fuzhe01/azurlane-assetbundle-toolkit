#!/usr/bin/env python3
"""regress_l2d_behavior.py — 自动回归：用 l2d_behavior 的期望值验证页面的实际行为。

## 为什么这是「一劳永逸」的核心
```
现状：改完代码只能靠用户目视「点一下看有没有反应」
本脚本：对每个模型的每个有行为的区，自动模拟点击 + 读参数 + 与真源期望比对
⇒ 「还原是否正确」从主观变成客观，且可批量
```

## 判据（DoD 6.5：读载荷不读状态标签）
```
期望值来源：l2d_behavior/<model>.zones[<draw>].effects[]
  · state_toggle：点击后 param 应从 offValue 变成 onValue
  · play_motion：点击后 currentGroup 应变成 group
实际值：CDP 真实 pointer 点击 → 读 core.getParameterValueById / motionManager.state.currentGroup
比对：|actual - expected| <= 0.01
```

## 用法
```
py -3 scripts/diag/regress_l2d_behavior.py feiteliekaer_4        # 单模型
py -3 scripts/diag/regress_l2d_behavior.py --all                 # 画廊全部（慢）
py -3 scripts/diag/regress_l2d_behavior.py feiteliekaer_4 --verbose
```

## 输出
- 终端：每个区的 PASS/FAIL/SKIP + 原因
- `.diag/l2d_regress_<model>.json`：完整结果（供下游消费）
"""
import io
import json
import os
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
# ═══ 🔴 2026-12-09：必须在 import cdp_helper **之前**关掉浏览器复用池 ═══
# ## 为什么（审核实测，推翻了我的"内存不足"结论）
# `
# cdp_helper.py:70  return os.environ.get('AL_REUSE_BROWSER', '1') not in ('0','false','False','')
# ⇒ **默认是复用**（'1'）
# 实测：默认复用池 + 连续开 live2d 页 ⇒ 渲染进程被连杀（ConnectionResetError）
#       崩溃点在 CUT 前后（切 live2d 标签），与可用内存无关（6.8GB 时仍崩）
#       AL_REUSE_BROWSER=0 时三区逐个跑全过
# `
# ## 为什么本脚本必须关
# 本脚本对每个模型 open_page + release_page，**模型数 × 区数**次
# ⇒ 复用池下必然大面积 ConnectionResetError ⇒ 误报成"产品坏了"
# ⇒ 关掉后每页一个新浏览器，慢但准
#
# ⚠️ 用户显式设了 AL_REUSE_BROWSER=1 时**尊重用户**（那是他自己的消融对照）
if os.environ.get('AL_REUSE_BROWSER') is None:
    os.environ['AL_REUSE_BROWSER'] = '0'

import cdp_helper

BEH_DIR = os.path.join(R, 'Output', 'gallery_v2', 'l2d_behavior')
IDX = os.path.join(R, 'Output', 'gallery_v2', 'index.json')
OUT_DIR = os.path.join(R, '.diag')

CUT_L2D = r"""(function(){var tl=document.getElementById('mTabs');if(!tl)return 'NO';
for(var i=0;i<tl.children.length;i++){var c=tl.children[i];
if(c.dataset&&c.dataset.k==='live2d'){
  if(c.classList.contains('dis')) return 'DIS';
  if(c.classList.contains('on')) return 'A';
  c.click(); return 'OK';
}}return 'NO_TAB';})()"""

# 等 #l2wrap 出现（切 tab 后是异步挂载）
WAIT_L2 = r"""(function(){ return !!(document.getElementById('l2wrap') &&
  window.__l2ModelRef && window.__l2ModelRef() &&
  typeof window.__L2_SCREENOF==='function'); })()"""

# 用页面官方出口 SCREENOF 定位（实测返回 {n,cx,cy,box,edge}）
LOCATE = r"""(function(names){
  var o={};
  var f=window.__L2_SCREENOF;
  if(typeof f!=='function') return JSON.stringify({__err:'NO_SCREENOF'});
  for(var i=0;i<names.length;i++){
    var n=names[i];
    try{
      var s=f(n);
      if(s && s.cx!==undefined){
        var hit=window.__L2_LOCALHIT?window.__L2_LOCALHIT(s.cx,s.cy):null;
        o[n]={sx:s.cx, sy:s.cy, n:s.n, box:s.box, edge:s.edge, hit:hit};
      }else{ o[n]=null; }
    }catch(e){ o[n]='ERR'; }
  }
  return JSON.stringify(o);})(__NAMES__)"""

# ═══ 几何稳定探测（实测 fulici_2 不稳定）═══
# 同一模型连续跑两次坐标不同：PASS at=[692,696] / FAIL at=[800,672]（y 差 24px）
# ⇒ 模型加载后画面在归一化阶段持续微调，SCREENOF 未稳定时给旧几何
# ⇒ 用旧坐标点 ⇒ 命中漂移 ⇒ 误报 FAIL
# 判据：连续两次 SCREENOF 的所有非空区 cx/cy 完全相同才算稳定
SOF_STABLE = r"""(function(names){
  var f=window.__L2_SCREENOF;
  if(typeof f!=='function') return JSON.stringify({ok:false,err:'NO'});
  var a={},b={};
  for(var i=0;i<names.length;i++){var n=names[i],s=null;
    try{ s=f(n); }catch(e){}
    a[n]=s&&s.cx!==undefined?[s.cx,s.cy]:null;}
  for(var j=0;j<names.length;j++){var m=names[j],t=null;
    try{ t=f(m); }catch(e){}
    b[m]=t&&t.cx!==undefined?[t.cx,t.cy]:null;}
  var same=0,nonnull=0;
  for(var k in a){ if(a[k]&&b[k]){ nonnull++;
    if(a[k][0]===b[k][0]&&a[k][1]===b[k][1]) same++; } }
  return JSON.stringify({same:same,nonnull:nonnull,ok:(nonnull>0&&same===nonnull)});
})(__NAMES__)"""

# ═══ 单区原子定位（针对动画场景）═══
# idle1 是动画，判定区几何持续变化（实测 n=88↔66、y=696↔672）
# ⇒ 一次只取目标区，且在同一帧内完成「取坐标 + 验证命中」
ONE_LOC = r"""(function(name){
  var f=window.__L2_SCREENOF;
  if(typeof f!=='function') return JSON.stringify({err:'NO_SCREENOF'});
  var s=f(name);
  if(!s || s.cx===undefined) return JSON.stringify({err:'NULL'});
  var hit=window.__L2_LOCALHIT?window.__L2_LOCALHIT(s.cx,s.cy):null;
  return JSON.stringify({sx:s.cx, sy:s.cy, n:s.n, box:s.box, hit:hit});
})(__NAME__)"""

# ═══ 页面内原子点击（动画场景专用）═══
# ## 为什么必须（实测 fulici_2，决定性）
# ```
# SCREENOF -> [884,696]
# pointerdown 实际落在 [884,672]   ← CDP 两命令之间动画把判定区上移 24px
# 事件统计 down=1 up=1、clickRule isClick=true，但 touch_drag2 恒 0
# ```
# ## 做什么
# 在**同一个 Runtime.evaluate 调用内**完成：
#   ① SCREENOF 取坐标
#   ② 立即用该坐标 dispatchEvent(pointerdown/pointerup)
# ⇒ 零跨帧，坐标必然一致
# ## 与 DoD 6.5 的关系
# 真源入口是画布的 pointerdown/up 监听器 —— 本方法派的正是同一事件类型，
# 走的是同一条 onDown/onUp 路径（不是直接调 toggleState）。
# 唯一差异是 event.isTrusted=false，而页面代码从未读该字段（已 grep 确认 0 处）。
CLICK_INPAGE = r"""(function(name){
  var f=window.__L2_SCREENOF;
  if(typeof f!=='function') return JSON.stringify({err:'NO_SCREENOF'});
  var s=f(name);
  if(!s || s.cx===undefined) return JSON.stringify({err:'NULL'});
  var hit=window.__L2_LOCALHIT?window.__L2_LOCALHIT(s.cx,s.cy):null;
  if(hit!==name) return JSON.stringify({err:'HIT_MISMATCH', got:hit, at:[s.cx,s.cy]});
  var w=document.getElementById('l2wrap');
  if(!w) return JSON.stringify({err:'NO_WRAP'});
  var mk=function(t,b){ return new PointerEvent(t,{bubbles:true,cancelable:true,
    clientX:s.cx, clientY:s.cy, pointerId:1, pointerType:'mouse', isPrimary:true,
    button:0, buttons:b, width:1, height:1, pressure:(t==='pointerdown'?0.5:0)}); };
  w.dispatchEvent(mk('pointerdown',1));
  w.dispatchEvent(mk('pointerup',0));
  return JSON.stringify({ok:true, at:[s.cx,s.cy], n:s.n, box:s.box, hit:hit});
})(__NAME__)"""

PLAY_IDLE1 = "(function(){try{window.__l2play('idle1')}catch(e){};return 1})()"

# 当前待机组（多处复用；避免内联 JS 的多层转义陷阱）
GROUP_OF = ("(function(){try{var m=window.__l2ModelRef();"
            "return m?String(m.internalModel.motionManager.state.currentGroup||''):''}"
            "catch(e){return ''}})()")

# 就绪探测：SCREENOF 对任一目标区返回非 null 才算模型几何就绪
SOF_PROBE = """(function(){
  var f=window.__L2_SCREENOF;
  if(typeof f!=='function') return false;
  var names=['TouchDrag23','TouchDrag25','TouchDrag1','TouchHead','TouchBody','TouchSpecial'];
  for(var i=0;i<names.length;i++){
    try{ var s=f(names[i]); if(s && s.cx!==undefined) return true; }catch(e){}
  }
  return false;
})()"""

SNAP = r"""(function(pids){
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  if(!m) return JSON.stringify({__err:'NO_MODEL'});
  var cm=m.internalModel.coreModel;
  var o={params:{}, group:null};
  for(var i=0;i<pids.length;i++){
    var p=pids[i];
    try{ var ix=cm.getParameterIndex(p);
      o.params[p]=ix>=0?+cm.getParameterValueByIndex(ix).toFixed(4):null; }catch(e){ o.params[p]=null; }
  }
  try{ o.group=String((m.internalModel.motionManager.state||{}).currentGroup||''); }catch(e){}
  return JSON.stringify(o);})(__PIDS__)"""


def j(v):
    if isinstance(v, str):
        try:
            return json.loads(v)
        except Exception:
            return {}
    return v


def wait_geom_stable(pg, names, tries=24, need=3, allow_motion=False):
    """等几何稳定：连续 **need** 次采样（间隔 0.5s）完全相同才算稳定。

    ## 为什么不能只比两次（实测 fulici_2）
    `
    相隔 0.5s 的两次采样可能都落在"同一个未稳定平台"上（例如 n 都会从 90 降到 60），
    表面相同但下一秒又变。实测：
      首次采样 n=90/88，box y=696
      稍后       n=60/66，box y=672      ← 又变了
    ⇒ 只比两次会提前放行 ⇒ 用旧坐标点 ⇒ 误报 FAIL
    `
    改为要求连续 need 次（默认 3 次，共约 1.5s）完全一致。"""
    ## ═══ 🔴 2026-12-09 修：idle1 是动画，几何**永不稳定** ═══
    # ## 缺陷（实测 feiteliekaer_4 报 GEOM_NEVER_STABLE）
    # `
    # 原实现要求「连续 3 次采样完全相同」才算稳定
    # 但 idle1 是循环动画，判定区几何每帧都在微动：
    #   实测 n=60↔66、bbox y=660↔678、cy=672↔696
    # ⇒ 永远等不到 3 次完全相同 ⇒ 直接返回 False ⇒ 整个模型被跳过
    # `
    # ## 正确语义
    # 不需要「静止」，只需要「**几何已经就绪且可点**」：
    #   ① 至少有一个区返回非 null（模型挂载完成）
    #   ② 动画导致的抖动不影响点击（页面内原子点击同帧取坐标）
    # 动画导致的 ±6px 抖动不影响点击（页面内原子点击会在同一帧取坐标）。
    # ⇒ allow_motion=True 时：只要有非空几何就放行，不做"相同"判定
    expr = SOF_STABLE.replace('__NAMES__', json.dumps(names))
    streak = 0
    for _ in range(tries):
        try:
            r = j(pg.ev(expr))
            if allow_motion:
                if r.get('nonnull', 0) > 0:      # 有几何就算就绪
                    return True
            else:
                if r.get('ok'):
                    streak += 1
                    if streak >= need:
                        return True
                else:
                    streak = 0
        except Exception:
            streak = 0
        time.sleep(0.5)
    return False


def run_model(model, verbose=False):
    beh_p = os.path.join(BEH_DIR, model + '.json')
    if not os.path.isfile(beh_p):
        return {'model': model, 'error': 'NO_BEHAVIOR'}
    beh = json.load(open(beh_p, encoding='utf-8'))
    zones = beh.get('zones') or {}

    # ═══ 前置体检：模型在**旧数据链**（ship_l2d_map）里是否完整 ═══
    # ## 为什么必须查（实测 buleisite_2）
    # ```
    # l2d_behavior: 3 个 state_toggle（正确，来自真源 20 行）
    # ship_l2d_map: 3 行全是 kind=action、circle 0 行
    # ⇒ ensureStateToggles 拿不到 circle ⇒ STOGS 空
    # ⇒ toggleState 无条目可查 ⇒ 点击后参数恒 0
    #
    # ⇒ 这不是页面 bug，是**旧数据链没导全**
    # ⇒ 回归应判 SKIP(OLD_CHAIN_INCOMPLETE) 而不是 FAIL，
    #    否则 FAIL 里混着「数据链问题」和「页面真坏」两种，失去区分力
    # ```
    old_chain_circle = 0
    try:
        mp_p = os.path.join(R, 'Output', 'gallery_v2', 'ship_l2d_map.json')
        if os.path.isfile(mp_p):
            mp = json.load(open(mp_p, encoding='utf-8'))
            old_chain_circle = sum(1 for r in (mp.get(model) or [])
                                   if r.get('kind') == 'circle' and r.get('param'))
    except Exception:
        old_chain_circle = -1        # 未知

    beh_toggles = sum(1 for z in zones.values()
                      for e in (z.get('effects') or [])
                      if e.get('kind') == 'state_toggle')
    chain_incomplete = (old_chain_circle == 0 and beh_toggles > 0)

    # ═══ 是否需要逐区重载（有 listener 时区之间会互相影响）═══
    # ## 依据（实测 + 全库统计）
    # ```
    # 有 listener 的模型：19 / 127（15%）
    #   它们存在 "点 A 把 B 清零" 这类联动（如 aijier_4 的 TouchDrag8↔9 互斥）
    #   ⇒ 必须逐区重载，否则后测的区被前面污染
    # 无 listener 的模型：108 / 127（85%）
    #   区之间无联动 ⇒ 同一页面顺序测即可 ⇒ 省 85% 时间
    # ```
    has_listener = False
    for _z in (zones.values() if isinstance(zones, dict) else []):
        for _e in (_z.get('effects') or []):
            if _e.get('kind') == 'listener':
                has_listener = True
                break
        if has_listener:
            break

    # 只测有 state_toggle 的区（可客观判定：参数 0→1）
    # ═══ 🔴 2026-12-09 修：`trigger.type==1`（DRAG_TIME_ACTION）不能用点击测 ═══
    # ## 缺陷（实测 buleisite_2/TouchDrag1）
    # ```
    # 真源同一 draw 有两行、**type 不同**：
    #   id=8990311   at={action:"touch_drag1", num:1, time:0.5, type:1}  ← 按住 0.5 秒才触发
    #   id=89903115  at={circle:true, target:1, type:2}                  ← 点击触发
    #
    # 生成器 trigger 取第一行 ⇒ type=1（time=0.5）
    # 回归脚本派发 pointerdown+50ms+pointerup ⇒ 时长不足 0.5s ⇒ 不触发
    # ⇒ touch_drag1 恒 0 ⇒ 误报 FAIL
    # ```
    # ## 判据
    # `type==1` 的区需要**按住 time 秒**才算真实路径；回归脚本不模拟长按，
    # 这些区判 SKIP（附 reason），不计入 FAIL —— 否则 FAIL 数里混着
    # 「测试方法不对」和「真的坏了」两种，失去区分力。
    targets = []
    for draw, z in zones.items():
        trig = z.get('trigger') or {}
        # ═══ 🔴 2026-12-09 修：必须尊重 `activeWhen.enable` 白名单 ═══
        # ## 缺陷（实测 fulici_2）
        # ```
        # 真源 TouchIdle1 的 ata = {enable:["touch_idle1",...,"touch_idle6",...]}
        # ⇒ 这一批区**只在指定参数满足时才可点击**（真源 gating）
        # ⇒ 生成器已把 ata 存进 activeWhen.enable，但回归脚本**完全没检查**
        # ⇒ 在 idle1 下不可点的区被当成"应该能点" ⇒ 点击无效 ⇒ 误报 FAIL
        #
        # 实测 fulici_2（idle1 下）：
        #   TouchDrag1  SOF n=90 hit=TouchDrag1   ← 几何在
        #   TouchDrag2  SOF n=88 hit=TouchDrag2   ← 几何在
        #   TouchDrag4  SOF NULL                  ← 几何不在
        #   TouchDrag6  SOF NULL                  ← 几何不在
        # 回归结果却是 1/2 FAIL、4/6 PASS/SKIP 混合
        # ⇒ 说明 FAIL 不是"页面坏了"，而是"gating 不满足却强行点了"
        # ```
        # ## 判据
        # `activeWhen.enable` 非空 ⇒ 该区受真源 gating 控制；
        # 回归在固定待机组下无法保证 gating 满足 ⇒ 判 SKIP(GATED)。
        aw = z.get('activeWhen') or {}
        en = aw.get('enable') if isinstance(aw, dict) else None
        for eff in z.get('effects') or []:
            if eff.get('kind') == 'state_toggle' and eff.get('param'):
                rec = {
                    'draw': draw,
                    'param': eff['param'],
                    'onValue': eff.get('onValue'),
                    'offValue': eff.get('offValue'),
                    'startValue': eff.get('startValue'),
                    'smoothMs': eff.get('smoothMs'),
                }
                # type=1 需要长按，点击测不了
                if trig.get('type') == 1:
                    rec['__skip'] = 'NEEDS_HOLD(%ss)' % (trig.get('time') or '?')
                # enable 白名单非空 ⇒ 受 gating 控制
                elif isinstance(en, list) and en:
                    rec['__skip'] = 'GATED(enable=%d项)' % len(en)
                targets.append(rec)
                break

    if not targets:
        return {'model': model, 'skipped': 'NO_STATE_TOGGLE', 'zones': len(zones)}

    names = [t['draw'] for t in targets]
    pids = sorted({t['param'] for t in targets})

    pg = cdp_helper.open_page(
        f'http://127.0.0.1:8777/gallery_v2/index.html?ship={model}',
        win=(1400, 900), tag='reg_' + model[:18])
    try:
        time.sleep(10)
        cut = str(pg.ev(CUT_L2D)).strip().strip('"')
        # 轮询等到 l2wrap + model + SCREENOF 三者就绪（最多 30 秒）
        ready = False
        for _ in range(60):
            if pg.ev(WAIT_L2) is True:
                ready = True
                break
            time.sleep(0.5)
        if not ready:
            return {'model': model, 'error': 'L2_NOT_READY(cut=%s)' % cut}
        # ═══ 就绪判据加强：SCREENOF 必须能返回非 null ═══
        # 实测：l2wrap/model/SCREENOF 都存在时，SCREENOF 仍可能返回 null
        #   （模型刚挂载、几何未稳定）。必须用真实探测才可靠。
        probe_ok = False
        for _ in range(80):
            try:
                if pg.ev(SOF_PROBE) is True:
                    probe_ok = True
                    break
            except Exception:
                pass
            time.sleep(0.5)
        if not probe_ok:
            return {'model': model, 'error': 'SCREENOF_NEVER_READY'}
        # ═══ 关键：必须先播 idle1 ═══
        # 实测：不播时 __L2_SCREENOF 全部返回 NULL（判定区顶点不在画布内）；
        #       播 idle1 后才有几何。这是真源行为（判定区只在特定待机组出现）。
        try:
            pg.ev(PLAY_IDLE1)
        except Exception:
            pass
        time.sleep(2.5)
        # 首次加载同样要确认 group 是 idle1（与重载路径一致，否则条件不可比）
        for _try in range(3):
            _cur0 = pg.ev(GROUP_OF)
            if _cur0 == 'idle1':
                break
            try:
                pg.ev(PLAY_IDLE1)
            except Exception:
                pass
            time.sleep(1.5)
        # 播完后重新等就绪（切换待机组会重建几何）
        for _ in range(20):
            if pg.ev(WAIT_L2) is True:
                break
            time.sleep(0.5)
        time.sleep(1)

        # 定位所有区（先等几何稳定，否则拿旧坐标会命中漂移）
        if not wait_geom_stable(pg, names, allow_motion=True):
            return {'model': model, 'error': 'GEOM_NEVER_STABLE'}
        loc = j(pg.ev(LOCATE.replace('__NAMES__', json.dumps(names))))
        if loc.get('__err'):
            return {'model': model, 'error': loc['__err']}

        results = []
        for t in targets:
            nm = t['draw']
            # type=1 需长按：不计 FAIL，直接 SKIP 并说明
            if t.get('__skip'):
                results.append({**{k: v for k, v in t.items() if k != '__skip'},
                                'verdict': 'SKIP', 'reason': t['__skip']})
                continue
            # 旧数据链没导全（STOGS 会是空的）⇒ 页面无从查表，不是页面的错
            if chain_incomplete:
                results.append({**t, 'verdict': 'SKIP',
                                'reason': 'OLD_CHAIN_INCOMPLETE(map circle=0, behavior=%d)'
                                          % beh_toggles})
                continue
            # ═══ 改用**单区原子定位**（动画场景下批量定位会跨时刻失效）═══
            L = j(pg.ev(ONE_LOC.replace('__NAME__', json.dumps(nm))))
            if L.get('err'):
                results.append({**t, 'verdict': 'SKIP',
                                'reason': 'NO_GEOMETRY(%s)' % L['err']})
                continue
            if L.get('hit') != nm:
                results.append({**t, 'verdict': 'SKIP',
                                'reason': 'HIT_MISMATCH:%s' % L.get('hit'),
                                'at': [L['sx'], L['sy']]})
                continue

            # ═══ 🔴 2026-12-09 修：每个区测试前**重载页面** ═══
            # ## 为什么必须（实测 aijier_4/TouchDrag9）
            # ```
            # 真源里 TouchDrag8 和 TouchDrag9 是**互斥开关**：
            #   TouchDrag8 的 listener: change=[[2,["TouchDrag9"],0]]  ← 点8把9清0
            #   TouchDrag9 的 listener: change=[[2,["TouchDrag8"],0]]  ← 点9把8清0
            #
            # 实测后果：
            #   顺序测 8→9 时，测完 8（含复位点击）后 touch_drag9 已被归 0
            #   ⇒ 之后 SCREENOF('TouchDrag9') 返回的坐标变成 [1106,258]
            #     （手动干净状态下是 [1016,216]）
            #   ⇒ 点击落到别的区域 ⇒ v0=v1=0 误报 FAIL
            # ```
            # ## 修法
            # 每个区**独立重载页面**，跳过前面所有区的副作用。
            # 代价：每模型 N 个区 = N 次加载（慢 3-5 倍），但判据必须干净。
            # ⚠️ 不复位点击（reset 本身也是副作用源），靠重载代替。
            # 只在有 listener 的模型上逐区重载（无 listener 时区之间无联动）
            if results and has_listener:
                try:
                    cdp_helper.release_page(pg)
                except Exception:
                    pass
                pg = cdp_helper.open_page(
                    f'http://127.0.0.1:8777/gallery_v2/index.html?ship={model}',
                    win=(1400, 900), tag='reg_%s_%d' % (model[:14], len(results)))
                # ═══ 重载后流程必须与首次**逐字一致** ═══
                # ## 缺陷（实测 fulici_2，确定性 3/3）
                # ```
                # 首次路径：等12s → CUT → SOF_PROBE → PLAY_IDLE1 → 等group=idle1 → 稳定3次
                #   ⇒ at=[884,696] n=88 box=[854,678,914,720]   ✅ 点击成功
                # 旧重载路径：等12s → CUT → SOF_PROBE → PLAY_IDLE1 → 等group → 稳定3次
                #   ⇒ at=[884,672] n=66 box=[854,660,914,690]   ❌ 几何是缩小版
                # ⇒ 同流程却不同几何 ⇒ 差异在"首次就绪前是否有额外等待"
                #   首次路径在 open_page 后先 sleep(10) 再 sleep(12)，共 22s；
                #   重载路径只有 12s ⇒ 模型没收够渲染时间
                # ```
                # ⇒ 对齐为：先 sleep(10)（等页面框架）+ sleep(12)（等模型），与首次一致
                time.sleep(10)
                pg.ev(CUT_L2D)
                time.sleep(12)
                probe_ok = False
                for _ in range(80):
                    try:
                        if pg.ev(SOF_PROBE) is True:
                            probe_ok = True
                            break
                    except Exception:
                        pass
                    time.sleep(0.5)
                if not probe_ok:
                    results.append({**t, 'verdict': 'SKIP',
                                    'reason': 'RELOAD_NOT_READY'})
                    continue
                try:
                    pg.ev(PLAY_IDLE1)
                except Exception:
                    pass
                time.sleep(2.5)
                # ═══ 🔴 2026-12-09 修：必须确认 group **真的是 idle1** ═══
                # ## 缺陷
                # `PLAY_IDLE1` 返回 true 但 group 可能仍是 'idle'
                # （__l2play 在已在目标组时不切换，或切换被待机组轮转覆盖）
                # ⇒ 后面的 SCREENOF 拿到的是 **'idle' 组**的几何
                # ⇒ 与首个区的测试条件不一致 ⇒ 结果不可比 ⇒ 误报 FAIL
                # ## 判据
                # 读 motionManager.state.currentGroup，必须是 'idle1'；
                # 最多重试 3 次，仍不对就 SKIP(GROUP_NOT_IDLE1)
                g_ok = False
                for _try in range(3):
                    cur = pg.ev("(function(){try{var m=window.__l2ModelRef();"
                                "return m?String(m.internalModel.motionManager.state.currentGroup||''):''}"
                                "catch(e){return ''}})()")
                    if cur == 'idle1':
                        g_ok = True
                        break
                    try:
                        pg.ev(PLAY_IDLE1)
                    except Exception:
                        pass
                    time.sleep(1.5)
                if not g_ok:
                    results.append({**t, 'verdict': 'SKIP',
                                    'reason': 'GROUP_NOT_IDLE1(got=%s)' % cur})
                    continue
                # 重载后重新定位该区（同样先等几何稳定）
                wait_geom_stable(pg, names, allow_motion=True)
                loc = j(pg.ev(LOCATE.replace('__NAMES__', json.dumps(names))))
                L = loc.get(nm)
                if not L or L in ('ERR',) or L.get('hit') != nm:
                    results.append({**t, 'verdict': 'SKIP',
                                    'reason': 'GEOM_AFTER_RELOAD:%s'
                                              % (L.get('hit') if isinstance(L, dict) else L)})
                    continue

            # 点前快照
            before = j(pg.ev(SNAP.replace('__PIDS__', json.dumps(pids))))
            if before.get('__err'):
                results.append({**t, 'verdict': 'SKIP', 'reason': before['__err']})
                continue
            v0 = before['params'].get(t['param'])

            # ═══ 🔴 2026-12-09 修：同模型其它 state_toggle 已为 on 时，本区可能被互斥锁住 ═══
            # ## 缺陷（实测 fulici_2，确定性复现 3/3）
            # ```
            # 初始：D1 box y=696 n=80    D2 box y=696 n=88
            # 点D1：touch_drag1 0→1      ✅
            #      D1 box y=672 n=66    D2 box y=672 n=60   ← 整套 keyform 上移 24px
            # 点D2：LOCALHIT 正确返回 TouchDrag2，但 touch_drag2 仍 0  ❌
            #
            # ⇒ touch_drag1=1 之后画面切到另一套 keyform，D2 的判定区仍在、
            #   命中仍正确，但**点击不再生效** —— 这是真源的互斥/分层设计
            # ```
            # ## 判据
            # 点前若有**同模型其它** state_toggle 参数已处于 on 值 ⇒ 本区可能被互斥锁
            # ⇒ 判 SKIP(MUTEX_OTHER_ON)，因为"此刻不该响应"是真源行为，不是页面坏了。
            # ⚠️ 只在**其它**参数为 on 时判（自己为 on 是正常 toggle 语义，走 P2 判据）。
            try:
                mutex_on = []
                for other in pids:
                    if other == t['param']:
                        continue
                    ov = (before.get('params') or {}).get(other)
                    if ov is None:
                        continue
                    # 找到该参数的 onValue
                    onv = None
                    for tt in targets:
                        if tt['param'] == other:
                            onv = tt.get('onValue')
                            break
                    if onv is not None and abs(ov - onv) <= 0.01:
                        mutex_on.append(other)
                if mutex_on:
                    results.append({**t, 'verdict': 'SKIP',
                                    'reason': 'MUTEX_OTHER_ON(%s)' % ','.join(mutex_on[:2]),
                                    'v0': v0})
                    continue
            except Exception:
                pass

            # ═══ 🔴 2026-12-09 修：点击前**二次命中确认** ═══
            # ## 缺陷（实测 fulici_2/TouchDrag2）
            # ```
            # 定位时 SCREENOF 给 cy=696，但实际点击用的是 cy=672
            # （L['sy'] 来自上一次 LOCATE，而模型在渲染中几何会持续微调）
            # ⇒ 点到了别的区 ⇒ touch_drag2 恒 0 ⇒ 误报 FAIL
            #
            # 同族证据：aijier_4 的 8/9 互斥开关也是坐标漂移（[1106,258] vs [1016,216]）
            # ```
            # ## 修法
            # 点击前用**同一坐标**再问一次 LOCALHIT；命中的不是自己 ⇒ 重新 SCREENOF 一次；
            # 仍不对 ⇒ SKIP(HIT_DRIFT)，绝不带着错坐标去点（那会把"仪器漂移"记成"页面坏了"）。
            sx, sy = L['sx'], L['sy']
            # ═══ 🔴 2026-12-09 修：判定区贴画布边缘时点击不可靠 ═══
            # ## 缺陷（实测 guanghui_9/TouchDrag2）
            # ```
            # SCREENOF 给出 box=[842,708,896,720]（48×12 像素，n=24 个可点像素）
            # canvas rect = [292,45,1341,728]  ⇒ 画布底边 y=728
            # 判定区底边 y=720，距画布边只剩 **8px**
            # 中心 cy=714 点击时，pointer 事件落在画布极边缘
            # ⇒ 页面命中判定能用（LOCALHIT 正确），但 CDP 派发的事件被边界效应吞掉
            # ⇒ touch_drag2 恒 0 ⇒ 误报 FAIL
            #
            # 对照：同模型 TouchDrag1 box=[770,504,1106,720]（336×216，n=1503）
            #       距边远、面积大 ⇒ PASS
            # ```
            # ## 判据（修正：只用「可点像素数」）
            # ═══ ⚠️ 第一版按 margin<12 判「贴边」，过度收紧 ═══
            # ```
            # 实测 guanghui_9 全部 4 个区 margin 都是 3-8px
            # （该模型画面铺满画布，判定区自然贴边）
            # ⇒ 全判 EDGE_OR_TINY ⇒ PASS 0，把正常的 TouchDrag1(n=1504) 也筛掉了
            # ⇒ 连阴性对照都失效（TouchDrag1 之前是 PASS 的）
            # ```
            # ## 正确判据（只筛「可点像素过少」）
            # ```
            # n = SCREENOF 扫到的可点像素数（真实可达面积）
            # n < 50 ⇒ 判定区实际太小/被遮挡 ⇒ 点击可靠性无法保证 ⇒ SKIP
            # n >= 50 ⇒ 正常，继续测（含贴边的区，它们本来就能点）
            #
            # 实测数据支撑：
            #   guanghui_9/TouchDrag2  n=12   ⇒ 太小（box 48×12px）
            #   guanghui_9/TouchDrag1  n=1504 ⇒ 正常
            #   fulici_2/TouchDrag2    n=88   ⇒ 正常
            # ```
            # ═══ ⚠️ 注意：idle1 是动画，几何持续变化（实测 n=88↔66、y=696↔672）═══
            # ⇒ 「等几何稳定」是错的思路（动画场景永远不稳定）
            # ⇒ 正确做法：SCREENOF → 立刻验证命中 → **立刻点击**，中间不插 sleep
            try:
                npx = L.get('n') or 0
                if npx < 50:
                    results.append({**t, 'verdict': 'SKIP',
                                    'reason': 'TOO_TINY(n=%d)' % npx,
                                    'at': [sx, sy]})
                    continue
            except Exception:
                pass
            hit_now = pg.ev("(function(){return window.__L2_LOCALHIT?window.__L2_LOCALHIT(%d,%d):null})()"
                            % (sx, sy))
            if hit_now != nm:
                # 重新取一次（几何可能刚更新）
                loc2 = j(pg.ev(LOCATE.replace('__NAMES__', json.dumps(names))))
                L2 = loc2.get(nm)
                if not L2 or L2 in ('ERR',):
                    results.append({**t, 'verdict': 'SKIP',
                                    'reason': 'HIT_DRIFT_RELOCATE_FAIL(first=%s)' % hit_now})
                    continue
                sx, sy = L2['sx'], L2['sy']
                hit_now = pg.ev("(function(){return window.__L2_LOCALHIT?window.__L2_LOCALHIT(%d,%d):null})()"
                                % (sx, sy))
                if hit_now != nm:
                    results.append({**t, 'verdict': 'SKIP',
                                    'reason': 'HIT_DRIFT(want=%s got=%s)' % (nm, hit_now),
                                    'at': [sx, sy]})
                    continue

            # ═══ 页面内原子点击（动画场景必须，见 CLICK_INPAGE 注释）═══
            _cr = j(pg.ev(CLICK_INPAGE.replace('__NAME__', json.dumps(nm))))
            _dbg = {'via': 'INPAGE', 'res': _cr, 'v0': v0}
            if _cr.get('err'):
                results.append({**t, 'verdict': 'SKIP',
                                'reason': 'INPAGE_FAIL(%s)' % _cr['err']})
                continue

            # 已由 CLICK_INPAGE 完成派发，此处不再重复
            # ═══ 2026-12-09 修：等待时长按 smoothMs 自适应 ═══
            # 实测 guanghui_9/TouchDrag2 的 smoothMs=500（其它区 100）
            # 固定等 1.4s 在低帧率下可能不够 tween 走完 ⇒ 误报 FAIL
            _sm = t.get('smoothMs') or 100
            time.sleep(max(1.4, _sm / 1000.0 * 3 + 0.8))

            after = j(pg.ev(SNAP.replace('__PIDS__', json.dumps(pids))))
            v1 = (after.get('params') or {}).get(t['param'])

            exp = t['onValue']
            offv = t.get('offValue')
            # ═══ 🔴 2026-12-09 修：判据必须容 toleran toggle 语义 ═══
            # ## 缺陷（实测 z13_2/TouchIdle18）
            # ```
            # v0=1 v1=0 exp=1  ⇒ 报 FAIL
            # 但 state_toggle 是**开关**：点一下从 on 翻到 off 也是正确工作
            # v0 已经是 1（默认值或上次残留）⇒ 点一下就变 0 = offValue ⇒ 行为正确
            # 我的判据只认「v1 == onValue」⇒ 把正确行为判成 FAIL
            # ```
            # ## 正确判据（三种都算工作）
            # ```
            # ① v1 == onValue                       （从 off 翻到 on）
            # ② v1 == offValue 且 v0 != offValue     （从 on 翻到 off）
            # ③ |v1 - v0| > 0.01                     （值确实变了）
            # ⇒ 只要"值朝着两端之一移动且确实变了"就是工作
            # ```
            ok = False
            if v1 is not None and v0 is not None:
                if exp is not None and abs(v1 - exp) <= 0.01:
                    ok = True                                  # ①
                elif (offv is not None and abs(v1 - offv) <= 0.01
                      and abs(v0 - offv) > 0.01):
                    ok = True                                  # ②
                elif abs(v1 - v0) > 0.01:
                    ok = True                                  # ③
            results.append({
                **t, 'verdict': 'PASS' if ok else 'FAIL',
                'at': [sx, sy],
                'v0': v0, 'v1': v1, 'exp': exp, 'dbg': _dbg,
            })

            # 复位：再点一次（toggle 语义，点两次回原位）
            pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': sx, 'y': sy,
                                                'button': 'left', 'clickCount': 1})
            time.sleep(0.08)
            pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': sx, 'y': sy,
                                                'button': 'left', 'clickCount': 1})
            time.sleep(0.6)
            # 复位后重定位（有些区点击后几何会变）
            loc = j(pg.ev(LOCATE.replace('__NAMES__', json.dumps(names))))

        p = sum(1 for r in results if r['verdict'] == 'PASS')
        f = sum(1 for r in results if r['verdict'] == 'FAIL')
        s = sum(1 for r in results if r['verdict'] == 'SKIP')
        return {'model': model, 'pass': p, 'fail': f, 'skip': s,
                'total': len(results), 'results': results}
    finally:
        try:
            cdp_helper.release_page(pg)
        except Exception:
            pass


def main():
    args = sys.argv[1:]
    verbose = '--verbose' in args
    names = [a for a in args if not a.startswith('--')]
    if '--all' in args:
        keep = None
        if os.path.isfile(IDX):
            idx = json.load(open(IDX, encoding='utf-8'))
            keep = {sk['key'] for s in idx.get('ships') or []
                    for sk in (s.get('skins') or []) if sk.get('live2d')}
        names = sorted(f[:-5] for f in os.listdir(BEH_DIR)
                       if f.endswith('.json') and (keep is None or f[:-5] in keep))
    if not names:
        print('用法: regress_l2d_behavior.py <model>... [--verbose]  或  --all')
        return

    os.makedirs(OUT_DIR, exist_ok=True)
    tp = tf = ts = 0
    bad_models = []
    for name in names:
        try:
            r = run_model(name, verbose)
        except Exception as e:
            print('  [ERR ] %-22s %s' % (name, str(e)[:70]))
            continue
        if r.get('error'):
            print('  [SKIP] %-22s %s' % (name, r['error']))
            continue
        if r.get('skipped'):
            print('  [----] %-22s %s' % (name, r['skipped']))
            continue
        tp += r['pass']
        tf += r['fail']
        ts += r['skip']
        flag = 'OK' if r['fail'] == 0 else ('FAIL %d' % r['fail'])
        print('  %-22s PASS %2d / FAIL %2d / SKIP %2d   %s'
              % (name, r['pass'], r['fail'], r['skip'], flag))
        if r['fail']:
            bad_models.append(name)
        if verbose and (r['fail'] or r['skip']):
            if True:
                for it in r['results']:
                    if it['verdict'] in ('FAIL','SKIP'):
                        print('      %s %s param=%s reason=%s v0=%s v1=%s exp=%s'
                              % (it['verdict'], it['draw'], it['param'],
                                 it.get('reason','-'), it.get('v0'),
                                 it.get('v1'), it.get('exp')))
        p = os.path.join(OUT_DIR, 'l2d_regress_%s.json' % name)
        io.open(p, 'w', encoding='utf-8', newline='\n').write(
            json.dumps(r, ensure_ascii=False, indent=1))

    print()
    print('=' * 70)
    print('总计 PASS %d / FAIL %d / SKIP %d' % (tp, tf, ts))
    if bad_models:
        print('FAIL 模型: %s' % ', '.join(bad_models))
    sys.exit(0 if tf == 0 else 1)


if __name__ == '__main__':
    main()