"""第5条 - 13【终极】：什么参数真正控制「电视画面」？

## 已经排除的
· `p`(touch_drag27) 不驱动任何电视参数（冻结+可逆性检验已证）
· `Param15` 是「嘴巴切换」，不是画面

## 本脚本要回答
1. 24 个电视参数里，哪些**真的改变画面**（用 drawable 可见性/几何变化判）
2. 点 `TouchDrag23/24` 后，电视参数有没有变（走真实 listener 链）
3. 若点判定区不改变电视参数 ⇒「点箭头换台」在画廊里确实不成立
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

TV = ["Param20", "Param39", "Param50", "Param51", "Param53", "Param54",
      "Param55", "Param56", "Param58", "Param59", "Param61", "Param68",
      "Param74", "Param76", "Param105", "Param200", "Param204", "Param226"]

FREEZE = r"""(function(){
  try{
    var im=window.__l2ModelRef().internalModel;
    try{ im.motionManager.stopAllMotions(); }catch(e){}
    try{ if(im.eyeBlink) im.eyeBlink=false; }catch(e){}
    try{ if(im.breath) im.breath=false; }catch(e){}
    try{ if(im.physics) im.physics=false; }catch(e){}
    try{ im.motionManager.update=function(){}; }catch(e){}
    return 'FROZEN';
  }catch(e){ return 'ERR:'+e; }
})()"""

# 快照：电视参数 + 全部 drawable 可见性指纹
SNAP = ("(function(){var c=window.__l2ModelRef().internalModel.coreModel;"
        "var out={p:{},vis:0,n:0};var names=%s;"
        "for(var i=0;i<names.length;i++){var idx=c.getParameterIndex(names[i]);"
        "if(idx>=0)out.p[names[i]]=+c.getParameterValueByIndex(idx).toFixed(3);}"
        "var cnt=c.getDrawableCount();var h=0;"
        "for(var d=0;d<cnt;d++){try{if(c.getDrawableDynamicFlagIsVisible(d))h=(h*31+d+1)>>>0;}catch(e){}}"
        "out.vis=h;out.n=cnt;"
        "return JSON.stringify(out);})()") % json.dumps(TV)

WRITE = r"""(function(pid,v){
  try{
    var c=window.__l2ModelRef().internalModel.coreModel;
    var i=c.getParameterIndex(pid);
    if(i<0) return 'NO';
    c.setParameterValueByIndex(i, v); c.update();
    return +c.getParameterValueByIndex(i).toFixed(3);
  }catch(e){ return 'ERR:'+e; }
})"""

CLICK = r"""(function(which){
  try{
    var name = which==='L' ? 'TouchDrag24' : 'TouchDrag23';
    var r=window.__l2ListenerApply(2,{draw:name, actionName:null, idle:null});
    return JSON.stringify({ret:!!r, draw:name});
  }catch(e){ return JSON.stringify({err:String(e)}); }
})"""

pg = cdp_helper.open_page(URL, win=(1400, 900), tag='tvfinal')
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
    print('冻结:', pg.ev(FREEZE))
    time.sleep(1.5)

    base = json.loads(pg.ev(SNAP))
    print()
    print(f'基线: {base["n"]} 个 drawable, vis指纹={base["vis"]}')
    print()

    print('=== A. 逐个扫电视参数，看哪个改变 drawable 可见性指纹 ===')
    drivers = []
    for name in TV:
        rng = pg.ev(f"""(function(){{
          var c=window.__l2ModelRef().internalModel.coreModel;
          var i=c.getParameterIndex('{name}');
          if(i<0) return null;
          return JSON.stringify([+c.getParameterMinimumValue(i).toFixed(2),
                                 +c.getParameterMaximumValue(i).toFixed(2)]);}})()""")
        if not rng or str(rng) == 'null':
            continue
        lo, hi = json.loads(rng)
        if abs(hi - lo) < 1e-6:
            continue
        res = []
        for v in (lo, (lo + hi) / 2, hi):
            pg.ev(WRITE + f'("{name}",{v})')
            time.sleep(0.2)
            s = json.loads(pg.ev(SNAP))
            res.append(s['vis'])
        pg.ev(WRITE + f'("{name}",{base["p"].get(name, 0)})')
        changed = len(set(res)) > 1
        mark = '★ 改变画面' if changed else '  无影响'
        print(f'  {name:12s} [{lo},{hi}]  vis指纹={res}  {mark}')
        if changed:
            drivers.append(name)

    print()
    print(f'⇒ 真正改变 drawable 可见性的电视参数: {drivers if drivers else "无"}')

    # 复位
    for name in TV:
        if name in base['p']:
            pg.ev(WRITE + f'("{name}",{base["p"][name]})')
    time.sleep(0.5)

    print()
    print('=== B. 点判定区（真实 listener 链）后电视参数是否变 ===')
    b2 = json.loads(pg.ev(SNAP))
    print(f'  点击前 vis指纹={b2["vis"]}')
    for which in ('R', 'R', 'L'):
        c = json.loads(pg.ev(CLICK + f"('{which}')"))
        time.sleep(0.4)
        s = json.loads(pg.ev(SNAP))
        dp = {k: s['p'][k] for k in TV if k in base['p'] and s['p'].get(k) != base['p'][k]}
        print(f'  点 {c.get("draw")} ({which})  电视参数变化={json.dumps(dp, ensure_ascii=False)}'
              f'  vis指纹={s["vis"]} (基线 {base["vis"]})')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
