"""决定性验证：d27core 相同（都是 0）的两次采样，差异来自哪里。

## 逻辑
若 d27core=0 的两次画面不同 ⇒ 差异与 d27 无关 ⇒ 必须排除这些 drawable
才能测出 d27 的真实档位。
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
    try{ p=Math.round(cm.getDrawableOpacity(k)*1000); }catch(e){}
    sig.push(v*1000000+p);
  }
  return JSON.stringify({d27: i>=0? +cm.getParameterValueByIndex(i).toFixed(2):null, sig:sig});})()"""

CLICK = r"""(function(){try{window.__l2ListenerApply(2,{draw:'TouchDrag23'});return 'OK';}
catch(e){return 'ERR:'+e}})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='samestate')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    pg.ev("(function(){window.__l2RangePatchRefresh&&window.__l2RangePatchRefresh();return 1})()")
    time.sleep(1)

    snaps = {}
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
        snaps[i] = s

    # 找 d27core 相同的对
    byval = {}
    for i, s in snaps.items():
        byval.setdefault(s.get('d27'), []).append(i)
    print('d27core 分组:', {k: v for k, v in byval.items()})
    print()
    for val, idxs in byval.items():
        if len(idxs) < 2:
            continue
        a, b = idxs[0], idxs[1]
        sa, sb = snaps[a]['sig'], snaps[b]['sig']
        diff = [i for i in range(min(len(sa), len(sb))) if sa[i] != sb[i]]
        print(f'd27core={val}: 第{a}次 vs 第{b}次 → 不同 drawable {len(diff)} 个')
        if diff:
            print(f'   前20个下标: {diff[:20]}')
            # 这些差异是 idle 噪声
    # 用「所有同 d27 值对的交集」定出稳定档位签名
    print()
    print('=== 用「同 d27 值的最稳定签名」判档位 ===')
    stable = {}
    for val, idxs in byval.items():
        # 取该 d27 值下所有采样的多数投票（逐 drawable）
        n = min(len(snaps[i]['sig']) for i in idxs)
        rep = []
        for j in range(n):
            votes = [snaps[i]['sig'][j] for i in idxs]
            # 取众数
            rep.append(max(set(votes), key=votes.count))
        stable[val] = rep
    vals = sorted(stable)
    print(f'  d27 值: {vals}')
    for i in range(len(vals)):
        for j in range(i + 1, len(vals)):
            d = sum(1 for k in range(min(len(stable[vals[i]]), len(stable[vals[j]])))
                    if stable[vals[i]][k] != stable[vals[j]][k])
            print(f'  d27={vals[i]} vs {vals[j]}: 差 {d} 个')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass