"""页面实测：CG 模式不再叠贴片；立绘模式贴片位置正确。

## 用例
① `?ship=yixian_2`（有 cg + faces）静态立绘 tab
   - 默认（CG 模式）⇒ faceBar 隐藏、无 facePatch
   - 切「立绘原件」⇒ faceBar 出现、facePatch 显示、位置符合 slot_pct
② `?ship=ougen_8`（无 cg，有 faces）
   - 贴片应正常显示且位置正确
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
  var stage=document.getElementById('imgStage');
  if(!stage) return JSON.stringify({err:'NO_STAGE'});
  var main=stage.querySelector('img:not(#facePatch)');
  if(!main) return JSON.stringify({err:'NO_MAIN'});
  var pt=document.getElementById('facePatch');
  var bar=document.getElementById('faceBar');
  var mr=main.getBoundingClientRect();
  var pr=(pt&&pt.style.display!=='none')?pt.getBoundingClientRect():null;
  return JSON.stringify({
    mainSrc:(main.getAttribute('src')||'').split('/').slice(-2).join('/'),
    natural:[main.naturalWidth,main.naturalHeight],
    barExists:!!bar,
    barHidden: bar ? (bar.style.display==='none') : null,
    barBtns: bar ? bar.querySelectorAll('button').length : 0,
    patchShown: !!(pt && pt.style.display!=='none'),
    patchBox: pr?[Math.round(pr.left*10)/10,Math.round(pr.top*10)/10,
                   Math.round(pr.width*10)/10,Math.round(pr.height*10)/10]:null,
    mainBox:[Math.round(mr.left*10)/10,Math.round(mr.top*10)/10,
             Math.round(mr.width*10)/10,Math.round(mr.height*10)/10],
    faceErr: window.__l2FaceErr||null
  });})()"""

SWITCH_RAW = r"""(function(){
  var b=document.querySelector('.srcbar button[data-s="raw"]');
  if(!b) return 'NO_RAW_BTN';
  b.onclick ? b.onclick() : b.click();
  return 'OK';})()"""

CLICK1 = r"""(function(){
  var b=document.getElementById('faceBar');
  if(!b) return 'NO_BAR';
  var x=b.querySelector('button[data-f="1"]');
  if(!x) return 'NO_BTN';
  if(x.onclick) x.onclick();
  return 'OK';})()"""

DISP = r"""(function(){var p=document.getElementById('facePatch');return p?p.style.display:'none';})()"""


def wait_patch(pg, n=30):
    for _ in range(n):
        d = pg.ev(DISP)
        if str(d).strip().strip('"') == 'block':
            return True
        time.sleep(0.25)
    return False


def dump(tag, d):
    print(f'  [{tag}]')
    for k, v in d.items():
        print(f'      {k}: {v}')


print('=== 用例① yixian_2（有 cg + faces）===')
pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=yixian_2',
                          win=(1400, 900), tag='cghas')
try:
    time.sleep(10)
    for _ in range(30):
        r = pg.ev(CUT)
        if str(r).strip().strip('"') in ('OK', 'A', 'NO_TAB'):
            break
        time.sleep(0.5)
    time.sleep(3.5)
    d = pg.ev(PROBE)
    if isinstance(d, str):
        d = json.loads(d)
    dump('CG 模式（默认）', d)
    ok1 = (d.get('barHidden') is True) and (d.get('patchShown') is False)
    print(f"      ⇒ [{'PASS' if ok1 else 'FAIL'}] CG 模式无表情栏、无贴片")

    print('\n  --- 切「立绘原件」---')
    print('  ', pg.ev(SWITCH_RAW))
    time.sleep(3)
    d2 = pg.ev(PROBE)
    if isinstance(d2, str):
        d2 = json.loads(d2)
    dump('立绘模式', d2)
    ok2 = (d2.get('barHidden') is False) and (d2.get('barBtns', 0) > 0)
    print(f"      ⇒ [{'PASS' if ok2 else 'FAIL'}] 切回立绘后表情栏恢复"
          f"（按钮 {d2.get('barBtns')} 个）")

    print('  点表情1：', pg.ev(CLICK1))
    wait_patch(pg)
    time.sleep(0.6)
    d3 = pg.ev(PROBE)
    if isinstance(d3, str):
        d3 = json.loads(d3)
    dump('立绘模式 + 表情1', d3)
    ok3 = d3.get('patchShown') is True
    print(f"      ⇒ [{'PASS' if ok3 else 'FAIL'}] 贴片已显示")

    # 位置校验：用 slot_pct 推算期望
    slots = json.load(open(R + r'\Output\Paintings_v2\face_slots.json',
                           encoding='utf-8'))
    sl = slots.get('yixian_2')
    if sl and d3.get('mainBox') and d3.get('patchBox'):
        pct = sl['slot_pct']
        mx, my, mw, mh = d3['mainBox']
        exp = (mx + mw * pct[0] / 100, my + mh * pct[1] / 100,
               mw * pct[2] / 100, mh * pct[3] / 100)
        px, py, pw, ph = d3['patchBox']
        print(f"      期望 box: ({exp[0]:.1f}, {exp[1]:.1f}, {exp[2]:.1f}, {exp[3]:.1f})")
        print(f"      实测 box: ({px:.1f}, {py:.1f}, {pw:.1f}, {ph:.1f})")
        err = max(abs(px - exp[0]), abs(py - exp[1]), abs(pw - exp[2]), abs(ph - exp[3]))
        print(f"      最大偏差: {err:.2f}px  [{'PASS' if err <= 2 else 'FAIL'}]")
        ok4 = err <= 2
    else:
        ok4 = False
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass

print()
print('=== 用例② ougen_8（无 cg，有 faces）===')
pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=ougen_8',
                          win=(1400, 900), tag='nocg')
try:
    time.sleep(10)
    for _ in range(30):
        r = pg.ev(CUT)
        if str(r).strip().strip('"') in ('OK', 'A', 'NO_TAB'):
            break
        time.sleep(0.5)
    time.sleep(3.5)
    pg.ev(CLICK1)
    wait_patch(pg)
    time.sleep(0.6)
    d = pg.ev(PROBE)
    if isinstance(d, str):
        d = json.loads(d)
    dump('ougen_8', d)
    ok5 = d.get('patchShown') is True and d.get('barHidden') is not True
    print(f"      ⇒ [{'PASS' if ok5 else 'FAIL'}] 无 CG 时表情栏与贴片正常")
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass

print()
print('=' * 60)
allok = all([ok1, ok2, ok3, ok4, ok5])
print('总判定:', 'PASS' if allok else 'FAIL')