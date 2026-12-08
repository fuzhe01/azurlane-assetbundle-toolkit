"""终局验证：曲线把 Param68 推到非零，5 格「电视画面」亮不亮？

## 已确认的链条
```
① 110 个动作组**全部**有 Param68 曲线，起播值都是 0
   idle1 0→6 / idle2 0→7 / idle3 0→7 / home 0→14 / main_3 0→13.3
② 曲线每帧写自己的值 ⇒ 外部写入被覆盖（这就是「写 30 读回 0」的原因）
③ 若曲线把 Param68 推到 6/7，那 5 个 drawable（idleN_000）会不会亮？
```

## 判据
播 idle2（Param68 → 7），在**播放过程中**连续采样：
· Param68 的实际值
· 5 个 drawable（1626-1630）的 vis / opacity
· 与之对照：ArtMesh224/81（Param68 真正驱动的雪花）

若 Param68 到 7 而 idleN_000 仍 vis=0 ⇒ **它们与 Param68 无关** ⇒ 死资源确认。
若 Param68 到 7 而 idleN_000 亮了 ⇒ 之前「死资源」结论错，需重做。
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

# 采样：Param68 / 5 格画面 / 雪花件
SNAP = r"""(function(){
  var c=window.__l2ModelRef().internalModel.coreModel;
  var out={p68:null, screen:[], snow:[]};
  var i68=c.getParameterIndex('Param68');
  if(i68>=0) out.p68=+c.getParameterValueByIndex(i68).toFixed(2);
  var scr=[1626,1627,1628,1629,1630];
  for(var k=0;k<scr.length;k++){
    var d=scr[k], v=0, o=0;
    try{ v=c.getDrawableDynamicFlagIsVisible(d)?1:0; }catch(e){}
    try{ o=+c.getDrawableOpacity(d).toFixed(2); }catch(e){}
    out.screen.push([d,v,o]);
  }
  var sn=[856,857];
  for(var m2=0;m2<sn.length;m2++){
    var dd=sn[m2], vv=0, oo=0;
    try{ vv=c.getDrawableDynamicFlagIsVisible(dd)?1:0; }catch(e){}
    try{ oo=+c.getDrawableOpacity(dd).toFixed(2); }catch(e){}
    out.snow.push([dd,vv,oo]);
  }
  return JSON.stringify(out);})()"""

pg = cdp_helper.open_page(URL, win=(1400, 900), tag='finaltv')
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

    print('=== 播 idle2（其 Param68 曲线 0→7），全程采样 ===')
    pg.ev("""(function(){
      try{ var mm=window.__l2ModelRef().internalModel.motionManager;
        mm.startMotion('idle2',0,3); }catch(e){}
      return 1;})()""")

    max68 = 0
    any_screen_lit = False
    snow_seen = False
    for t in range(14):
        time.sleep(0.45)
        s = pg.ev(SNAP)
        if isinstance(s, str):
            s = json.loads(s)
        p68 = s.get('p68')
        if p68 is not None:
            max68 = max(max68, abs(float(p68)))
        lit = [x for x in s.get('screen') or [] if x[1] == 1 or x[2] > 0.01]
        snow = [x for x in s.get('snow') or [] if x[1] == 1 or x[2] > 0.01]
        if lit:
            any_screen_lit = True
        if snow:
            snow_seen = True
        print(f'  t={t*0.45:4.1f}s  Param68={p68}  画面5格亮={len(lit)}  雪花件亮={len(snow)}')

    print()
    print('=' * 62)
    print(f'Param68 峰值: {max68}')
    print(f'5 格画面曾亮: {any_screen_lit}')
    print(f'雪花件曾亮:   {snow_seen}')
    print()
    if max68 > 1 and not any_screen_lit:
        print('结论：Param68 确实到了 %.1f，但 5 格画面**始终不亮**' % max68)
        print('  ⇒ 它们与 Param68 无关，死资源确认')
    elif any_screen_lit:
        print('结论：画面亮了 ⇒ 之前的死资源结论错，需重做')
    else:
        print('结论：Param68 没上去，采样窗口不够或动作没播')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass