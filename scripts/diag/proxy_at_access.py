"""用 Proxy 捕获 am 的属性访问 —— 直接证明哪些 at 子键被消费。

## 为什么放弃消融
消融要求"基线可复现"，但点击本身有状态：
  · `limit_time` / `click_cd` 冷却 ⇒ 第二次点击可能不触发
  · 上次播放的动作 / 上次的 dragTarget ⇒ 影响下次判定
实测连 at.type（主分派器）都 OUT_OF_SCOPE ⇒ **消融路线在这个被测对象上不可行**。

## 本方案（不需要基线可复现）
把 `__l2ActionFor(draw)` 返回的 `am` 包一层 Proxy，记录**每一次属性读取**。
点一次 → 看日志里出现了哪些键 ⇒ 那就是被消费的字段。
同时记录 `am.at` 内部的访问（at 本身也要包）。

## 判据
某 at 子键出现在访问日志里 ⇒ 被消费（强证据：代码真的读了它）
未出现 ⇒ 只可能是"读 it 的分支没被这次点击走到"，需换点击点复核（记 UNKNOWN，不判阴性）

## 为什么这是强证据
Proxy 的 get 陷阱只有真实 `obj[prop]` 才会触发（含可选链 `obj?.prop`），
不是正则猜。比"搜到关键词"和"消融后行为不变"都直接。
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

FREEZE = r"""
(function(){try{
  window.__l2EnableIdleAuto=false; window.__l2AmbientOn=false; window.__noRest=true;
  return 'frozen';
}catch(e){return 'ERR:'+e}})()
"""

# 包装：拦截 __l2ActionFor，返回 Proxy，记录 get
INSTALL = r"""
(function(){
  window.__amGets=[];          // [{draw, kind:'am'|'at', key}]
  window.__amRaw=[];
  if(window.__amWrapped) return 'already';
  var orig=window.__l2ActionFor;
  if(typeof orig!=='function') return 'no ActionFor';
  window.__amRawStore={};
  window.__l2ActionFor=function(name){
    var am=orig.apply(null, arguments);
    if(!am) return am;
    var key=String(name);
    // 同一 am 只包一次
    if(window.__amRawStore[key]===am) return am.__proxy||am;
    window.__amRawStore[key]=am;
    var p=new Proxy(am,{
      get:function(t,k){
        if(typeof k==='string'){
          window.__amGets.push({draw:key, kind:'am', key:k});
          if(k==='at' && t[k] && typeof t[k]==='object' && !t[k].__proxy){
            var atp=new Proxy(t[k],{
              get:function(t2,k2){
                if(typeof k2==='string')
                  window.__amGets.push({draw:key, kind:'at', key:k2});
                return t2[k2];
              }
            });
            atp.__proxy=atp;
            try{ Object.defineProperty(t[k],'__proxy',{value:atp,enumerable:false,configurable:true}); }catch(e){}
            return atp;
          }
        }
        return t[k];
      }
    });
    try{ Object.defineProperty(am,'__proxy',{value:p,enumerable:false,configurable:true}); }catch(e){}
    return p;
  };
  window.__amWrapped=1;
  return 'installed';
})()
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


def rows_of(model):
    return [r for r in (MAP.get(model) or []) if isinstance(r, dict)]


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


def probe_model(model, subs):
    """在同一个模型上，把所有感兴趣的 draw 都点一遍，收集访问日志。"""
    rows = rows_of(model)
    draws = []
    for r in rows:
        d = r.get('draw')
        if d and d not in draws:
            draws.append(d)
    key_draws = {}
    for s in subs:
        key_draws[s] = [r['draw'] for r in rows
                        if s in (r.get('at') or {}) and r.get('draw')]
    url = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=%s&tab=live2d' % model
    tab = Tab(url)
    out = {}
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
        inst = tab.ev(INSTALL)
        # 先预热：让本地脚本的 am 也走 Proxy（多取几次）
        for d in draws[:40]:
            tab.ev("window.__l2ActionFor&&window.__l2ActionFor(%s)" % json.dumps(d))

        targets = set()
        for s in subs:
            for d in (key_draws.get(s) or []):
                targets.add(d)
        if not targets:
            targets = set(draws[:8])

        clicked = []
        for d in list(targets)[:12]:
            pt, hit = find_point(tab, [d])
            if not pt:
                continue
            clicked.append(d)
            for _ in range(2):
                tab.ev(DISP % (pt[0], pt[1]))
                time.sleep(0.75)
        # 也点常规区，确保主分派路径走到
        pt2, hit2 = find_point(tab, draws[:12])
        if pt2:
            for _ in range(2):
                tab.ev(DISP % (pt2[0], pt2[1]))
                time.sleep(0.75)

        log = tab.ev('JSON.stringify(window.__amGets||[])')
        return {'model': model, 'install': inst, 'clicked': clicked,
                'log': json.loads(log or '[]')}
    finally:
        tab.close()


def main():
    print('== Proxy 捕获 am/at 属性访问（%s）==' % PLAN_NAME)
    # 按模型分组
    by_model = {}
    for s, m in PLAN.items():
        by_model.setdefault(m, []).append(s)
    print('  涉及 %d 个模型' % len(by_model))
    print()

    all_at, all_am = set(), set()
    per_sub = {}
    for model, subs in by_model.items():
        r = probe_model(model, subs)
        at_keys, am_keys = set(), set()
        for e in r['log']:
            if e.get('kind') == 'at':
                at_keys.add(e['key'])
            else:
                am_keys.add(e['key'])
        all_at |= at_keys
        all_am |= am_keys
        print('  %-24s %s' % (model, r['install']))
        print('    am 访问: %s' % sorted(am_keys)[:16])
        print('    at 访问: %s' % sorted(at_keys)[:16])
        for s in subs:
            per_sub[s] = (s in at_keys)

    print()
    print('=' * 74)
    print('at 子键访问结论（Proxy 实测，非正则猜测）')
    print('=' * 74)
    hit = [s for s, v in per_sub.items() if v]
    miss = [s for s, v in per_sub.items() if not v]
    print('  ✅ 点击时被读过 %d 个: %s' % (len(hit), sorted(hit)))
    print('  ❓ 本次点击未读到 %d 个: %s' % (len(miss), sorted(miss)))
    print()
    print('  注：未读到 ≠ 一定没实现 —— 可能该子键的分支没被这次点击走到。')
    print('      但"读到了"是**强证据**：代码确实访问了它。')
    out = os.path.join(_ROOT, '.diag', 'at_proxy_result.json')
    json.dump({'hit': sorted(hit), 'miss': sorted(miss),
               'all_at_keys': sorted(all_at), 'all_am_keys': sorted(all_am)},
              open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('  已写', out)


if __name__ == '__main__':
    main()
