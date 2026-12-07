"""严格版：p 扫描，每次写 p 前先把所有电视参数恢复基线，确保状态干净。

## 上一版的问题
`verify_vis_no_hash.py` 里 p 扫描时，基线取自「Param68/200 测试之后」，
那时 [89]/[930] 已被改过（Param200 测试恢复 0 但 vis 没回来）
⇒ p=0/1/2/3 每次都变同样的 5 个 ⇒ 是**残留漂移**，不是 p 驱动。

## 本版判据
1. 重新建基线（所有电视参数显式归位）
2. 每次写 p 之前：把 24 个电视参数全部恢复基线值
3. 若 p=0 与 p=1/2/3 的 vis 完全相同 ⇒ p 零驱动（结论成立）
4. 若 p 值之间有差异 ⇒ 需要进一步分辨是不是状态残留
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

TV = ["Param20", "Param39", "Param50", "Param51", "Param53", "Param54",
      "Param55", "Param56", "Param58", "Param59", "Param61", "Param68",
      "Param74", "Param76", "Param105", "Param200", "Param204", "Param226"]

FREEZE = r"""(function(){
  var im=window.__l2ModelRef().internalModel;
  try{ im.motionManager.stopAllMotions(); }catch(e){}
  try{ if(im.eyeBlink) im.eyeBlink=false; }catch(e){}
  try{ if(im.breath) im.breath=false; }catch(e){}
  try{ if(im.physics) im.physics=false; }catch(e){}
  try{ im.motionManager.update=function(){}; }catch(e){}
  return 'FROZEN';})()"""

# 一次调用：先把电视参数恢复基线，再写 p，再读完整 vis
RUN = """(function(pv, baseJson){
  try{
    var c=window.__l2ModelRef().internalModel.coreModel;
    var base=JSON.parse(baseJson);
    // 恢复电视参数
    for(var k in base.tv){
      var i=c.getParameterIndex(k);
      if(i>=0) c.setParameterValueByIndex(i, base.tv[k]);
    }
    // 写 p
    var ip=c.getParameterIndex('touch_drag27');
    if(ip>=0) c.setParameterValueByIndex(ip, pv);
    c.update();
    // 读完整 vis
    var n=c.getDrawableCount(); var ids=c._drawableIds; var out=[];
    for(var d=0;d<n;d++){
      var v=false; try{ v=c.getDrawableDynamicFlagIsVisible(d); }catch(e){}
      var nm=''; try{ nm=ids&&ids[d]?(ids[d].getString?ids[d].getString():String(ids[d])):String(d); }catch(e){}
      out.push([d, v?1:0, nm]);
    }
    return JSON.stringify({p:+c.getParameterValueByIndex(ip).toFixed(2), vis:out});
  }catch(e){ return JSON.stringify({err:String(e)}); }
})"""

SNAP_TV = ("(function(){var c=window.__l2ModelRef().internalModel.coreModel;"
           "var o={};var ns=%s;"
           "for(var i=0;i<ns.length;i++){var ix=c.getParameterIndex(ns[i]);"
           "if(ix>=0)o[ns[i]]=+c.getParameterValueByIndex(ix).toFixed(4);}"
           "return JSON.stringify(o);})()") % json.dumps(TV)

pg = cdp_helper.open_page(URL, win=(1400, 900), tag='strict')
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
    time.sleep(2)

    tv0 = pg.ev(SNAP_TV)
    if isinstance(tv0, str):
        tv0 = json.loads(tv0)
    base = json.dumps({'tv': tv0}, ensure_ascii=False)
    print(f'电视参数基线: {json.dumps(tv0, ensure_ascii=False)}')

    print()
    print('=== 严格版 p 扫描（每次先恢复电视参数基线）===')
    results = {}
    for v in (0, 1, 2, 3, 0, 1, 2, 3):
        r = pg.ev(RUN + f'({v},{json.dumps(base)})')
        if isinstance(r, str):
            r = json.loads(r)
        if r.get('err'):
            print(f'  p={v}: {r["err"]}')
            continue
        results.setdefault(r['p'], []).append(r['vis'])
        print(f'  p={r["p"]}: vis 快照已取')

    # 同 p 值多次采样是否一致
    print()
    print('=== 同 p 值多次采样的稳定性（判状态是否干净）===')
    stable = True
    for p, snaps in sorted(results.items()):
        if len(snaps) < 2:
            continue
        first = snaps[0]
        same = all(s == first for s in snaps[1:])
        print(f'  p={p}: {len(snaps)} 次采样 {"完全一致 ✅" if same else "不一致 ❌"}')
        if not same:
            stable = False

    print()
    print('=== 不同 p 值之间的 vis 差异 ===')
    if results:
        ref_p = sorted(results)[0]
        ref = results[ref_p][0]
        for p in sorted(results):
            s = results[p][0]
            diff = [(s[i][0], s[i][2], ref[i][1], s[i][1])
                    for i in range(min(len(ref), len(s))) if ref[i][1] != s[i][1]]
            print(f'  p={p} vs p={ref_p}: 差异 {len(diff)} 个'
                  + (f'  {[(d[0], d[1]) for d in diff[:6]]}' if diff else ''))

    print()
    if stable and len(results) > 1:
        ref_p = sorted(results)[0]
        allsame = all(results[p][0] == results[ref_p][0] for p in results)
        print(f'结论: 同 p 稳定={stable}, 跨 p 全同={allsame}')
        if allsame:
            print('  ✅ p 完全不驱动任何 drawable 的 vis（严格版确认）')
        else:
            print('  ⚠️ 跨 p 有差异，需进一步分辨')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
