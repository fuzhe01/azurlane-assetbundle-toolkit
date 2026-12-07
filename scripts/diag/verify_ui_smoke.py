"""交互冒烟：依次点击 Live2D 页面的功能按钮，收集 JS 运行时错误。

为什么需要（2026-12-07）：
`idName` 被 merge 吃掉后，语法能过、静态等价也能过，**只有真点开参数面板才炸**。
静态检查抓不到「跑起来才出错」的问题，所以需要一个「点了会报错吗」的探针。

判据：
- M1 点击过程中没有未捕获异常（window.onerror）
- M2 没有 console.error
- M3 各按钮点击后 DOM 仍有关键节点（面板/画布未被打崩）
- M4 页面无 __l2BootErr

跳过：`close`（会关页面）、`l2Full`/`spFull`（浏览器全屏，非功能错误）
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&tab=live2d'

# 装收集器（幂等）
INSTALL = r"""(function(){
  if(window.__smokeInstalled) return 'already';
  window.__smokeInstalled=true;
  window.__smokeErrs=[];
  window.__smokeCE=[];
  window.addEventListener('error', function(e){
    try{ window.__smokeErrs.push(String(e.message||e.error||'?')); }catch(_){}
  });
  var oce=console.error;
  console.error=function(){
    try{ window.__smokeCE.push(Array.prototype.slice.call(arguments).map(String).join(' ')); }catch(_){}
    try{ return oce.apply(console, arguments); }catch(_){}
  };
  return 'ok';
})()"""

# 依次点击（每步之间给 350ms 让 ticker/handler 跑）
CLICK = r"""(function(ids){
  var done=[], miss=[];
  for(var i=0;i<ids.length;i++){
    var el=document.getElementById(ids[i]);
    if(!el){ miss.push(ids[i]); continue; }
    try{ el.click(); done.push(ids[i]); }catch(e){ window.__smokeErrs.push(ids[i]+': '+e); }
  }
  return JSON.stringify({done:done, miss:miss});
})(%s)"""

READ = r"""(function(){try{
  return JSON.stringify({
    errs: window.__smokeErrs||[],
    ce: window.__smokeCE||[],
    boot: window.__l2BootErr||null,
    hasPanel: !!document.getElementById('l2panel'),
    hasWrap: !!document.getElementById('l2wrap'),
    hasCanvas: !!document.querySelector('#l2wrap canvas'),
    panelText: (function(){
      var p=document.getElementById('l2panel');
      return p ? (p.innerHTML||'').slice(0,120) : '';
    })()
  });
}catch(e){ return 'ERR:'+e; }})()"""

READY = ("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
         "var g=m&&m.internalModel&&(m.internalModel.motionManager.state||{}).currentGroup;"
         "return g?1:0})()")

# 只点安全的功能按钮（跳过 close / 全屏）
GROUPS = [
    ['l2PanelBtn', 'l2AreasBtn'],          # 参数面板、判定区
    ['l2Pause', 'l2Replay'],               # 暂停、重播
    ['l2Fit', 'l2ResetInter'],             # 适配、重置交互
    ['l2Look', 'l2Voice', 'l2SeqAll'],     # 视线、语音、全部序列
]

pg = cdp_helper.open_page(URL, win=(1400, 900), tag='smoke')
ok = True
try:
    for _ in range(70):
        if str(pg.ev(READY)).strip() in ('1', 'True'):
            break
        time.sleep(1)
    time.sleep(2)
    print('安装收集器:', pg.ev(INSTALL))

    for grp in GROUPS:
        if len(grp) == 1:
            r = pg.ev(CLICK % json.dumps(grp))
        else:
            r = pg.ev(CLICK % json.dumps(grp))
        print(f'  点击 {grp} -> {r}')
        time.sleep(0.4)

    time.sleep(1.2)
    r = pg.ev(READ)
    print()
    print('结果:', r[:700])
    d = json.loads(r) if r.startswith('{') else {}
    if d.get('err'):
        ok = False
        print('  [FAIL]', d['err'])
    else:
        errs = d.get('errs') or []
        ces = d.get('ce') or []
        checks = [
            ('M1 无未捕获异常', len(errs) == 0),
            ('M2 无 console.error', len(ces) == 0),
            ('M3 面板/画布仍在', d.get('hasPanel') and d.get('hasWrap') and d.get('hasCanvas')),
            ('M4 无 boot 错误', d.get('boot') is None),
        ]
        for n, good in checks:
            print(f"  [{'PASS' if good else 'FAIL'}] {n}")
            if not good:
                ok = False
        for e in errs[:8]:
            print('    异常:', e[:150])
        for e in ces[:8]:
            print('    console.error:', e[:150])
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass

print('\n结论:', 'PASS' if ok else 'FAIL')
sys.exit(0 if ok else 1)