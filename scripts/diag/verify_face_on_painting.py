"""验收第 4 条：表情差分应用到静态立绘，而非 Live2D。

判据：
F1 index.json 的 skins[].faces 存在且 feiteliekaer_4 有 6 张
F2 静态立绘 tab 里有 #faceBar，按钮数 = faces+1（含"原图"）
F3 点「表情2」后 <img> 的 src 真的变成 face2
F4 点「原图」能回到 image 字段那条
F5 Live2D tab 里**没有** Paintingface 的 img 覆盖层（旧 overlay 已移除）
F6 __l2ExprSet 不再插 DOM，返回 mode='painting'
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

BASE = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4'
ok = True

# ---------- F1: index.json ----------
print('=== F1 index.json faces ===')
idx = json.load(open(R + r'\Output\gallery_v2\index.json', encoding='utf-8'))
faces = None
for s in idx['ships']:
    for sk in (s.get('skins') or []):
        if sk.get('key') == 'feiteliekaer_4':
            faces = sk.get('faces')
print('  feiteliekaer_4.faces =', json.dumps(faces, ensure_ascii=False)[:200])
f1 = bool(faces) and len(faces) == 6
print(f"  [{'PASS' if f1 else 'FAIL'}] 有 6 张 face")
if not f1:
    ok = False

# ---------- F2/F3/F4: 静态立绘 ----------
print()
print('=== F2-F4 静态立绘表情条 ===')
pg = cdp_helper.open_page(BASE + '&tab=painting', win=(1400, 900), tag='face_paint')
try:
    time.sleep(4)
    # 切到静态立绘
    pg.ev("""(function(){
      var t=document.getElementById('mTabs');
      for(var i=0;i<t.children.length;i++){
        if((t.children[i].textContent||'').indexOf('静态立绘')>=0){ t.children[i].click(); return 'OK'; }
      }
      return 'NO';
    })()""")
    # ⚠️ 必须等 renderView + mountImageViewer + mountFaceBar 全部跑完，
    #    并等 img 真正 load（否则探针拿到的是旧节点/旧 src）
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
    info = pg.ev("""(function(){
      var bar=document.getElementById('faceBar');
      var stage=document.getElementById('imgStage');
      var img=stage&&stage.querySelector('img');
      return JSON.stringify({
        hasBar:!!bar,
        btns: bar?Array.from(bar.querySelectorAll('button[data-f]')).map(function(b){
          return {f:b.dataset.f, t:b.textContent.trim(), on:b.classList.contains('on')};
        }):[],
        curSrc: img?img.getAttribute('src'):null
      });
    })()""")
    d = json.loads(info)
    print('  faceBar:', d.get('hasBar'), ' 按钮:', len(d.get('btns') or []))
    print('  当前图:', d.get('curSrc'))
    f2 = bool(d.get('hasBar')) and len(d.get('btns') or []) == 7
    print(f"  [{'PASS' if f2 else 'FAIL'}] 有 faceBar 且 7 个按钮（原图+6）")
    if not f2:
        ok = False

    # F3: 点表情2
    # ⚠️ 用 onclick() 而不是 click()：mountImageViewer 在 imgStage 上绑了拖拽处理器，
    #    dispatch click 会走冒泡被它拦截（实测 click() 无效、onclick() 有效）
    pg.ev("""(function(){
      var b=document.querySelector('#faceBar button[data-f="2"]');
      if(b&&b.onclick) b.onclick(); return !!b;
    })()""")
    time.sleep(1.2)
    after = pg.ev("""(function(){
      var img=document.querySelector('#imgStage img');
      var b=document.querySelector('#faceBar button[data-f="2"]');
      return JSON.stringify({src:img?img.getAttribute('src'):null,
        on:b?b.classList.contains('on'):null,
        cur:window.__l2FaceCur||null});
    })()""")
    a = json.loads(after)
    print('  点表情2后:', a.get('src'), ' 高亮:', a.get('on'))
    f3 = bool(a.get('src')) and 'face2' in str(a.get('src'))
    print(f"  [{'PASS' if f3 else 'FAIL'}] src 变成 face2")
    if not f3:
        ok = False

    # F4: 点原图
    pg.ev("""(function(){
      var b=document.querySelector('#faceBar button[data-f="0"]');
      if(b&&b.onclick) b.onclick(); return !!b;
    })()""")
    time.sleep(1.2)
    back = pg.ev("(function(){var i=document.querySelector('#imgStage img');"
                 "return i?i.getAttribute('src'):null})()")
    print('  点原图后:', back)
    f4 = bool(back) and 'face' not in str(back)
    print(f"  [{'PASS' if f4 else 'FAIL'}] 回到原图")
    if not f4:
        ok = False
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass

# ---------- F5/F6: Live2D ----------
print()
print('=== F5-F6 Live2D 不再叠脸贴片 ===')
pg = cdp_helper.open_page(BASE + '&tab=live2d', win=(1400, 900), tag='face_l2d')
try:
    ready = ("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
             "return (m&&m.internalModel)?1:0})()")
    for _ in range(70):
        if str(pg.ev(ready)).strip() in ('1', 'True'):
            break
        time.sleep(1)
    time.sleep(3)
    # 先调 __l2ExprSet，看是否插 DOM
    r = pg.ev("""(function(){
      var before=document.querySelectorAll('img[src*="Paintingface"]').length;
      var ret=null;
      try{ ret=window.__l2ExprSet?window.__l2ExprSet(2):'NO_API'; }catch(e){ ret='ERR:'+e; }
      var after=document.querySelectorAll('img[src*="Paintingface"]').length;
      return JSON.stringify({before:before, after:after, ret:ret,
        faceList:(window.__l2FaceList?window.__l2FaceList().length:null),
        hasGoto:typeof window.__l2FaceGoto});
    })()""")
    e = json.loads(r)
    print('  Paintingface img 数:', e.get('before'), '->', e.get('after'))
    print('  __l2ExprSet 返回:', json.dumps(e.get('ret'), ensure_ascii=False)[:200])
    print('  __l2FaceList 长度:', e.get('faceList'), ' __l2FaceGoto:', e.get('hasGoto'))

    f5 = (e.get('after') or 0) == 0
    print(f"  [{'PASS' if f5 else 'FAIL'}] 没有 Paintingface 覆盖层")
    if not f5:
        ok = False

    ret = e.get('ret')
    f6 = isinstance(ret, dict) and ret.get('mode') == 'painting'
    print(f"  [{'PASS' if f6 else 'FAIL'}] __l2ExprSet 返回 mode='painting'")
    if not f6:
        ok = False
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass

print()
print('结论:', 'PASS' if ok else 'FAIL')
sys.exit(0 if ok else 1)