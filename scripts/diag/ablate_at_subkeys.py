"""消融判据 v2：只读**离散事件计数**与**播放组**，并先关掉所有自发活动。

## v1 为什么失败（两层，逐层定位）
① 读了 `pill` / `touch_drag23` —— 它们随点击在 on/off、0/1 跳（circle 切档固有行为）
② 改完①仍不稳（连 at.type 都 OUT_OF_SCOPE）⇒ 根因是**点击会播动作**，
   动作使 currentGroup 与参数持续变化 ⇒ 三次点击的序列本身就不重复。

## v2 判据（三次点击的**累积增量**，不是逐步快照）
```
groupBefore   点击前的播放组（只取一次）
groupAfter    最后一次点击后的播放组
dAw = aw_after - aw_before      listener 累加写入次数（单调递增计数器）
dFn = fn_after - fn_before      fireTrigger 次数
dCbn= cbn_after- cbn_before     被 ignore 门拦的次数
paramsAfter   末值（只对"非 volatile"参数）
```
单调计数器只读差量 ⇒ 与点击时刻的动画相位无关。
③ 前置：关掉 idle 自动轮转 / 环境 / rest 复位，避免自发状态变化。
"""
import io
import json
import os
import sys
import time

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(_ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(_ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

from cdp_tab import Tab

PLAN_NAME = os.environ.get('AB_PLAN', 'at_ablation_plan.json')
PLAN = json.load(open(os.path.join(_ROOT, '.diag', PLAN_NAME), encoding='utf-8'))
MAP = json.load(open(os.path.join(_ROOT, 'Output', 'gallery_v2',
                                  'ship_l2d_map.json'), encoding='utf-8'))

# 前置：冻结自发活动
FREEZE = r"""
(function(){try{
  window.__l2EnableIdleAuto=false;
  window.__l2AmbientOn=false;
  window.__noRest=true;
  if(window.__l2IdleAutoState) window.__l2IdleAutoState();
  return 'frozen';
}catch(e){return 'ERR:'+e}})()
"""

# 打点：单调计数器基线 + 参数末值
BASE = r"""
(function(){try{
  window.__abBase={
    aw:(window.__l2AccumWrites||0),
    fn:(window.__l2AnimFireN||0),
    cbn:(window.__l2ClickBlockedByIgnore||0),
    cn:(window.__l2PutOk||window.__l2CommitTotal||0)
  };
  var m=window.__l2ModelRef();
  window.__abGroup0=((m.internalModel.motionManager.state||{}).currentGroup)||null;
  return JSON.stringify(window.__abBase);
}catch(e){return 'ERR:'+e}})()
"""

AFTER = r"""
(function(){try{
  var m=window.__l2ModelRef(); if(!m) return 'null';
  var cm=m.internalModel.coreModel;
  var sv={};
  (window.__abParams||[]).forEach(function(p){
    var i=cm.getParameterIndex(p);
    if(i>=0) sv[p]=+(cm.getParameterValueByIndex(i)).toFixed(2);
  });
  var b=window.__abBase||{};
  return JSON.stringify({
    dAw:(window.__l2AccumWrites||0)-(b.aw||0),
    dFn:(window.__l2AnimFireN||0)-(b.fn||0),
    dCbn:(window.__l2ClickBlockedByIgnore||0)-(b.cbn||0),
    group:(m.internalModel.motionManager.state||{}).currentGroup||null,
    sv:sv});
}catch(e){return 'ERR:'+e}})()
"""

DISP = r"""
(function(cx,cy){try{
  var w=document.getElementById('l2wrap'); if(!w) return 'no wrap';
  var mk=function(t,b){return new PointerEvent(t,{bubbles:true,cancelable:true,
    clientX:cx,clientY:cy,pointerId:1,pointerType:'mouse',isPrimary:true,
    button:0,buttons:b,width:1,height:1,pressure:t==='pointerdown'?0.5:0});};
  w.dispatchEvent(mk('pointerdown',1));
  setTimeout(function(){ w.dispatchEvent(mk('pointerup',0)); },60);
  return 'ok';
}catch(e){return 'ERR:'+e}})(%d,%d)
"""

ABLATE = r"""
(function(key){try{
  var n=0;
  for(var i=0;i<window.__abDraws.length;i++){
    var a=window.__l2ActionFor?window.__l2ActionFor(window.__abDraws[i]):null;
    if(!a) continue;
    if(a.at && a.at[key]!==undefined){ a.at[key]=undefined; n++; }
    if(a[key]!==undefined) a[key]=undefined;
  }
  return 'ablated='+n;
}catch(e){return 'ERR:'+e}})(('%s'))
"""

RESET = r"""
(function(){try{
  window.__l2DragTarget=Object.create(null);
  window.__l2AccumWrites=0;
  window.__l2AnimFireN=0;
  window.__l2ClickBlockedByIgnore=0;
  return 'reset';
}catch(e){return 'ERR:'+e}})()
"""


def rows_of(model):
    return [r for r in (MAP.get(model) or []) if isinstance(r, dict)]


def draws_and_params(model, sub):
    rows = rows_of(model)
    draws = []
    for r in rows:
        d = r.get('draw')
        if d and d not in draws:
            draws.append(d)
    key_draws = [r['draw'] for r in rows
                 if sub in (r.get('at') or {}) and r.get('draw')]
    volatile = set()
    for r in rows:
        at = r.get('at') or {}
        if at.get('circle'):
            for p in (r.get('param'), r.get('parameter')):
                if p:
                    volatile.add(p)
    params = []
    for r in rows:
        for p in (r.get('param'), r.get('parameter')):
            if p and p not in params and p not in volatile:
                params.append(p)
    return (key_draws or draws), params


def find_point(tab, draws):
    r = tab.ev(r"""
(function(ds){
  var f=window.__l2LocalHitAll; var w=document.getElementById('l2wrap');
  if(!f||!w) return '{}';
  var r=w.getBoundingClientRect();
  for(var iy=1;iy<200;iy++){ for(var ix=1;ix<200;ix++){
    var cx=r.left+r.width*ix/200, cy=r.top+r.height*iy/200;
    var arr=null; try{ arr=f(cx,cy); }catch(e){ continue; }
    if(!arr) continue;
    for(var k=0;k<arr.length;k++){ var o=arr[k];
      if(o&&ds.indexOf(o.name)>=0)
        return JSON.stringify({name:o.name,p:[Math.round(cx),Math.round(cy)]}); }
  }}
  return '{}';
})(('%s'))
""" % json.dumps(draws))
    try:
        d = json.loads(r or '{}')
        return d.get('p'), d.get('name')
    except Exception:
        return None, None


def measure(tab, pt, n=3):
    """点 n 次，返回累积增量（稳定量）。"""
    tab.ev(BASE)
    for _ in range(n):
        tab.ev(DISP % (pt[0], pt[1]))
        time.sleep(0.7)
    time.sleep(0.6)
    return tab.ev(AFTER)


def probe_one(sub, model):
    if not rows_of(model):
        model = 'feiteliekaer_4'
    cand, params = draws_and_params(model, sub)
    if not cand:
        return sub, model, None, 'no at rows'
    url = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=%s&tab=live2d' % model
    tab = Tab(url)
    try:
        for _ in range(90):
            if tab.ev("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
                      "return m?1:0})()") == 1:
                break
            time.sleep(0.5)
        time.sleep(2.2)
        tab.ev(FREEZE)
        tab.ev("(function(){try{window.__l2play('idle1');return 1}catch(e){return 0}})()")
        time.sleep(2.5)
        tab.ev("(function(){window.__abDraws=%s;window.__abParams=%s;return 1})()"
               % (json.dumps(cand), json.dumps(params[:16])))

        pt, hit = find_point(tab, cand)
        if not pt:
            return sub, model, None, 'no clickable point'

        # 噪声对照：同一状态连测两遍，累积增量必须一致
        a = measure(tab, pt)
        b = measure(tab, pt)
        if a != b:
            return sub, model, None, 'OUT_OF_SCOPE 增量不稳 a=%s b=%s' % (
                str(a)[:40], str(b)[:40])

        tab.ev(RESET)
        time.sleep(0.3)
        ab = tab.ev(ABLATE % sub)
        time.sleep(0.3)
        c = measure(tab, pt)
        same = (c == a)
        return sub, model, same, '%s hit=%s A=%s C=%s' % (
            ab, hit, str(a)[:34], str(c)[:34])
    except Exception as e:
        return sub, model, None, 'ERR %s' % str(e)[:60]
    finally:
        tab.close()


def main():
    print('== at 子键消融 v2（离散增量判据 + 冻结自发活动）==')
    print('  plan:', PLAN_NAME, '条目', len(PLAN))
    print()
    unused, used, skip = [], [], []
    for sub, model in PLAN.items():
        s, m, same, detail = probe_one(sub, model)
        if same is None:
            skip.append((s, m, detail))
            print('  at.%-17s %-22s ⚠ %s' % (s, m, detail[:78]))
        elif same:
            unused.append((s, m))
            print('  at.%-17s %-22s ❌ 未被消费' % (s, m))
        else:
            used.append((s, m))
            print('  at.%-17s %-22s ✅ 被消费' % (s, m))
    print()
    print('  ❌ 未被消费 %d: %s' % (len(unused), [x[0] for x in unused]))
    print('  ✅ 被消费   %d: %s' % (len(used), [x[0] for x in used]))
    print('  ⚠ 无判定   %d: %s' % (len(skip), [x[0] for x in skip]))
    out = os.path.join(_ROOT, '.diag', 'at_ablation_result.json')
    json.dump({'unused': unused, 'used': used, 'skip': skip},
              open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('  已写', out)


if __name__ == '__main__':
    main()
