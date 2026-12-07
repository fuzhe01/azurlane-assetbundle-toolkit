"""验证画廊运行时对两个量的处理：D3 行表完整 / D4 触发后各自怎么变。"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&tab=live2d'
READY = ("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
         "var g=m&&m.internalModel&&(m.internalModel.motionManager.state||{}).currentGroup;"
         "return (g&&typeof window.__l2Rows==='function')?1:0})()")

D3 = r"""(function(){
  try{
    var rows=window.__l2Rows()||[];
    var out={n:rows.length};
    [40314396,40314397].forEach(function(id){
      var hit=null;
      for(var i=0;i<rows.length;i++){
        if(String(rows[i].id)===String(id)){ hit=rows[i]; break; }
      }
      out['r'+id]= hit?{param:hit.param, range:hit.range,
        listener:hit.listener, kind:hit.kind,
        drag_direct:hit.drag_direct}:null;
    });
    return JSON.stringify(out);
  }catch(e){ return 'ERR:'+e; }
})()"""

READ_BOTH = r"""(function(){
  try{
    var m=window.__l2ModelRef&&window.__l2ModelRef();
    var core=m.internalModel.coreModel;
    var i26=core.getParameterIndex('touch_drag26');
    var i27=core.getParameterIndex('touch_drag27');
    return JSON.stringify({
      v26: i26>=0?+core.getParameterValueByIndex(i26).toFixed(2):null,
      v27: i27>=0?+core.getParameterValueByIndex(i27).toFixed(2):null,
      max26: i26>=0?+core.getParameterMaximumValue(i26).toFixed(1):null,
      max27: i27>=0?+core.getParameterMaximumValue(i27).toFixed(1):null,
      min27: i27>=0?+core.getParameterMinimumValue(i27).toFixed(1):null
    });
  }catch(e){ return 'ERR:'+e; }
})()"""

RESET = r"""(function(){
  try{
    var m=window.__l2ModelRef&&window.__l2ModelRef();
    var core=m.internalModel.coreModel;
    ['touch_drag26','touch_drag27'].forEach(function(n){
      var i=core.getParameterIndex(n);
      if(i>=0) core.setParameterValueByIndex(i,0);
    });
    core.update();
    return 'OK';
  }catch(e){ return 'ERR:'+e; }
})()"""

FIRE = r"""(function(name){
  try{
    if(typeof window.__l2ListenerApply!=='function') return 'NO_API';
    var n=window.__l2ListenerApply(2, {draw:name, actionName:null, idle:null});
    return JSON.stringify({ret:n});
  }catch(e){ return 'ERR:'+e; }
})"""

pg = cdp_helper.open_page(URL, win=(1400, 900), tag='twoq')
ok = True
try:
    for _ in range(80):
        if str(pg.ev(READY)).strip() in ('1', 'True'):
            break
        time.sleep(1)
    time.sleep(3)

    r = pg.ev(D3)
    print('=== D3 行表 ===')
    d = json.loads(r)
    print(f'  行数 {d.get("n")}')
    for k in ('r40314396', 'r40314397'):
        v = d.get(k)
        print(f'  {k}: {json.dumps(v, ensure_ascii=False)[:220] if v else "缺失"}')
    d3 = bool(d.get('r40314396')) and bool(d.get('r40314397'))
    print(f"  [{'PASS' if d3 else 'FAIL'}] 两行都在行表里")
    if not d3:
        ok = False

    print()
    print('=== D4 触发实验 ===')
    print('  初值:', pg.ev(READ_BOTH))
    print(' ', pg.ev(RESET))
    print('  复位后:', pg.ev(READ_BOTH))

    # 点 TouchDrag23（按真源：26+1、27+1）
    print()
    print('  点 TouchDrag23:', pg.ev(FIRE + '("TouchDrag23")'))
    time.sleep(1.0)
    a23 = json.loads(pg.ev(READ_BOTH))
    print('    ->', a23)

    # 复位后点 TouchDrag24（按真源：26+1、27-1）
    print()
    print(' ', pg.ev(RESET))
    time.sleep(0.4)
    print('  点 TouchDrag24:', pg.ev(FIRE + '("TouchDrag24")'))
    time.sleep(1.0)
    a24 = json.loads(pg.ev(READ_BOTH))
    print('    ->', a24)

    # 判据
    print()
    d4a = (a23.get('v26') or 0) >= 1
    print(f"  [{'PASS' if d4a else 'FAIL'}] 点23后 touch_drag26 +1 "
          f"(实得 {a23.get('v26')})")
    if not d4a:
        ok = False
    d4b = (a23.get('v27') or 0) >= 1
    print(f"  [{'PASS' if d4b else 'FAIL'}] 点23后 touch_drag27 +1 "
          f"(实得 {a23.get('v27')})")
    if not d4b:
        ok = False
    # 点24：26 应该 +1，27 应该 -1（但 27 已在 0 ⇒ 被钳在 0）
    d4c = (a24.get('v26') or 0) >= 1
    print(f"  [{'PASS' if d4c else 'FAIL'}] 点24后 touch_drag26 也 +1 "
          f"(实得 {a24.get('v26')})  ← 左键也累计")
    if not d4c:
        ok = False
    d4d = (a24.get('v27') or 0) == 0
    print(f"  [{'PASS' if d4d else 'FAIL'}] 点24后 touch_drag27 被钳在 0 "
          f"(实得 {a24.get('v27')})  ← 画面不动")
    if not d4d:
        ok = False
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass

print()
print('结论:', 'PASS' if ok else 'FAIL(见上)')
sys.exit(0 if ok else 1)