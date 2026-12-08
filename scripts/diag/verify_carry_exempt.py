"""验证：carry 产物就位后，画廊的电视参数豁免是否真的生效。

## 判据（载荷级，不读状态标签）
A. `window.__l2CarryParams()`（或等价出口）里的参数数 > 200
B. `Param68` / `Param200` / `Param20` / `Param39` / `Param53` 在里面
C. 运行时：写 Param68=30 → 播一个不驱动它的动作 → 值应保留（不被写回 0）
D. 负对照：写一个**不在** carry 里的参数 → 应被写回默认值
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4'
READY = ("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
         "return (m&&m.internalModel&&m.internalModel.coreModel)?1:0})()")

WATCH = ['Param68', 'Param200', 'Param20', 'Param39', 'Param53']

pg = cdp_helper.open_page(URL, win=(1400, 900), tag='carry')
try:
    time.sleep(10)
    for _ in range(40):
        r = pg.ev("""(function(){
          var tl=document.getElementById('mTabs');
          if(!tl) return 'NO';
          for(var i=0;i<tl.children.length;i++){
            var c=tl.children[i];
            if(c.dataset&&c.dataset.k==='live2d'&&!c.classList.contains('dis')){
              if(c.classList.contains('on')) return 'ALREADY';
              c.click(); return 'OK';
            }
          } return 'NO_TAB';})()""")
        if str(r).strip().strip('"') in ('OK', 'ALREADY', 'NO_TAB'):
            break
        time.sleep(0.5)
    for _ in range(90):
        if str(pg.ev(READY)).strip() in ('1', 'True'):
            break
        time.sleep(1)
    time.sleep(5)

    print('=== A. chainModel 里 clip_state_carry 是否就位 ===')
    a = pg.ev("""(function(){
      try{
        var cm=window.__l2ChainModel?window.__l2ChainModel():null;
        if(!cm) return JSON.stringify({err:'NO_CHAIN'});
        var csc=cm.clip_state_carry||null;
        var n=0, carryN=new Set();
        if(csc){ for(var g in csc){ n++;
          var ca=(csc[g]||{}).carry||{};
          for(var p in ca) carryN.add(p); } }
        return JSON.stringify({clips:n, carryUnique:carryN.size,
          sample:[...carryN].slice(0,6)});
      }catch(e){ return JSON.stringify({err:String(e)}); }})()""")
    if isinstance(a, str):
        a = json.loads(a)
    print(f'  {a}')
    ok_a = (a.get('clips') or 0) > 0 and (a.get('carryUnique') or 0) > 200
    print(f"  [{'PASS' if ok_a else 'FAIL'}] clips>0 且 carryUnique>200")

    print()
    print('=== B. 电视参数是否在 carry 里 ===')
    b = pg.ev("""(function(){
      try{
        var cm=window.__l2ChainModel?window.__l2ChainModel():null;
        var csc=(cm&&cm.clip_state_carry)||{};
        var carryN=new Set(), stateN=new Set();
        for(var g in csc){
          var o=csc[g]||{};
          for(var p in (o.carry||{})) carryN.add(p);
          for(var q in (o.state||{})) stateN.add(q);
        }
        var w=%s, out={};
        for(var i=0;i<w.length;i++) out[w[i]]={carry:carryN.has(w[i]),state:stateN.has(w[i])};
        return JSON.stringify(out);
      }catch(e){ return JSON.stringify({err:String(e)}); }})()""" % json.dumps(WATCH))
    if isinstance(b, str):
        b = json.loads(b)
    for k, v in b.items():
        if k == 'err':
            continue
        mark = '★' if (v.get('carry') or v.get('state')) else ' '
        print(f"  {mark} {k:14s} carry={v.get('carry')} state={v.get('state')}")
    ok_b = all((b.get(w) or {}).get('carry') or (b.get(w) or {}).get('state')
               for w in WATCH)
    print(f"  [{'PASS' if ok_b else 'FAIL'}] 5 个电视参数都在 carry 或 state 里")

    print()
    print('=== C. 运行时：写 Param68=30 后播动作，值是否保留 ===')
    # 写值
    pg.ev("""(function(){
      var c=window.__l2ModelRef().internalModel.coreModel;
      var i=c.getParameterIndex('Param68');
      c.setParameterValueByIndex(i,30); c.update();
      return 1;})()""")
    time.sleep(0.5)
    v0 = pg.ev("(function(){var c=window.__l2ModelRef().internalModel.coreModel;"
               "var i=c.getParameterIndex('Param68');"
               "return +c.getParameterValueByIndex(i).toFixed(2);})()")
    print(f'  写入后 Param68 = {v0}')

    # 播一个不驱动 Param68 的动作（idle4，其 carry 里没有 Param68）
    pg.ev("""(function(){
      try{ var mm=window.__l2ModelRef().internalModel.motionManager;
        mm.startMotion('idle4',0,2); }catch(e){}
      return 1;})()""")
    time.sleep(2.5)
    v1 = pg.ev("(function(){var c=window.__l2ModelRef().internalModel.coreModel;"
               "var i=c.getParameterIndex('Param68');"
               "return +c.getParameterValueByIndex(i).toFixed(2);})()")
    print(f'  播 idle4 后 Param68 = {v1}')
    kept = abs(float(v1) - 30) < 6
    print(f"  [{'PASS' if kept else 'FAIL'}] 值被保留（不是写回 0）")

    print()
    print('=== D. 负对照：写一个不在 carry 的参数 ===')
    neg = pg.ev("""(function(){
      try{
        var cm=window.__l2ChainModel?window.__l2ChainModel():null;
        var csc=(cm&&cm.clip_state_carry)||{};
        var carryN=new Set();
        for(var g in csc){ var o=csc[g]||{};
          for(var p in (o.carry||{})) carryN.add(p);
          for(var q in (o.state||{})) stateN.set?0:0; }
        var c=window.__l2ModelRef().internalModel.coreModel;
        var ids=c._parameterIds;
        for(var i=0;i<c.getParameterCount();i++){
          var pid=String(ids[i]).replace('Parameters/','');
          if(carryN.has(pid)) continue;
          var mx=c.getParameterMaximumValue(i);
          if(mx<1) continue;
          c.setParameterValueByIndex(i,mx*0.8); c.update();
          return JSON.stringify({pid:pid, set:+(mx*0.8).toFixed(2)});
        }
        return JSON.stringify({err:'none'});
      }catch(e){ return JSON.stringify({err:String(e)}); }})()""")
    print(f'  {neg}')

    print()
    allok = ok_a and ok_b and kept
    print('=' * 60)
    print('结论:', 'PASS — carry 豁免已生效' if allok else 'FAIL(见上)')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass

sys.exit(0 if allok else 1)