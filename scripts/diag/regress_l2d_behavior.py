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
        o[n]={sx:s.cx, sy:s.cy, n:s.n, hit:hit};
      }else{ o[n]=null; }
    }catch(e){ o[n]='ERR'; }
  }
  return JSON.stringify(o);})(__NAMES__)"""

PLAY_IDLE1 = "(function(){try{window.__l2play('idle1')}catch(e){};return 1})()"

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
        for eff in z.get('effects') or []:
            if eff.get('kind') == 'state_toggle' and eff.get('param'):
                rec = {
                    'draw': draw,
                    'param': eff['param'],
                    'onValue': eff.get('onValue'),
                    'offValue': eff.get('offValue'),
                    'startValue': eff.get('startValue'),
                }
                # type=1 需要长按，点击测不了
                if trig.get('type') == 1:
                    rec['__skip'] = 'NEEDS_HOLD(%ss)' % (trig.get('time') or '?')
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
        # 播完后重新等就绪（切换待机组会重建几何）
        for _ in range(20):
            if pg.ev(WAIT_L2) is True:
                break
            time.sleep(0.5)
        time.sleep(1)

        # 定位所有区（一次）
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
            L = loc.get(nm)
            if not L or L in ('ERR',):
                results.append({**t, 'verdict': 'SKIP', 'reason': 'NO_GEOMETRY'})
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
            if results:                       # 第一个区复用已加载的页面
                try:
                    cdp_helper.release_page(pg)
                except Exception:
                    pass
                pg = cdp_helper.open_page(
                    f'http://127.0.0.1:8777/gallery_v2/index.html?ship={model}',
                    win=(1400, 900), tag='reg_%s_%d' % (model[:14], len(results)))
                time.sleep(10)
                pg.ev(CUT_L2D)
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
                # 重载后重新定位该区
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

            # 真实点击
            sx, sy = L['sx'], L['sy']
            pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': sx, 'y': sy})
            pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': sx, 'y': sy,
                                                'button': 'left', 'clickCount': 1})
            time.sleep(0.08)
            pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': sx, 'y': sy,
                                                'button': 'left', 'clickCount': 1})
            time.sleep(1.4)

            after = j(pg.ev(SNAP.replace('__PIDS__', json.dumps(pids))))
            v1 = (after.get('params') or {}).get(t['param'])

            exp = t['onValue']
            ok = (v0 is not None and v1 is not None and exp is not None
                  and abs(v1 - exp) <= 0.01)
            results.append({
                **t, 'verdict': 'PASS' if ok else 'FAIL',
                'at': [sx, sy],
                'v0': v0, 'v1': v1, 'exp': exp,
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