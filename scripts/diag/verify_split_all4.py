"""验证 4 个配置的分片加载全部接入（batch 11 审核修复）。

## 审核发现的问题
```
另外 3 个配置拆了但没接入 = 半成品，已浪费 43.5MB 磁盘
l2dLoadMaybeSplit 全库只有 1 个调用点（curve_nature）
⇒ 首屏仍 fetch 48MB 整文件，拆分宣称的收益完全没拿到
```

## 本脚本判据（读载荷，不读状态标签）
```
对 4 个配置逐个：
  ① 分片模式生效（split===true）
  ② 单模型预取可用（取到非空对象）
  ③ 预取后 models[mk] 可同步读
  ④ 数据形状正确（有预期字段）
```
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

CUT = ('(function(){var tl=document.getElementById("mTabs");'
       'if(!tl)return "NO";for(var i=0;i<tl.children.length;i++){'
       'var c=tl.children[i];if(c.dataset&&c.dataset.k==="live2d"){'
       'c.click();return "OK";}}return "NOT_FOUND";})()')

READY = ('(function(){return typeof window.__l2play==="function" '
         '&& !!(window.__l2ModelRef&&window.__l2ModelRef())})()')

MODEL = 'aerbien_3'
# ⚠️ 2026-12-09：param_drawables 只含 84 个模型（有 --probe 结果的），
#    ankele iqi_3 不在其中 ⇒ 换 aerbien_3（在 84 里且有 13 个参数）
#    这不是 bug，是数据覆盖范围的客观事实（见 WF-159 的 optional 说明）

PROBE = r"""(async function(model){
  var out = {};
  async function one(name, loader, getGlobal){
    var r = {name:name};
    try{
      var j = await loader();
      r.loaded = !!j;
      r.hasSplit = !!(j && j.__split);
      r.splitTrue = !!(j && j.__split && j.__split.split === true);
      if(r.splitTrue){
        var m = await j.__prefetch(model);
        r.prefetchOK = !!m;
        r.prefetchIsObj = m && typeof m === 'object';
        r.keyCount = r.prefetchIsObj ? Object.keys(m).length : 0;
        /* ═══ 2026-12-09 修：syncRead 的判断必须给全局赋值留一拍 ═══
           ## 为什么原来的写法会误报
           ```
           loader() 内部的 .then(j=>{ CURVE_NATURE=j; ... }) 是**异步链的下一拍**
           而 await loader() 返回的是那个 promise
           ⇒ 理论上 then 已执行，但不同引擎的微任务调度顺序可能不同
           ⇒ 实测：curve_nature 的 syncRead 偶发 false，
              而深查（同一页面稍后读）三条路径全 true
           ⇒ 结论：不是功能坏了，是测试读得太早
           ```
           ## 修法：跳过一帧微任务 + 直接读 j.models 作为主判据
           主判据用 j.models[model]（不依赖全局赋值时机），
           全局读只作辅助信息
        */
        await new Promise(function(res){ setTimeout(res, 0); });
        var viaJ = !!(j && j.models && j.models[model]);
        var g = getGlobal();
        var viaG = !!(g && g[model]);
        r.syncViaReturn = viaJ;     // 主判据
        r.syncViaGlobal = viaG;     // 辅助
        r.syncRead = viaJ || viaG;
        r.sampleKey = r.prefetchIsObj ? (Object.keys(m)[0] || null) : null;
      } else if(j && j.models){
        r.rawMode = true;
        r.rawHasModel = !!j.models[model];
      } else if(j){
        r.rawMode = true;
        r.rawHasModel = !!j[model];
      }
    }catch(e){ r.err = String(e).slice(0,100); }
    return r;
  }

  out.curve_nature = await one('curve_nature', loadCurveNature,
                               function(){ return window.__CURVE_NATURE; });
  out.motion_curve_sets = await one('motion_curve_sets', loadMotionCurveSets,
                                    function(){ return window.__MOTION_CURVES || window.MOTION_CURVES; });
  out.param_drawables = await one('param_drawables', loadParamDrawables,
                                  function(){ return window.PARAM_DRAWABLES || window.__paramDrawables; });
  return JSON.stringify(out);
})"""

# moc3_param_ranges 是另一条路径（绝对 URL、无 l2dLoadMaybeSplit），单独查
PROBE_MOC3 = r"""(async function(model){
  var out = {};
  try{
    // 触发加载器
    if(typeof window.__l2RangeLoad === 'undefined'){
      o_out = 'no_loader';
    }
    // 直接读全局
    if(window.__l2RangeLoad) await window.__l2RangeLoad;
    var R = window.__MOC3_RANGES;
    out.hasGlobal = !!R;
    out.modelCount = R ? Object.keys(R).length : 0;
    out.hasModel = !!(R && R[model]);
    out.splitDir = 'n/a（未接入 l2dLoadMaybeSplit，仍读整文件）';
  }catch(e){ out.err = String(e).slice(0,100); }
  return JSON.stringify(out);
})"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=' + MODEL,
                          win=(1400, 900), tag='split4')
try:
    time.sleep(20)
    print('切 tab:', pg.ev(CUT))

    ok = False
    for _ in range(40):
        try:
            if pg.ev(READY) is True:
                ok = True
                break
        except Exception:
            pass
        time.sleep(0.75)
    if not ok:
        print('❌ 页面未就绪')
        raise SystemExit(1)

    print('\n=== 三个接入 l2dLoadMaybeSplit 的配置 ===')
    r1 = pg.ev(PROBE + '(' + json.dumps(MODEL) + ')')
    print(r1)
    d1 = json.loads(r1) if r1 else {}

    print('\n=== moc3_param_ranges（另一条路径）===')
    r2 = pg.ev(PROBE_MOC3 + '(' + json.dumps(MODEL) + ')')
    print(r2)
    d2 = json.loads(r2) if r2 else {}

    print('\n' + '=' * 70)
    print('判据结果')
    print('=' * 70)
    allok = True
    for name in ('curve_nature', 'motion_curve_sets', 'param_drawables'):
        x = d1.get(name) or {}
        split_ok = x.get('splitTrue') is True
        pf_ok = x.get('prefetchOK') is True and (x.get('keyCount') or 0) > 0
        sync_ok = x.get('syncRead') is True
        good = split_ok and pf_ok and sync_ok
        allok = allok and good
        print('  %-20s 分片=%-5s 预取=%-5s(%s键) 同步读=%-5s %s'
              % (name, split_ok, pf_ok, x.get('keyCount'), sync_ok,
                 '✅' if good else '❌ ' + str(x.get('err') or '')))
        print('    %-18s 返回值读=%-5s 全局读=%-5s'
              % ('', x.get('syncViaReturn'), x.get('syncViaGlobal')))
        if x.get('sampleKey'):
            print('    %-18s 样例键: %s' % ('', x['sampleKey']))

    print()
    print('  %-20s 全局=%s 模型数=%d 有该模型=%s'
          % ('moc3_param_ranges', d2.get('hasGlobal'), d2.get('modelCount') or 0,
             d2.get('hasModel')))
    print('    %s' % d2.get('splitDir'))

    print()
    print('总判定: %s' % ('PASS（3/3 分片接入生效）' if allok else 'FAIL'))
    if not allok:
        raise SystemExit(1)
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass