"""验收：曲线纯函数迁入 l2d_motion.js 后行为不变。

判据（纯函数可直接构造输入，确定性入口）：
- M1 boot=null 且 L2DMotion 已加载
- M2 curveId：string / {string} / null 三种形态
- M3 normalizeCurveTargetOrder：混排数组被排序；已排序原样返回不动数据
- M4 _l2bez：三次贝塞尔端点与中点性质
- M5 _l2SampleCurve：线性段与阶跃段取值
"""
import json, sys, os, time
R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&tab=live2d'

JS = r"""(function(){
  try{
    var api=window.L2DMotion;
    if(!api) return JSON.stringify({err:'L2DMotion missing'});
    var out={};

    // M2 curveId 三形态
    out.curveId = {
      str: api.curveId({Id:'ParamA'}),
      obj: api.curveId({Id:{string:'ParamB'}}),
      nil: api.curveId(null)
    };

    // M3 排序：混排 → 应排序
    var mixed = {Curves:[
      {Target:'PartOpacity',Id:'a'},
      {Target:'Parameter',Id:'b'},
      {Target:'Model',Id:'c'}
    ], Meta:{Curves:[
      {Target:'PartOpacity',Id:'a'},
      {Target:'Parameter',Id:'b'},
      {Target:'Model',Id:'c'}
    ]}};
    var r1 = api.normalizeCurveTargetOrder(mixed);
    out.sortedTargets = r1.Curves.map(function(c){return c.Target;});
    out.metaSame = (r1.Meta.Curves === r1.Curves);   // 镜像必须同引用
    out.reordered = window.__l2CurveReordered||0;

    // 已排序：应原样返回同一个对象、不动数组
    var ok = {Curves:[{Target:'Model',Id:'x'},{Target:'Parameter',Id:'y'}], Meta:{}};
    var arrBefore = ok.Curves;
    var r2 = api.normalizeCurveTargetOrder(ok);
    out.sortedUntouched = (r2.Curves === arrBefore);

    // M4 贝塞尔：B(0)=a, B(1)=d, 线性控制点 B(0.5)=中点
    out.bez0 = api._l2bez(0,1,2,3,0);
    out.bez1 = api._l2bez(0,1,2,3,1);
    out.bezMid = +api._l2bez(0,1,2,3,0.5).toFixed(4);

    // M5 曲线采样：线性段 [t0,v0, type0, t1, v1] ⇒ 中点应插值
    out.lerp = +api._l2SampleCurve([0,0, 0, 2,10], 1).toFixed(3);
    // 阶跃(2) 保持旧值；反阶跃(3) 跳新值
    out.step2 = api._l2SampleCurve([0,5, 2, 2,99], 1);
    out.step3 = api._l2SampleCurve([0,5, 3, 2,99], 1);
    return JSON.stringify(out);
  }catch(e){ return 'ERR:'+e; }
})()"""

pg = cdp_helper.open_page(URL, win=(1400, 900), tag='motion')
ok = True
try:
    for _ in range(90):
        v = pg.ev("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
                  "return (m&&window.L2DMotion)?1:0})()")
        if str(v).strip() in ('1', 'True'):
            break
        time.sleep(1)
    time.sleep(1)

    boot = pg.ev("JSON.stringify({boot:window.__l2BootErr||null})")
    print('M1 boot:', boot)
    if '"boot":null' not in boot:
        ok = False; print('  [FAIL] 页面 boot 有错')

    r = pg.ev(JS)
    print('M2-M5:', r[:700])
    d = json.loads(r) if r.startswith('{') else {}
    if d.get('err'):
        ok = False; print('  [FAIL]', d['err'])
    else:
        ci = d.get('curveId') or {}
        print(f"  [{'PASS' if ci.get('str')=='ParamA' and ci.get('obj')=='ParamB' and ci.get('nil') is None else 'FAIL'}]"
              f" M2 curveId {ci}")
        tg = d.get('sortedTargets')
        if tg == ['Model', 'Parameter', 'PartOpacity']:
            print(f'  [PASS] M3 排序正确 {tg}，meta 同引用={d.get("metaSame")}')
        else:
            ok = False; print(f'  [FAIL] M3 排序结果 {tg}')
        if d.get('sortedUntouched'):
            print('  [PASS] M3b 已排序数组未被改动')
        else:
            ok = False; print('  [FAIL] M3b 已排序数组被替换（应原样）')
        if d.get('bez0') == 0 and d.get('bez1') == 3 and abs(d.get('bezMid', 0) - 1.5) < 1e-9:
            print(f"  [PASS] M4 贝塞尔 端点/中点 {d.get('bez0')}/{d.get('bez1')}/{d.get('bezMid')}")
        else:
            ok = False; print(f'  [FAIL] M4 贝塞尔 {d.get("bez0")}/{d.get("bez1")}/{d.get("bezMid")}')
        if abs(d.get('lerp', -1) - 5) < 1e-6:
            print(f"  [PASS] M5 线性插值 mid={d.get('lerp')}")
        else:
            ok = False; print(f'  [FAIL] M5 线性插值 {d.get("lerp")}')
        if d.get('step2') == 5 and d.get('step3') == 99:
            print(f"  [PASS] M5b 阶跃/反阶跃 {d.get('step2')}/{d.get('step3')}")
        else:
            ok = False; print(f'  [FAIL] M5b 阶跃 {d.get("step2")}/{d.get("step3")}')
finally:
    try: cdp_helper.release_page(pg)
    except Exception: pass

print('\n结论:', 'PASS' if ok else 'FAIL')
sys.exit(0 if ok else 1)