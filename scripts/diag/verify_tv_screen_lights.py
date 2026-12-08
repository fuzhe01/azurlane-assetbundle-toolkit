"""第5条 - 17【终极】：谁能点亮这 5 个「电视画面」drawable？

## 已确认
5 个 drawable（idle8/6/5/3/2_000，idx 1626-1630）当前全部 vis=0 / op=0，
包围盒与显示器完全重合 ⇒ 它们是「电视画面」的 5 个候选格。

## 本脚本判据
1. 扫描全部 478 参数，看谁能改这 5 个的 vis 或 op
2. 若全部 478 都改不了 ⇒ 它们在此 moc3 里是**死资源**（只能靠 motion 的
   PartOpacity 曲线或 Drawable 曲线的 keyform 切换，而 moc3 里没有）
3. 同时验证动画播放能否点亮它们（播 idle2/idle3/idle5/idle6/idle8）

⚠️ 必须**不冻结** motionManager（要让动作曲线生效），
   但要把基线固定在「所有参数归零」状态。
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

TARGETS = [1626, 1627, 1628, 1629, 1630]

# 读这 5 个的 vis/op
READ5 = ("(function(){var c=window.__l2ModelRef().internalModel.coreModel;"
         "var t=%s,out=[];"
         "for(var i=0;i<t.length;i++){var d=t[i];var v=0,o=0;"
         "try{ v=c.getDrawableDynamicFlagIsVisible(d)?1:0; }catch(e){}"
         "try{ o=+c.getDrawableOpacity(d).toFixed(3); }catch(e){}"
         "out.push([d,v,o]);}"
         "return JSON.stringify(out);})()") % json.dumps(TARGETS)

ALLPARAMS = r"""(function(){
  var c=window.__l2ModelRef().internalModel.coreModel;
  var ids=c._parameterIds, out=[];
  for(var i=0;i<ids.length;i++){
    var nm='';
    try{ nm=ids[i].getString?ids[i].getString():String(ids[i]); }catch(e){}
    out.push(nm);
  }
  return JSON.stringify(out);
})()"""

SETP = r"""(function(pid,v){
  var c=window.__l2ModelRef().internalModel.coreModel;
  var i=c.getParameterIndex(pid);
  if(i<0) return 0;
  c.setParameterValueByIndex(i, v); c.update();
  return 1;})"""

PLAY = r"""(function(g){
  try{
    var im=window.__l2ModelRef().internalModel;
    var mm=im.motionManager;
    var arr=mm.definitions[g]||[];
    if(!arr.length) return 'NO_GROUP';
    mm.startMotion(g, 0, 3);
    return 'OK';
  }catch(e){ return 'ERR:'+e; }})(__G__)"""
# ⚠️⚠️ 结尾必须是 })(arg)，不是 })()。2026-12-08 审核抓到：原写 })() 是无参 IIFE，形参 g 恒 undefined
# ⇒ mm.definitions[undefined] 为空 ⇒ 首行 return NO_GROUP 提前退出 ⇒ 5 个动作一次都没播（脚本把 NO_GROUP 和未点亮一起打印，肉眼看不出）
# 修法：末尾改 })(__G__)，调用时用 replace 填真实组名。

STOP = r"""(function(){try{window.__l2ModelRef().internalModel.motionManager.stopAllMotions();}catch(e){}return 'STOP';})()"""

pg = cdp_helper.open_page(URL, win=(1400, 900), tag='tvlights')
try:
    time.sleep(9)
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
    time.sleep(4)

    params = pg.ev(ALLPARAMS)
    if isinstance(params, str):
        params = json.loads(params)
    print(f'参数总数: {len(params)}')

    base = pg.ev(READ5)
    if isinstance(base, str):
        base = json.loads(base)
    print(f'基线（5 个目标）: {base}')
    print()

    print('=== A. 全 478 参数扫描：谁能点亮这 5 个？===')
    drivers = []
    for pn in params:
        rng = pg.ev(f"""(function(){{
          var c=window.__l2ModelRef().internalModel.coreModel;
          var i=c.getParameterIndex('{pn}');
          if(i<0) return null;
          var lo=+c.getParameterMinimumValue(i), hi=+c.getParameterMaximumValue(i);
          if(Math.abs(hi-lo)<1e-6) return null;
          return JSON.stringify([lo,hi]);}})()""")
        if not rng or str(rng) == 'null':
            continue
        lo, hi = json.loads(rng)
        hit = False
        for v in (lo, hi):
            pg.ev(SETP + f"('{pn}',{v})")
            s = pg.ev(READ5)
            if isinstance(s, str):
                s = json.loads(s)
            for i, (d, vis, op) in enumerate(s):
                if vis != base[i][1] or abs(op - base[i][2]) > 1e-3:
                    hit = True
                    break
            if hit:
                break
        pg.ev(SETP + f"('{pn}',{0})")
        if hit:
            drivers.append(pn)

    print(f'  能改这 5 个的参数: {len(drivers)}')
    if drivers:
        for d in drivers[:20]:
            print(f'    {d}')
    else:
        print('  ❌ 全部 478 个参数都改不了 ⇒ 在当前 moc3 里是死资源')

    print()
    print('=== B. 播 idle2/3/5/6/8 能否点亮 ===')
    pg.ev(STOP)
    time.sleep(0.5)
    for g in ('idle2', 'idle3', 'idle5', 'idle6', 'idle8'):
        r = pg.ev(PLAY.replace("__G__", json.dumps(g)))
        lit = False
        for _ in range(8):
            time.sleep(0.35)
            s = pg.ev(READ5)
            if isinstance(s, str):
                s = json.loads(s)
            if any(x[1] == 1 or x[2] > 0.01 for x in s):
                lit = True
                break
        pg.ev(STOP)
        time.sleep(0.3)
        print(f'  {g:8s} {r}  {"★ 点亮" if lit else "未点亮"}')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
