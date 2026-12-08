"""查 paramExec.put 是否收到 touch_drag25（比 hook core 更靠前）。

## 上一层结论
commit 里对 core 的写入 0 条 ⇒ cells 里没有 touch_drag25
⇒ 要么 put 没被调用，要么 put 被 isFinite/有效性检查丢了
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

FIND = r"""(function(){
  var wrap=document.getElementById('l2wrap');
  var r=wrap.getBoundingClientRect();
  var fall=window.__L2_LOCALHITALL;
  for(var iy=0;iy<=200;iy++) for(var ix=0;ix<=300;ix++){
    var cx=r.left+r.width*ix/300, cy=r.top+r.height*iy/200;
    var h=null; try{ h=fall(cx,cy); }catch(e){ continue; }
    if(h&&h.length&&h.indexOf('TouchDrag25')>=0)
      return JSON.stringify([Math.round(cx),Math.round(cy)]);
  }
  return '{}';})()"""

# 用 __l2ExecDump 读 commit 的 cells
DUMP = r"""(function(){
  var f=window.__l2ExecDump;
  if(typeof f!=='function') return JSON.stringify({err:'NO_DUMP'});
  var d=null;
  try{ d=f(); }catch(e){ return JSON.stringify({err:'DUMP_EXC:'+e}); }
  if(!d) return JSON.stringify({err:'NULL_DUMP'});
  var o={};
  /* cells 是 Map 还是对象 */
  /* d 本身就是 cells 对象（keys 是参数名） */
  var cells=d;
  if(cells){
    o.cellsType=(typeof cells);
    o.isMap=(cells instanceof Map);
    if(cells instanceof Map){
      o.cellsSize=cells.size;
      var arr=[];
      cells.forEach(function(v,k){ arr.push({k:String(k), v:v}); });
      o.mapSize=cells.size;
      o.has25=arr.filter(function(x){return /25/.test(x.k);});
    }else{
      o.focus={};
      ['touch_drag23','touch_drag24','touch_drag25','touch_drag16'].forEach(function(k){
        o.focus[k]=cells[k]||null;
      });
    }
  }else{
    o.raw=JSON.stringify(d).slice(0,600);
  }
  return JSON.stringify(o);})()"""

HOOK = r"""(function(){
  if(window.__pe2) return 'ALREADY';
  window.__pe2={puts:[],enabled:true};
  /* 拦 __l2TwDbg 同族：直接监控 STOGS 的 _tw */
  return 'READY';
})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='dump25')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
    pg.ev("(function(){try{window.__l2play('idle1')}catch(e){};return 1})()")
    time.sleep(2)
    pt = pg.ev(FIND)
    if isinstance(pt, str):
        try:
            pt = json.loads(pt)
        except Exception:
            pt = []
    print('坐标:', pt)

    # 点击前 dump
    print('\n=== 点击前 __l2ExecDump ===')
    print(pg.ev(DUMP)[:800])

    if isinstance(pt, list) and len(pt) == 2:
        sx, sy = pt
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': sx, 'y': sy})
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        time.sleep(0.08)
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        time.sleep(0.3)
        print('\n=== 点击后 +0.3s __l2ExecDump ===')
        print(pg.ev(DUMP)[:1200])
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass