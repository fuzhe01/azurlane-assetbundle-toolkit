"""第5条 - 15：电视画面是不是独立 drawable？靠 opacity/attachment 切换？

## 判据
1. 找出「电视/屏幕」相关的 drawable（按 drawable 的 id/index）
2. 冻结后逐个扫 p=0..3，看这些 drawable 的 **opacity** 是否变
   （前面只看了 vis 布尔，opacity 渐变是另一条路）
3. 也扫 Param68（电视雪花）/ Param200（电视闪光）看它们的 opacity 影响面
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4'
READY = ("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
         "return (m&&m.internalModel&&m.internalModel.coreModel)?1:0})()")

FREEZE = r"""(function(){
  try{
    var im=window.__l2ModelRef().internalModel;
    try{ im.motionManager.stopAllMotions(); }catch(e){}
    try{ if(im.eyeBlink) im.eyeBlink=false; }catch(e){}
    try{ if(im.breath) im.breath=false; }catch(e){}
    try{ if(im.physics) im.physics=false; }catch(e){}
    try{ im.motionManager.update=function(){}; }catch(e){}
    return 'FROZEN';
  }catch(e){ return 'ERR:'+e; }
})()"""

# 全量 opacity 指纹 + 变化最大的 drawable
# ⚠️⚠️ 必须带结尾的 `()`（IIFE 立即调用）——2026-12-08 审核抓到的 bug：
#   上一版写 `})"""` 少了 `()`，CDP `Runtime.evaluate` 把**未调用的函数表达式**
#   序列化成 `{}`（len=0）⇒ `range(len(s))` = range(0) ⇒ 循环体一次不执行
#   ⇒ 「opacity 变化 0 个」是**恒等式**，与参数无关，100% 假阴性。
OPACITY_SNAP = r"""(function(){
  var c=window.__l2ModelRef().internalModel.coreModel;
  var n=c.getDrawableCount(); var out=[];
  for(var d=0;d<n;d++){
    try{ out.push(+c.getDrawableOpacity(d).toFixed(4)); }catch(e){ out.push(null); }
  }
  return JSON.stringify(out);
})()"""

SETP = r"""(function(v){
  try{
    var c=window.__l2ModelRef().internalModel.coreModel;
    var i=c.getParameterIndex('touch_drag27');
    if(i<0) return 'NO';
    c.setParameterValueByIndex(i, v); c.update();
    return +c.getParameterValueByIndex(i).toFixed(3);
  }catch(e){ return 'ERR:'+e; }
})"""

SETX = r"""(function(pid,v){
  try{
    var c=window.__l2ModelRef().internalModel.coreModel;
    var i=c.getParameterIndex(pid);
    if(i<0) return 'NO';
    c.setParameterValueByIndex(i, v); c.update();
    return +c.getParameterValueByIndex(i).toFixed(3);
  }catch(e){ return 'ERR:'+e; }
})"""

pg = cdp_helper.open_page(URL, win=(1400, 900), tag='tvcpart')
try:
    time.sleep(9)
    for _ in range(40):
        r = pg.ev("""(function(){
          var tl=document.getElementById('mTabs');
          if(!tl) return 'NO';
          for(var i=0;i<tl.children.length;i++){
            var c=tl.children[i];
            if(c.dataset&&c.dataset.k==='live2d'&&!c.classList.contains('dis')){
              if(c.classList.contains('on')) return 'ALREADY';
              c.click(); return 'OK';
            }
          } return 'NO_TAB';})()""")
        if str(r).strip().strip('"') in ('OK', 'ALREADY', 'NO_TAB'):
            break
        time.sleep(0.5)
    for _ in range(90):
        if str(pg.ev(READY)).strip() in ('1', 'True'):
            break
        time.sleep(1)
    time.sleep(4)
    print('冻结:', pg.ev(FREEZE))
    time.sleep(1.5)

    # 拿 drawable 名字（部分模型有 _drawableIds）
    names = pg.ev("""(function(){
      var c=window.__l2ModelRef().internalModel.coreModel;
      var out=[];
      var ids=c._drawableIds;
      for(var d=0;d<c.getDrawableCount();d++){
        var nm='';
        try{ nm = ids&&ids[d]?(ids[d].getString?ids[d].getString():String(ids[d])):String(d); }catch(e){}
        out.push(nm);
      }
      return JSON.stringify(out);
    })()""")
    drawables = json.loads(names) if str(names).startswith('[') else []
    print(f'drawable 数: {len(drawables)}')
    # 找含电视相关的
    hit = [(i, n) for i, n in enumerate(drawables)
           if any(w in str(n) for w in ('TV', 'tv', 'Screen', 'screen', 'Channel', 'channel'))]
    print(f'名字含 TV/Screen/Channel 的 drawable: {len(hit)}')
    for i, n in hit[:10]:
        print(f'  [{i}] {n}')

    print()
    print('=== A. 基线（冻结后 3 次 opacity 采样）===')
    bases = [pg.ev(OPACITY_SNAP) for _ in range(3)]
    noise = []
    for i in range(len(bases[0])):
        vals = [b[i] for b in bases if b[i] is not None]
        noise.append(max(vals) - min(vals) if vals else 0)
    print(f'  有噪声的 drawable: {sum(1 for x in noise if x > 1e-4)}')
    base = bases[0]

    print()
    print('=== B. 扫 p=0→1→2→3→0，看 opacity 变化 ===')
    for v in (0, 1, 2, 3, 0):
        pg.ev(SETP + f'({v})')
        time.sleep(0.3)
        s = pg.ev(OPACITY_SNAP)
        diff = [(i, base[i], s[i]) for i in range(len(s))
                if base[i] is not None and s[i] is not None
                and abs(s[i] - base[i]) > 1e-3 and noise[i] < 1e-4]
        print(f'  p={v}: opacity 变化 {len(diff)} 个'
              + (f'  样例 {diff[:5]}' if diff else ''))

    print()
    print('=== C. 对照：Param68 电视雪花 / Param200 电视闪光 的 opacity 影响 ===')
    for pid, vals in (('Param68', (0, 30)), ('Param200', (0, 1))):
        pg.ev(SETX + f'("{pid}",0)')
        time.sleep(0.25)
        a = pg.ev(OPACITY_SNAP)
        pg.ev(SETX + f'("{pid}",{vals[1]})')
        time.sleep(0.25)
        b = pg.ev(OPACITY_SNAP)
        d2 = [(i, a[i], b[i]) for i in range(len(b))
              if a[i] is not None and b[i] is not None and abs(a[i] - b[i]) > 1e-3]
        print(f'  {pid} 0→{vals[1]}: opacity 变化 {len(d2)} 个'
              + (f'  前 5: {d2[:5]}' if d2 else ''))
        pg.ev(SETX + f'("{pid}",0)')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
