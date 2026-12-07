"""第5条 - 12【关键重做】：p 是否驱动电视参数？带**可逆性检验**。

## 为什么必须重做
上一版把 `Param15`（官方名「嘴巴切换」）当画面开关 ⇒ 论据无效。

## 本版判据（审核给的方法）
1. 冻结动作/眨眼/呼吸/物理，消除时间漂移
2. 基线采样 4 次，量化噪声
3. 扫 p = 0→1→2→3→0，逐次读**全部 24 个电视参数**
4. **可逆性检验**：回到 p=0 必须与基线一致；否则差异是漂移不是驱动
5. 同时检验「p 自身是否被 clamp」（这是可验证的）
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

TV = ["Param101", "Param105", "Param20", "Param200", "Param204", "Param226",
      "Param39", "Param50", "Param51", "Param53", "Param54", "Param55",
      "Param56", "Param58", "Param59", "Param61", "Param68", "Param74",
      "Param76", "Param96", "touch_drag23", "touch_drag24",
      "touch_drag26", "touch_drag27"]

FREEZE = r"""(function(){
  try{
    var m=window.__l2ModelRef();
    var im=m.internalModel;
    // 停动作
    try{ im.motionManager.stopAllMotions(); }catch(e){}
    // 停自动眨眼/呼吸（若有）
    try{ if(im.eyeBlink) im.eyeBlink=false; }catch(e){}
    try{ if(im.breath) im.breath=false; }catch(e){}
    try{ if(im.physics) im.physics=false; }catch(e){}
    try{ im.motionManager.update=function(){}; }catch(e){}
    try{ im.update=function(){}; }catch(e){}
    return 'FROZEN';
  }catch(e){ return 'ERR:'+e; }
})()"""

SNAP = ("(function(){var c=window.__l2ModelRef().internalModel.coreModel;"
        "var out={};var names=%s;"
        "for(var i=0;i<names.length;i++){var idx=c.getParameterIndex(names[i]);"
        "if(idx>=0)out[names[i]]=+c.getParameterValueByIndex(idx).toFixed(3);}"
        "return JSON.stringify(out);})()") % json.dumps(TV)

SETP = r"""(function(v){
  try{
    var c=window.__l2ModelRef().internalModel.coreModel;
    var i=c.getParameterIndex('touch_drag27');
    if(i<0) return 'NO';
    c.setParameterValueByIndex(i, v);
    c.update();
    return +c.getParameterValueByIndex(i).toFixed(3);
  }catch(e){ return 'ERR:'+e; }
})"""

ok = True
pg = cdp_helper.open_page(URL, win=(1400, 900), tag='tvparam')
try:
    time.sleep(9)
    # 切 live2d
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
          } return 'NO_TAB';
        })()""")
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

    # 基线 4 次
    print()
    print('=== 基线（冻结后采样 4 次，量化噪声）===')
    bases = []
    for i in range(4):
        pg.ev(SETP + '(0)')
        time.sleep(0.3)
        s = json.loads(pg.ev(SNAP))
        bases.append(s)
    noise = {}
    for k in TV:
        vals = [b.get(k) for b in bases if k in b]
        noise[k] = max(vals) - min(vals) if vals else None
    nz = {k: v for k, v in noise.items() if v}
    print(f'  有噪声的参数（4 次采样不一致）: {len(nz)}')
    for k, v in sorted(nz.items()):
        print(f'    {k:14s} 波动 {v}')
    base = bases[0]
    print(f'  基线快照: {json.dumps(base, ensure_ascii=False)}')

    # 扫 p
    print()
    print('=== 扫 p = 0→1→2→3→0，逐次读电视参数 ===')
    snaps = []
    for v in (0, 1, 2, 3, 0):
        got = pg.ev(SETP + f'({v})')
        time.sleep(0.4)
        s = json.loads(pg.ev(SNAP))
        snaps.append((v, got, s))
        changed = {k: s.get(k) for k in TV
                   if base.get(k) is not None and s.get(k) != base.get(k)
                   and (noise.get(k) or 0) == 0}
        print(f'  p={v} (读回 {got})  与基线不同的电视参数: '
              f'{json.dumps(changed, ensure_ascii=False) if changed else "无"}')

    # 可逆性
    print()
    print('=== 可逆性检验（回到 p=0 是否恢复基线）===')
    first0 = snaps[0][2]
    last0 = snaps[-1][2]
    diff = {k: (first0.get(k), last0.get(k)) for k in TV
            if first0.get(k) != last0.get(k)}
    print(f'  首次 p=0 vs 末次 p=0 不同的参数: {len(diff)}')
    for k, v in diff.items():
        print(f'    {k:14s} {v[0]} → {v[1]}   (基线噪声 {noise.get(k)})')
    reversible = len(diff) == 0
    print(f"  [{'PASS' if reversible else 'FAIL'}] 可逆性")

    print()
    print('=== 结论 ===')
    any_driven = False
    for v, got, s in snaps:
        for k in TV:
            if k in ('touch_drag27',):
                continue
            if base.get(k) is not None and s.get(k) != base.get(k) and (noise.get(k) or 0) == 0:
                any_driven = True
    if not any_driven and reversible:
        print('  ✅ p 不驱动任何电视参数，且状态可逆 ⇒ 差异是漂移不是驱动')
    elif not reversible:
        print('  ⚠️ 不可逆 ⇒ 采样受时间漂移污染，本次差异不可作为"驱动"证据')
    else:
        print('  ⚠️ 有电视参数随 p 变化，需逐个核实')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
