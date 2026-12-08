"""用顶点 bbox 中心直接点击 TouchDrag6/7/8（不用网格扫描）。

## 已知（diag_zone_hit_why.py 实测）
TouchDrag6/7/8 的顶点 bbox 都是 [19.6, 980.9, 33, 988.8]
⇒ 中心 = (26.3, 984.85)（画布本地坐标）
画布 2098x1366，屏幕换算：sx = canvasLeft + 26.3/2098*canvasWidth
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

# 一体化：播 idle21 → 等 300ms → 用顶点中心点击 → 采样
RUN = r"""(function(target){
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  if(!m) return 'NO_MODEL';
  var mm=m.internalModel.motionManager, cm=m.internalModel.coreModel;
  var cv=document.querySelector('#l2wrap canvas');
  if(!cv) return 'NO_CANVAS';
  var cr=cv.getBoundingClientRect(), W=cv.width, H=cv.height;
  window.__r2={log:[], target:target};
  /* 播 idle21 */
  try{ window.__l2play('idle21'); }catch(e){}
  setTimeout(function(){
    /* 取目标区顶点中心 */
    var di=-1; try{ di=cm.getDrawableIndex(target); }catch(e){}
    if(di<0){ window.__r2.err='NO_DRAW'; return; }
    var vs=cm.getDrawableVertexPositions(di);
    if(!vs||vs.length<8){ window.__r2.err='NO_VERT'; return; }
    var xs=[],ys=[];
    for(var k=0;k<vs.length;k+=2){ xs.push(vs[k]); ys.push(vs[k+1]); }
    var cx=(Math.min.apply(null,xs)+Math.max.apply(null,xs))/2;
    var cy=(Math.min.apply(null,ys)+Math.max.apply(null,ys))/2;
    var sx=cr.left+cx/W*cr.width, sy=cr.top+cy/H*cr.height;
    window.__r2.at={local:[+cx.toFixed(1),+cy.toFixed(1)], screen:[Math.round(sx),Math.round(sy)]};
    /* 用 __L2_HIT 验证这个点命中什么 */
    try{ var h=window.__L2_HIT(cx,cy);
      window.__r2.hitHere=(typeof h==='string')?h:(h&&(h.name||h.id)); }catch(e){}
    /* 真实点击 */
    var el=document.elementFromPoint(sx,sy);
    window.__r2.elem=el?(el.tagName+(el.id?'#'+el.id:'')):null;
    /* 用 CDP 外部点击不可行（页面内无 CDP），改用 PointerEvent 派发 */
    var wrap=document.getElementById('l2wrap');
    var mk=function(t,b){return new PointerEvent(t,{bubbles:true,cancelable:true,
      clientX:sx,clientY:sy,pointerId:1,pointerType:'mouse',isPrimary:true,
      button:0,buttons:b,width:1,height:1,pressure:t==='pointerdown'?0.5:0});};
    wrap.dispatchEvent(mk('pointerdown',1));
    setTimeout(function(){ wrap.dispatchEvent(mk('pointerup',0)); },60);
    /* 采样 */
    var t0=performance.now(), n=0;
    function tick(){
      var g=function(nm){try{var i=cm.getParameterIndex(nm);
        return i>=0?+cm.getParameterValueByIndex(i).toFixed(2):null;}catch(e){return null}};
      window.__r2.log.push({ms:Math.round(performance.now()-t0),
        group:(mm.state||{}).currentGroup,
        p162:g('Param162'),p163:g('Param163'),p164:g('Param164')});
      if(++n<24) requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
  }, 300);
  return 'STARTED';
})(__TARGET__)"""

READ = r"""(function(){return JSON.stringify(window.__r2||'PENDING')})()"""

for target in ('TouchDrag6',):
    pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                              win=(1400, 900), tag='vtx_' + target)
    try:
        time.sleep(12)
        for _ in range(30):
            if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
                break
            time.sleep(0.5)
        time.sleep(9)
        print(f'=== {target} ===')
        print('启动:', pg.ev(RUN.replace('__TARGET__', json.dumps(target))))
        for _ in range(25):
            time.sleep(0.4)
            r = pg.ev(READ)
            if isinstance(r, str):
                try:
                    r = json.loads(r)
                except Exception:
                    continue
            if r.get('log') and len(r['log']) >= 20:
                print('  at:', r.get('at'), ' hitHere:', r.get('hitHere'),
                      ' elem:', r.get('elem'), ' err:', r.get('err'))
                print('  采样:')
                prev = None
                for it in r['log']:
                    if it['group'] != prev:
                        print(f"    {it['ms']:>4d}ms group={it['group']} "
                              f"p163={it['p163']} p164={it['p164']}")
                        prev = it['group']
                print('  末帧:', r['log'][-1])
                break
        else:
            print('  超时')
    finally:
        try:
            cdp_helper.release_page(pg)
        except Exception:
            pass