"""审核 D2 低优先项：真人式真实点击（foreground）复核首次点击是否生效。

## 审核员观察
CDP 注入 b.click() 首次未生效、二次才切换 —— 怀疑页面首点竞态。
本脚本用 CDP Input.dispatchMouseEvent（真实鼠标事件）点击按钮。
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
if(c.dataset&&c.dataset.k==='painting'&&!c.classList.contains('dis')){
if(c.classList.contains('on'))return 'A';c.click();return 'OK';}}return 'NO_TAB';})()"""

STATE = r"""(function(){
  var m=document.querySelector('#imgStage img:not(#facePatch)');
  var a=[];document.querySelectorAll('.srcbar button[data-s]').forEach(function(b){
    var r=b.getBoundingClientRect();
    a.push({s:b.dataset.s,on:b.classList.contains('on'),
            cx:Math.round(r.left+r.width/2),cy:Math.round(r.top+r.height/2)});});
  return JSON.stringify({
    src:m.getAttribute('src').split('/').slice(-1)[0],
    tf:m.style.transform, buttons:a
  });})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=ougen_8',
                          win=(1400, 900), tag='realclick2')
try:
    time.sleep(10)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A', 'NO_TAB'):
            break
        time.sleep(0.5)
    time.sleep(4)
    s0 = pg.ev(STATE)
    if isinstance(s0, str):
        s0 = json.loads(s0)
    print('初始:', s0['src'], s0['tf'])
    print('按钮:', [(b['s'], b['on'], b['cx'], b['cy']) for b in s0['buttons']])

    nb = next((b for b in s0['buttons'] if b['s'] == 'n'), None)
    if not nb:
        print('FAIL: 无 n 按钮')
    else:
        cx, cy = nb['cx'], nb['cy']
        print(f'\n真实鼠标点击「无背景版」@ ({cx},{cy})')
        pg.cmd('Input.dispatchMouseEvent',
               {'type': 'mouseMoved', 'x': cx, 'y': cy})
        pg.cmd('Input.dispatchMouseEvent',
               {'type': 'mousePressed', 'x': cx, 'y': cy,
                'button': 'left', 'clickCount': 1})
        pg.cmd('Input.dispatchMouseEvent',
               {'type': 'mouseReleased', 'x': cx, 'y': cy,
                'button': 'left', 'clickCount': 1})
        time.sleep(4)
        s1 = pg.ev(STATE)
        if isinstance(s1, str):
            s1 = json.loads(s1)
        print('首次真实点击后:', s1['src'], s1['tf'])
        ok = s1['src'] == 'ougen_8_n.png'
        print(('PASS' if ok else 'FAIL') + ': 真人首次点击生效')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass