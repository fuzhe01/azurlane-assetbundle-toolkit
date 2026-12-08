"""验证真实点击路径下画面是否 3 档循环。

## 关键区别
旧探针直接写 d27=0..7 到 core（绕过 wrap）⇒ 当然 8 档全不同。
本探针**只走真实点击**，读 core 的 d27（已被 wrap 到 0/1/2）+ 全量 drawable 签名。
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

CUT = r"""(function(){var tl=document.getElementById('mTabs');if(!tl)return 'NO';
for(var i=0;i<tl.children.length;i++){var c=tl.children[i];
if(c.dataset&&c.dataset.k==='live2d'&&!c.classList.contains('dis')){
if(c.classList.contains('on'))return 'A';c.click();return 'OK';}}return 'NO_TAB';})()"""

SNAP = r"""(function(){
  var cm=window.__l2ModelRef&&window.__l2ModelRef().internalModel.coreModel;
  var i=cm?cm.getParameterIndex('touch_drag27'):-1;
  var n=cm&&cm.getDrawableCount?cm.getDrawableCount():0;
  var sig=[];
  for(var k=0;k<n;k++){
    var v=0,p=0;
    try{ v=cm.getDrawableDynamicFlagIsVisible(k)?1:0; }catch(e){}
    try{ p=Math.round(cm.getDrawableOpacity(k)*100); }catch(e){}
    sig.push(v*100000+p);
  }
  return JSON.stringify({d27: i>=0? +cm.getParameterValueByIndex(i).toFixed(2):null,
                         p:(window.__l2DragTarget||{}).touch_drag27, sig:sig});})()"""

CLICK = r"""(function(){try{window.__l2ListenerApply(2,{draw:'TouchDrag23'});return 'OK';}
catch(e){return 'ERR:'+e}})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='realtv')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    pg.ev("(function(){window.__l2RangePatchRefresh&&window.__l2RangePatchRefresh();return 1})()")
    time.sleep(1)
    # 必须先冻结 idle 动画：Param68/200/53 是时间轴动画，
    # 不冻结的话每次采样画面都不同（噪声污染），测不出 d27 的真实档位。
    pg.ev("(function(){try{var mm=window.__l2ModelRef().internalModel.motionManager;"
          "mm.stopAllMotions&&mm.stopAllMotions();}catch(e){}return 1})()")
    time.sleep(2)

    snaps = []
    for i in range(7):
        if i > 0:
            pg.ev(CLICK)
            time.sleep(1.3)
        s = pg.ev(SNAP)
        if isinstance(s, str):
            try:
                s = json.loads(s)
            except Exception:
                continue
        snaps.append(s)
        print(f'第{i}次: p={s.get("p")} d27core={s.get("d27")}')

    print()
    print('=== 画面等价类（只看真实点击序列）===')
    # 只比「d27 敏感」的 drawable 子集：先用 d27=0 与 d27=1 的差异定位这组下标，
    # 再在该子集上判 3 档。全量签名会被 idle 时间轴（Param68/200/53）噪声污染。
    base_sig = snaps[0]['sig']
    sens = None
    for s in snaps[1:]:
        if s.get('d27') != snaps[0].get('d27'):
            sens = [i for i in range(min(len(base_sig), len(s['sig'])))
                    if base_sig[i] != s['sig'][i]]
            break
    if sens:
        print(f'  d27 敏感的 drawable: {len(sens)} 个')
        sub = {k: [snaps[k]['sig'][j] for j in sens if j < len(snaps[k]['sig'])]
               for k in range(len(snaps))}
        groups = []
        used = set()
        for a in range(len(snaps)):
            if a in used:
                continue
            g = [a]
            used.add(a)
            for b in range(a + 1, len(snaps)):
                if b in used:
                    continue
                if sub[a] == sub[b]:
                    g.append(b)
                    used.add(b)
            groups.append(g)
        for g in groups:
            ps = [snaps[i].get('p') for i in g]
            d27s = [snaps[i].get('d27') for i in g]
            print(f'  点击次数 {g}  ⇒ p={ps} d27core={d27s}  【同一画面】')
        print(f'\n⇒ d27 敏感子集上共 {len(groups)} 个不同画面')
        ok = len(groups) == 3
        print(('✅ 3 档循环（符合游戏）' if ok else f'⚠️ {len(groups)} 档，非 3'))
    else:
        print('  ⚠️ 没找到 d27 敏感 drawable')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass