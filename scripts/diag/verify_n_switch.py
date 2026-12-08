"""页面实测：无背景版切换后人物不跳位（用户第 1 条）。

## 判据
比较原图态 / 无背景态下，主图上**肤色块中心**的屏幕坐标。
若 SIFT 补偿正确，两者差 < 25px（人物不跳位）。
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

CUT = r"""(function(){var tl=document.getElementById('mTabs');if(!tl)return 'NO';
for(var i=0;i<tl.children.length;i++){var c=tl.children[i];
if(c.dataset&&c.dataset.k==='painting'&&!c.classList.contains('dis')){
if(c.classList.contains('on'))return 'A';c.click();return 'OK';}}return 'NO_TAB';})()"""

PROBE = r"""(function(){
  var m=document.querySelector('#imgStage img:not(#facePatch)');
  if(!m) return JSON.stringify({err:'NO_IMG'});
  var r=m.getBoundingClientRect();
  return JSON.stringify({
    src:(m.getAttribute('src')||'').split('/').slice(-2).join('/'),
    natural:[m.naturalWidth,m.naturalHeight],
    box:[Math.round(r.left*10)/10,Math.round(r.top*10)/10,
         Math.round(r.width*10)/10,Math.round(r.height*10)/10],
    tf:m.style.transform
  });})()"""

# sel 用字符串替换注入，避免函数拼接错误
SWITCH_TPL = r"""(function(){
  var sel=__SEL__;
  var b=document.querySelector('.srcbar button[data-s="'+sel+'"]');
  if(!b) return 'NO_BTN:'+sel;
  b.onclick ? b.onclick() : b.click();
  return 'OK';})()"""

FACE_CENTER = r"""(function(){
  var m=document.querySelector('#imgStage img:not(#facePatch)');
  if(!m||!m.naturalWidth) return JSON.stringify({err:'NO_IMG'});
  var c=document.createElement('canvas'); c.width=200; c.height=200;
  var x=c.getContext('2d'); x.drawImage(m,0,0,200,200);
  var d=x.getImageData(0,0,200,200).data;
  var sx=0,sy=0,n=0;
  for(var y=0;y<200;y+=2) for(var xx=0;xx<200;xx+=2){
    var i=(y*200+xx)*4, r=d[i],g=d[i+1],b=d[i+2],a=d[i+3];
    if(a>200 && r>95 && g>40 && b>20 && r>g+15 && r>b+15){
      sx+=xx; sy+=y; n++;
    }
  }
  if(n<50) return JSON.stringify({err:'NO_SKIN',n:n});
  var fx=sx/n/200, fy=sy/n/200;
  var r=m.getBoundingClientRect();
  return JSON.stringify({fx:fx,fy:fy,
    screen:[Math.round((r.left+fx*r.width)*10)/10,
            Math.round((r.top+fy*r.height)*10)/10], n:n});})()"""


def j(pg, expr):
    r = pg.ev(expr)
    if isinstance(r, str):
        try:
            return json.loads(r)
        except Exception:
            return {'raw': r}
    return r


for ship in ('ougen_8', 'yixian_2', 'feiteliekaer_3'):
    pg = cdp_helper.open_page(
        f'http://127.0.0.1:8777/gallery_v2/index.html?ship={ship}',
        win=(1400, 900), tag='nsw2_' + ship)
    try:
        time.sleep(10)
        for _ in range(30):
            r = pg.ev(CUT)
            if str(r).strip().strip('"') in ('OK', 'A', 'NO_TAB'):
                break
            time.sleep(0.5)
        time.sleep(4)
        d0 = j(pg, PROBE)
        f0 = j(pg, FACE_CENTER)
        print(f'\n=== {ship} ===')
        print(f'  [原图] src={d0.get("src")} box={d0.get("box")}')
        print(f'      肤色中心={f0}')

        # 切无背景版
        sw = SWITCH_TPL.replace('__SEL__', '"n"')
        r = pg.ev(sw)
        time.sleep(3)
        d1 = j(pg, PROBE)
        f1 = j(pg, FACE_CENTER)
        print(f'  [无背景] 切换={r} src={d1.get("src")} box={d1.get("box")}')
        print(f'      肤色中心={f1}')

        if f0.get('screen') and f1.get('screen'):
            dx = f1['screen'][0] - f0['screen'][0]
            dy = f1['screen'][1] - f0['screen'][1]
            print(f'  ⇒ 人物屏幕位移: dx={dx:+.1f} dy={dy:+.1f} px')
            ok = abs(dx) < 25 and abs(dy) < 25
            print(f"  [{'PASS' if ok else 'FAIL'}] 人物不跳位（<25px）")
        else:
            print('  肤色检测失败，无法量化')
    finally:
        try:
            cdp_helper.release_page(pg)
        except Exception:
            pass