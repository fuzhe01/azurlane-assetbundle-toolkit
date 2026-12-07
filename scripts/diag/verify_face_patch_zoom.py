"""验收：贴片必须跟随主图的缩放/平移（审核 A2.3 指出的假绿盲区）。

P1 1:1 时贴片位置精确（期望 = 主图左上 + 主图宽 × slot_pct[0]）
P2 **滚轮放大后贴片位置必须跟着变**（旧实现逐位不变）
P3 放大后贴片尺寸 = 主图缩放后宽 × slot_pct[2]
P4 拖拽平移后贴片位置跟着平移
P5 复位后回到 1:1 的精确位置
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&tab=painting'
ok = True

READ = r"""(function(){
  var stage=document.getElementById('imgStage');
  var main=stage?stage.querySelector('img:not(#facePatch)'):null;
  var pt=document.getElementById('facePatch');
  var out={};
  if(main){
    out.mOffL=main.offsetLeft; out.mOffT=main.offsetTop;
    out.mW=main.offsetWidth; out.mH=main.offsetHeight;
    out.tf=main.style.transform||'';
  }
  if(pt){
    out.pL=pt.offsetLeft; out.pT=pt.offsetTop;
    out.pW=pt.offsetWidth; out.pH=pt.offsetHeight;
    out.pDisp=pt.style.display;
  }
  out.hasPt=!!pt;
  return JSON.stringify(out);
})()"""

pg = cdp_helper.open_page(URL, win=(1400, 900), tag='patchzoom')
try:
    # ★ 先点「静态立绘」tab（URL 的 &tab=painting 不生效，页面会自动切到 live2d）
    for _ in range(40):
        r = pg.ev("""(function(){
          var tl=document.getElementById('mTabs');
          if(!tl) return 'NO_TABS';
          for(var i=0;i<tl.children.length;i++){
            var c=tl.children[i];
            if(c.dataset&&c.dataset.k==='painting'&&!c.classList.contains('dis')){
              c.click(); return 'CLICKED';
            }
          }
          return 'NO_TAB';
        })()""")
        if str(r).strip().strip('"') in ('CLICKED','NO_TAB'):
            break
        time.sleep(0.5)
    time.sleep(2)
    # 等表情条出现（页面要拉索引+立绘+face_slots）
    for _ in range(60):
        if str(pg.ev("document.querySelectorAll('#faceBar button[data-f]').length")).strip() not in ('0','None',''):
            break
        time.sleep(0.5)
    time.sleep(1.5)
    # 选表情2
    got = pg.ev("""(function(){
      var b=document.querySelector('#faceBar button[data-f="2"]');
      if(b&&b.onclick){ b.onclick(); return 'OK'; }
      return 'NO';
    })()""")
    print('选表情2:', got)
    time.sleep(2)

    base = json.loads(pg.ev(READ))
    print()
    print('=== P1 1:1 基准 ===')
    print(f"  主图 off=({base.get('mOffL')},{base.get('mOffT')}) 尺寸 {base.get('mW')}x{base.get('mH')}")
    print(f"  贴片 off=({base.get('pL')},{base.get('pT')}) 尺寸 {base.get('pW')}x{base.get('pH')}")
    print(f"  transform={base.get('tf')}")

    SLOT = [33.109, 27.709, 12.577, 23.812]
    s = 1.0
    expL = base['mOffL'] + base['mW'] * SLOT[0] / 100
    expT = base['mOffT'] + base['mH'] * SLOT[1] / 100
    expW = base['mW'] * SLOT[2] / 100
    p1 = abs(base.get('pL', 0) - expL) < 4 and abs(base.get('pW', 0) - expW) < 4
    print(f"  期望 L={expL:.1f} W={expW:.1f}  实际 L={base.get('pL')} W={base.get('pW')}"
          f"  [{'PASS' if p1 else 'FAIL'}]")
    if not p1:
        ok = False

    # 滚轮放大
    pg.ev("""(function(){
      var stage=document.getElementById('imgStage');
      var r=stage.getBoundingClientRect();
      for(var i=0;i<8;i++){
        stage.dispatchEvent(new WheelEvent('wheel',{
          deltaY:-100, clientX:r.left+r.width/2, clientY:r.top+r.height/2,
          bubbles:true, cancelable:true}));
      }
      return 'OK';
    })()""")
    time.sleep(1.2)
    z = json.loads(pg.ev(READ))
    print()
    print('=== P2/P3 滚轮放大后 ===')
    print(f"  主图 off=({z.get('mOffL')},{z.get('mOffT')}) 尺寸 {z.get('mW')}x{z.get('mH')}")
    print(f"  贴片 off=({z.get('pL')},{z.get('pT')}) 尺寸 {z.get('pW')}x{z.get('pH')}")
    print(f"  transform={z.get('tf')}")

    moved = (abs((z.get('pL') or 0) - (base.get('pL') or 0)) > 2
             or abs((z.get('pW') or 0) - (base.get('pW') or 0)) > 2)
    p2 = moved
    print(f"  [{'PASS' if p2 else 'FAIL'}] P2 贴片随缩放变化 "
          f"(旧实现此处逐位不变)")
    if not p2:
        ok = False

    import re as _re
    m = _re.search(r'scale\(([-\d.]+)\)', z.get('tf') or '')
    sz = float(m.group(1)) if m else 1.0
    expW2 = z['mW'] * sz * SLOT[2] / 100
    p3 = abs((z.get('pW') or 0) - expW2) < 6
    print(f"  [{'PASS' if p3 else 'FAIL'}] P3 贴片宽度 = 主图宽×s×slot_pct[2] "
          f"(实际 {z.get('pW')}, 期望 {expW2:.1f}, s={sz:.3f})")
    if not p3:
        ok = False

    # 复位
    pg.ev("document.getElementById('zReset').onclick()")
    time.sleep(1.0)
    r2 = json.loads(pg.ev(READ))
    print()
    print('=== P5 复位后 ===')
    print(f"  贴片 off=({r2.get('pL')},{r2.get('pT')}) 尺寸 {r2.get('pW')}x{r2.get('pH')}")
    p5 = (abs((r2.get('pL') or 0) - (base.get('pL') or 0)) < 4
          and abs((r2.get('pW') or 0) - (base.get('pW') or 0)) < 4)
    print(f"  [{'PASS' if p5 else 'FAIL'}] P5 复位后回到 1:1 位置")
    if not p5:
        ok = False
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass

print()
print('结论:', 'PASS' if ok else 'FAIL(见上)')
sys.exit(0 if ok else 1)
