"""页面实测：表情贴片位置是否准确（用户第 3 条）。

## 判据（像素级）
把主图与贴片都截出来，按 `slot_pct` 把贴片贴到主图对应位置，
再用**页面自己的渲染结果**截屏对比：
· 页面渲染出的贴片区域，应与「离线按 slot_pct 贴好的图」高度一致
· 若偏差 > 2px，说明 layoutPatch 计算有误差

## 更直接的做法
在页面里读 `#facePatch` 的 `getBoundingClientRect()`，
与「主图 rect + slot_pct 推算的期望 rect」对比。
这样不依赖截图，且能给出精确像素差。
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

# 挑几个有表情的皮肤测
CASES = ['ougen_8', 'feiteliekaer_3', 'yixian_2']
URL_T = 'http://127.0.0.1:8777/gallery_v2/index.html?ship={}'

MEASURE = r"""(function(){
  try{
    var stage=document.getElementById('imgStage');
    var pt=document.getElementById('facePatch');
    if(!stage||!pt||pt.style.display==='none') return JSON.stringify({err:'NO_PATCH'});
    var main=stage.querySelector('img:not(#facePatch)');
    if(!main) return JSON.stringify({err:'NO_MAIN'});
    var mr=main.getBoundingClientRect();
    var pr=pt.getBoundingClientRect();
    var sr=stage.getBoundingClientRect();
    // 主图当前 transform
    var tf=main.style.transform||'';
    var ms=/scale\(([-\d.]+)\)/.exec(tf);
    var mt=/translate\(([-\d.]+)px,\s*([-\d.]+)px\)/.exec(tf);
    var s=ms?parseFloat(ms[1]):1;
    var tx=mt?parseFloat(mt[1]):0, ty=mt?parseFloat(mt[2]):0;
    var mw=main.offsetWidth, mh=main.offsetHeight;
    return JSON.stringify({
      s:s, tx:tx, ty:ty,
      main_box:[Math.round(mr.left),Math.round(mr.top),Math.round(mr.width),Math.round(mr.height)],
      patch_box:[Math.round(pr.left),Math.round(pr.top),Math.round(pr.width),Math.round(pr.height)],
      main_off:[main.offsetLeft,main.offsetTop,mw,mh],
      stage_box:[Math.round(sr.left),Math.round(sr.top)],
      patch_style:{left:pt.style.left,top:pt.style.top,width:pt.style.width,height:pt.style.height}
    });
  }catch(e){ return JSON.stringify({err:String(e)}); }
})()"""

SETFACE = r"""(function(i){
  var bar=document.getElementById('faceBar');
  if(!bar) return 'NO_BAR';
  var b=bar.querySelector('button[data-f="'+i+'"]');
  if(!b) return 'NO_BTN';
  b.onclick ? b.onclick() : b.click();
  return 'OK';})()"""

results = []
for ck in CASES:
    pg = cdp_helper.open_page(URL_T.format(ck), win=(1400, 900), tag='face_' + ck)
    try:
        time.sleep(9)
        # 切静态立绘
        for _ in range(30):
            r = pg.ev("""(function(){
              var tl=document.getElementById('mTabs');
              if(!tl) return 'NO';
              for(var i=0;i<tl.children.length;i++){
                var c=tl.children[i];
                if(c.dataset&&c.dataset.k==='painting'&&!c.classList.contains('dis')){
                  if(c.classList.contains('on')) return 'A';
                  c.click(); return 'OK';
                }
              } return 'NO_TAB';})()""")
            if str(r).strip().strip('"') in ('OK', 'A', 'NO_TAB'):
                break
            time.sleep(0.5)
        time.sleep(3)

        # 点「表情1」
        r = pg.ev(SETFACE + '(1)')
        # 等 patch 真正显示（它要等帖片 onload）
        for _w in range(24):
            _d = pg.ev("(function(){var p=document.getElementById('facePatch');return p?p.style.display:'none';})()")
            if str(_d).strip().strip('\"') == 'block':
                break
            time.sleep(0.25)
        time.sleep(0.8)
        d = pg.ev(MEASURE)
        if isinstance(d, str):
            d = json.loads(d)
        print(f'\n=== {ck} ===')
        if d.get('err'):
            print('  ', d)
            continue
        print(f"  scale={d['s']}  tx={d['tx']}  ty={d['ty']}")
        print(f"  主图 box  : {d['main_box']}")
        print(f"  贴片 box  : {d['patch_box']}")
        print(f"  贴片 style: {d['patch_style']}")

        # 用主图 box + slot_pct 推算期望位置
        import subprocess
        slots = json.load(open(R + r'\Output\Paintings_v2\face_slots.json',
                               encoding='utf-8'))
        sl = slots.get(ck) or {}
        pct = sl.get('slot_pct')
        if pct:
            mx, my, mw, mh = d['main_box']
            exp_x = mx + mw * pct[0] / 100
            exp_y = my + mh * pct[1] / 100
            exp_w = mw * pct[2] / 100
            exp_h = mh * pct[3] / 100
            px, py, pw, ph = d['patch_box']
            print(f'  期望 box  : ({exp_x:.1f}, {exp_y:.1f}, {exp_w:.1f}, {exp_h:.1f})')
            dx, dy = px - exp_x, py - exp_y
            dw, dh = pw - exp_w, ph - exp_h
            print(f'  偏差      : dx={dx:+.2f} dy={dy:+.2f} dw={dw:+.2f} dh={dh:+.2f}')
            ok = abs(dx) <= 2 and abs(dy) <= 2 and abs(dw) <= 2 and abs(dh) <= 2
            print(f"  [{'PASS' if ok else 'FAIL'}] 偏差 ≤ 2px")
            results.append((ck, dx, dy, dw, dh, ok))
        else:
            print(f'  slot_pct 缺失（{ck}）')
            results.append((ck, None, None, None, None, False))
    finally:
        try:
            cdp_helper.release_page(pg)
        except Exception:
            pass

print()
print('=' * 66)
n_ok = sum(1 for r in results if r[5])
print(f'结论: {n_ok}/{len(results)} 通过')
for ck, dx, dy, dw, dh, ok in results:
    if dx is not None:
        print(f'  {ck:20s} dx={dx:+7.2f} dy={dy:+7.2f} dw={dw:+7.2f} dh={dh:+7.2f} '
              f'{"✅" if ok else "❌"}')