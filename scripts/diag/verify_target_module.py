"""验收：目标值存储迁入 l2d_target.js 后行为不变。

判据（读载荷）：
- T1 写入后 get 读回同一值；非法值（NaN/字符串）被拒
- T2 del 返回 true/false 正确，del 后 get 回落 fallback
- T3 审计计数随写/删增长，来源名正确
- T4 关键契约：`_tvStore` 与 `window.__l2DragTarget` 是**同一对象**
     （既有 _initOvHold 与验收脚本按该名读，换了引用就断）
- T5 页面真实出口 __l2TargetSet/Get/Del/Audit 都在，且与模块行为一致
"""
import json, sys, os, time
R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&tab=live2d'

JS = r"""(function(){
  try{
    var api=window.L2DTarget; if(!api) return JSON.stringify({err:'L2DTarget missing'});
    var inst=api.createTargetStore();
    var o={};

    // T1 写读 + 非法拒绝
    o.setOk = inst.targetValueSet('__probe_p1', 7.5, 'probe');
    o.getOk = inst.targetValueGet('__probe_p1', -1);
    o.rejNaN = inst.targetValueSet('__probe_p2', NaN, 'probe');
    o.rejStr = inst.targetValueSet('__probe_p3', 'abc', 'probe');
    o.emptyGet = inst.targetValueGet('', 99);

    // T2 删除
    o.delFirst = inst.targetValueDel('__probe_p1', 'probe');
    o.delAgain = inst.targetValueDel('__probe_p1', 'probe');
    o.getAfterDel = inst.targetValueGet('__probe_p1', -1);

    // T3 审计
    var aud=inst.auditRef();
    o.auditHasProbe = !!(aud['__probe_p1'] && aud['__probe_p1']['probe']);
    o.auditHasDel   = !!(aud['__probe_p1'] && aud['__probe_p1']['del:probe']);
    o.writes = inst.writeCount();

    // T4 对象同一性（关键契约）
    o.storeIsSameAsDragTarget = (inst.storeRef() === window.__l2DragTarget);

    // T5 页面出口
    o.hasSet = typeof window.__l2TargetSet === 'function';
    o.hasGet = typeof window.__l2TargetGet === 'function';
    o.hasDel = typeof window.__l2TargetDel === 'function';
    o.hasAudit = typeof window.__l2TargetAudit === 'function';
    // 页面出口与模块共用同一表：写页面出口 → 模块实例读得到
    window.__l2TargetSet('__probe_shared', 3.25, 'shared');
    o.sharedRead = inst.targetValueGet('__probe_shared', null);
    o.sharedSameObj = (inst.storeRef() === window.__l2DragTarget
                       && window.__l2DragTarget['__probe_shared'] === 3.25);
    window.__l2TargetDel('__probe_shared', 'shared');
    return JSON.stringify(o);
  }catch(e){ return 'ERR:'+e; }
})()"""

pg = cdp_helper.open_page(URL, win=(1400, 900), tag='target')
ok = True
try:
    for _ in range(90):
        v = pg.ev("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
                  "return (m&&window.L2DTarget&&typeof window.__l2TargetSet==='function')?1:0})()")
        if str(v).strip() in ('1', 'True'):
            break
        time.sleep(1)
    time.sleep(1)
    boot = pg.ev("JSON.stringify({boot:window.__l2BootErr||null, miss:!!window.__l2TvApiMissing})")
    print('boot:', boot)
    if '"boot":null' not in boot or '"miss":true' in boot:
        ok = False; print('  [FAIL] boot 有错或模块缺失')

    r = pg.ev(JS)
    print('结果:', r[:600])
    d = json.loads(r) if r.startswith('{') else {}
    if d.get('err'):
        ok = False; print('  [FAIL]', d['err'])
    else:
        checks = [
            ('T1 写入成功', d.get('setOk') is True),
            ('T1b 读回同一值', d.get('getOk') == 7.5),
            ('T1c NaN 被拒', d.get('rejNaN') is False),
            ('T1d 字符串被拒', d.get('rejStr') is False),
            ('T1e 空 pid 返回 fallback', d.get('emptyGet') == 99),
            ('T2 首次 del=true', d.get('delFirst') is True),
            ('T2b 再次 del=false', d.get('delAgain') is False),
            ('T2c del 后回落 fallback', d.get('getAfterDel') == -1),
            ('T3 审计记录写入来源', d.get('auditHasProbe') is True),
            ('T3b 审计记录删除来源', d.get('auditHasDel') is True),
            ('T4 ★store 与 __l2DragTarget 同一对象', d.get('storeIsSameAsDragTarget') is True),
            ('T5 页面四出口齐', all(d.get(k) for k in ('hasSet', 'hasGet', 'hasDel', 'hasAudit'))),
            ('T5b 页面写入 → 模块可读', d.get('sharedRead') == 3.25),
            ('T5c ★共享同一表验证', d.get('sharedSameObj') is True),
        ]
        for name, good in checks:
            print(f"  [{'PASS' if good else 'FAIL'}] {name}")
            if not good:
                ok = False
finally:
    try: cdp_helper.release_page(pg)
    except Exception: pass

print('\n结论:', 'PASS' if ok else 'FAIL')
sys.exit(0 if ok else 1)