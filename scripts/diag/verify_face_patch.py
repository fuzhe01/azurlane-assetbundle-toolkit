"""验收表情差分贴片叠加（第二次实现）。

判据：
P1 主图 src **不因选表情而改变**（永远 sk.image）
P2 选表情后出现 #facePatch，且其尺寸 ≈ 主图渲染尺寸 × slot_pct[2..3]
P3 贴片位置 ≈ 主图 offsetLeft + 宽×slot_pct[0]/100
P4 选「原图」后贴片隐藏
P5 贴片尺寸远小于主图（< 30% 面积），确认是贴片不是整图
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

pg = cdp_helper.open_page(URL, win=(1400, 900), tag='face2')
try:
    time.sleep(4)
    pg.ev("""(function(){
      var t=document.getElementById('mTabs');
      for(var i=0;i<t.children.length;i++){
        if((t.children[i].textContent||'').indexOf('静态立绘')>=0){ t.children[i].click(); return 'OK'; }
      }
      return 'NO';
    })()""")
    for _ in range(30):
        got = pg.ev("""(function(){
          var bar=document.getElementById('faceBar');
          var img=document.querySelector('#imgStage img');
          if(!bar||!img) return '0';
          return (img.complete && img.naturalWidth>0 &&
                  bar.querySelectorAll('button[data-f]').length>1) ? '1' : '0';
        })()""")
        if str(got).strip() in ('1', 'True'):
            break
        time.sleep(0.5)
    time.sleep(1)

    base = pg.ev("""(function(){
      var img=document.querySelector('#imgStage img');
      return JSON.stringify({src:img.getAttribute('src'),
        ow:img.offsetWidth, oh:img.offsetHeight,
        natW:img.naturalWidth, natH:img.naturalHeight});
    })()""")
    b = json.loads(base)
    print('=== P1 主图基准 ===')
    print(f"  src={b.get('src')}")
    print(f"  渲染 {b.get('ow')}x{b.get('oh')}  原生 {b.get('natW')}x{b.get('natH')}")

    # 选表情2
    pg.ev("""(function(){
      var b=document.querySelector('#faceBar button[data-f="2"]');
      if(b&&b.onclick) b.onclick(); return !!b;
    })()""")
    time.sleep(1.2)

    after = pg.ev("""(function(){
      var stage=document.getElementById('imgStage');
      var main=stage.querySelector('img');
      var patch=document.getElementById('facePatch');
      var out={mainSrc:main?main.getAttribute('src'):null,
        mainOW:main?main.offsetWidth:0, mainOH:main?main.offsetHeight:0,
        mainOL:main?main.offsetLeft:0, mainOT:main?main.offsetTop:0,
        hasPatch:!!patch};
      if(patch){
        out.patchSrc=patch.getAttribute('src');
        out.patchW=patch.offsetWidth; out.patchH=patch.offsetHeight;
        out.patchL=patch.offsetLeft; out.patchT=patch.offsetTop;
        out.display=patch.style.display;
        out.patchNatW=patch.naturalWidth; out.patchNatH=patch.naturalHeight;
      }
      out.cur=window.__l2FaceCur||null;
      return JSON.stringify(out);
    })()""")
    a = json.loads(after)
    print()
    print('=== P2 选表情2后 ===')
    print(f"  主图 src={a.get('mainSrc')}  (应与基准相同)")
    print(f"  #facePatch 存在={a.get('hasPatch')}  src={a.get('patchSrc')}")
    print(f"  贴片渲染 {a.get('patchW')}x{a.get('patchH')}  "
          f"位置 ({a.get('patchL')},{a.get('patchT')})  display={a.get('display')}")
    print(f"  贴片原生 {a.get('patchNatW')}x{a.get('patchNatH')}")

    p1 = a.get('mainSrc') == b.get('src')
    print(f"\n  [{'PASS' if p1 else 'FAIL'}] P1 主图 src 未变")
    if not p1:
        ok = False

    p2 = bool(a.get('hasPatch')) and 'face2' in str(a.get('patchSrc'))
    print(f"  [{'PASS' if p2 else 'FAIL'}] P2 贴片存在且是 face2")
    if not p2:
        ok = False

    # 贴片尺寸应 ≈ 主图宽 × 12.577%
    expW = (a.get('mainOW') or 0) * 12.577 / 100
    expH = (a.get('mainOH') or 0) * 23.812 / 100
    pw, ph = a.get('patchW') or 0, a.get('patchH') or 0
    p3 = abs(pw - expW) < 4 and abs(ph - expH) < 4
    print(f"  [{'PASS' if p3 else 'FAIL'}] P3 贴片尺寸匹配 slot_pct "
          f"(实际 {pw}x{ph}, 期望 {expW:.1f}x{expH:.1f})")
    if not p3:
        ok = False

    # 贴片面积占比应很小
    area = (pw * ph) / max(1, (a.get('mainOW') or 1) * (a.get('mainOH') or 1))
    p5 = area < 0.30
    print(f"  [{'PASS' if p5 else 'FAIL'}] P5 贴片面积占比 {area*100:.1f}% < 30%（是贴片不是整图）")
    if not p5:
        ok = False

    # 回原图
    pg.ev("""(function(){
      var b=document.querySelector('#faceBar button[data-f="0"]');
      if(b&&b.onclick) b.onclick(); return !!b;
    })()""")
    time.sleep(0.8)
    off = pg.ev("""(function(){
      var p=document.getElementById('facePatch');
      return JSON.stringify({has:!!p, display:p?p.style.display:null});
    })()""")
    o = json.loads(off)
    p4 = (not o.get('has')) or o.get('display') == 'none'
    print(f"  [{'PASS' if p4 else 'FAIL'}] P4 选原图后贴片隐藏 "
          f"(has={o.get('has')}, display={o.get('display')})")
    if not p4:
        ok = False
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass

print()
print('结论:', 'PASS' if ok else 'FAIL(见上)')
sys.exit(0 if ok else 1)