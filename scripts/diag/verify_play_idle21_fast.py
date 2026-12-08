"""验证 play('idle21') 是否真的切组：立即读 + 高频采样。"""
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

# 一次性：播 + 立即高频采样（页面内做，避免 CDP 往返延迟）
SAMPLE = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  if(!m) return JSON.stringify({err:'NO_MODEL'});
  var mm=m.internalModel.motionManager;
  var cm=m.internalModel.coreModel;
  var log=[];
  var t0=performance.now();
  var r=null;
  try{ r=window.__l2play('idle21'); }catch(e){ r='ERR:'+e; }
  log.push({ms:0, ret:String(r), group:(mm.state||{}).currentGroup});
  /* 用 rAF 采样 20 帧 */
  var n=0;
  function tick(){
    log.push({ms:Math.round(performance.now()-t0),
              group:(mm.state||{}).currentGroup,
              p163:(function(){try{var i=cm.getParameterIndex('Param163');
                    return i>=0?+cm.getParameterValueByIndex(i).toFixed(2):null;}catch(e){return null}})()});
    if(++n<20) requestAnimationFrame(tick);
    else window.__sampleDone=log;
  }
  requestAnimationFrame(tick);
  return 'STARTED';})()"""

READ = r"""(function(){return JSON.stringify(window.__sampleDone||'PENDING')})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='fastsample')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    print('启动采样:', pg.ev(SAMPLE))
    for _ in range(20):
        time.sleep(0.5)
        r = pg.ev(READ)
        if isinstance(r, str) and r.startswith('['):
            log = json.loads(r)
            print('\n采样结果:')
            for it in log:
                print(f"  {it.get('ms'):>5}ms  group={it.get('group')}  "
                      f"p163={it.get('p163')}  ret={it.get('ret')}")
            break
    else:
        print('采样未完成')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass