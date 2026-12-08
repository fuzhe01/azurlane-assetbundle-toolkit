"""按动画帧持续扫描 TouchDrag7/8，找它们在哪个时刻出现。"""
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

# 播 idle21，持续 8 秒每 200ms 采一次，看哪些区出现过
SCAN = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  var mm=m.internalModel.motionManager;
  var wrap=document.getElementById('l2wrap');
  var r=wrap.getBoundingClientRect();
  var f=window.__L2_LOCALHITALL;
  window.__frames=[];
  var t0=performance.now(), n=0;
  try{ window.__l2play('idle21'); }catch(e){}
  function tick(){
    var seen={};
    var want=['TouchDrag6','TouchDrag7','TouchDrag8','TouchDrag9','TouchIdle23'];
    for(var iy=0;iy<=60;iy++) for(var ix=0;ix<=80;ix++){
      var cx=r.left+r.width*ix/80, cy=r.top+r.height*iy/60;
      var h=null; try{ h=f(cx,cy); }catch(e){ continue; }
      if(!h||!h.length) continue;
      for(var k=0;k<h.length;k++){
        var nm=h[k];
        if(want.indexOf(nm)>=0) seen[nm]=(seen[nm]||0)+1;
      }
    }
    window.__frames.push({ms:Math.round(performance.now()-t0),
                          group:(mm.state||{}).currentGroup, seen:seen});
    if(++n<40) setTimeout(tick,200);
    else window.__framesDone=1;
  }
  setTimeout(tick,300);
  return 'STARTED';
})()"""

READ = r"""(function(){return JSON.stringify({done:window.__framesDone||0,
  frames:(window.__frames||[])})})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='framesscan')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    print('启动:', pg.ev(SCAN))
    for _ in range(30):
        time.sleep(0.5)
        r = pg.ev(READ)
        if isinstance(r, str):
            try:
                r = json.loads(r)
            except Exception:
                continue
        if r.get('done'):
            fr = r.get('frames') or []
            print(f'\n采样 {len(fr)} 帧')
            # 汇总：每个区出现的帧范围
            agg = {}
            for f_ in fr:
                for nm, c in (f_.get('seen') or {}).items():
                    a = agg.setdefault(nm, {'first': f_['ms'], 'last': f_['ms'],
                                            'max': 0, 'frames': 0})
                    a['last'] = f_['ms']
                    a['max'] = max(a['max'], c)
                    a['frames'] += 1
            print('\n各区出现情况:')
            for nm, a in sorted(agg.items()):
                print(f"  {nm:14s} 首次 {a['first']:5d}ms  末次 {a['last']:5d}ms  "
                      f"出现 {a['frames']:2d} 帧  最大命中 {a['max']}")
            # 逐帧明细（只看有 7/8 的）
            print('\n含 TouchDrag7/8 的帧:')
            for f_ in fr:
                s = f_.get('seen') or {}
                if 'TouchDrag7' in s or 'TouchDrag8' in s:
                    print(f"  {f_['ms']:5d}ms group={f_['group']} {s}")
            break
    else:
        print('超时')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass