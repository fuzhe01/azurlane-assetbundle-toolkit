"""验证分片加载在真页面里生效（batch 11 DoD 6.5）。

## 判据（必须读载荷本身，不读状态标签）
```
阳性：__CURVE_NATURE 拿到分片模式（有 __split 且 split===true）
      且 __prefetch('ankeleiqi_3') 能取到真数据（非空对象）
      且 _curveNatureOf 对已知参数给出 'const'/'anim'/'none' 之一（不是 null）
阴性：__CURVE_NATURE 若是整文件模式，__split 为 undefined ⇒ 说明回退路径生效（也算 PASS，
      但要区分标记，不能混为一谈）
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

# ① 检查分片加载器是否存在且已拿到分片
PROBE_SPLIT = r"""(async function(){
  var out={};
  try{
    var j = await loadCurveNature();
    out.loaded = !!j;
    out.hasSplit = !!(j && j.__split);
    out.splitTrue = !!(j && j.__split && j.__split.split === true);
    out.modelsType = j && j.models ? (typeof j.models) : 'null';
    // 分片模式下取一个模型
    if(j && j.__split && j.__split.split === true){
      var m = await j.__prefetch('ankeleiqi_3');
      out.prefetchOK = !!m;
      out.prefetchKeys = m ? Object.keys(m).length : 0;
      out.sampleKey = m ? Object.keys(m)[0] : null;
      // 取回后模型仍可读吗
      out.readAfter = !!(window.__CURVE_NATURE && window.__CURVE_NATURE.models
                          && window.__CURVE_NATURE.models['ankeleiqi_3']);
    } else if(j && j.models){
      // 整文件回退模式
      out.rawModelCount = Object.keys(j.models).length;
      out.rawHasModel = !!(j.models['ankeleiqi_3']);
    }
  }catch(e){
    out.err = String(e).slice(0,120);
  }
  return JSON.stringify(out);
})()"""

# ② _curveNatureOf 的真实返回值（读载荷）
PROBE_CNOF = r"""(function(){
  var out={};
  try{
    var f = window.__l2CurveNatureOf;
    if(typeof f !== 'function'){ out.err='NO_FN'; return JSON.stringify(out); }
    // 取第 4 个参数（模型key）——用当前皮肤
    var sk = (window.__l2SkinKey && window.__l2SkinKey()) || 'ankeleiqi_3';
    out.skin = sk;
    // 拿该模型的一个真实动作组 + 参数（从分片数据里挑第一个）
    var CN = window.__CURVE_NATURE;
    var m = CN && CN.models ? CN.models[sk] : null;
    if(!m){ out.err='NO_MODEL_DATA'; return JSON.stringify(out); }
    var g = Object.keys(m)[0];
    out.group = g;
    var p = m[g] ? Object.keys(m[g])[0] : null;
    out.param = p;
    if(p) out.verdict = f(g, p, sk);
    out.verdictIsNullOrValue = (out.verdict === null) ? 'null' : String(out.verdict);
  }catch(e){ out.err=String(e).slice(0,120); }
  return JSON.stringify(out);
})()"""

# ③ 对比：整文件与分片的数据一致性（抽一个模型比对 md5 级别的字段数）
PROBE_CONSIST = r"""(async function(){
  var out={};
  try{
    var CN = window.__CURVE_NATURE;
    if(!CN || !CN.__split){ out.skip='not_split_mode'; return JSON.stringify(out); }
    var m = await CN.__prefetch('ankeleiqi_3');
    out.groups = m ? Object.keys(m).length : 0;
    // 统计 const/anim 分布（这是 curve_nature 的核心语义）
    var cnt={const:0,anim:0,other:0};
    if(m){ for(var g in m){ for(var p in m[g]){ var v=m[g][p];
      if(v==='const')cnt.const++; else if(v==='anim')cnt.anim++; else cnt.other++; } } }
    out.dist = cnt;
  }catch(e){ out.err=String(e).slice(0,120); }
  return JSON.stringify(out);
})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=ankeleiqi_3',
                          win=(1400, 900), tag='split11')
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

    print('\n=== ① 分片加载器状态 ===')
    r1 = pg.ev(PROBE_SPLIT)
    print(' ', r1)
    d1 = json.loads(r1) if r1 else {}

    print('\n=== ② _curveNatureOf 真实返回值（读载荷）===')
    r2 = pg.ev(PROBE_CNOF)
    print(' ', r2)
    d2 = json.loads(r2) if r2 else {}

    print('\n=== ③ 分片数据的一致性（组数 + const/anim 分布）===')
    r3 = pg.ev(PROBE_CONSIST)
    print(' ', r3)

    print('\n' + '=' * 68)
    print('判据结果')
    print('=' * 68)
    ok_split = d1.get('splitTrue') is True
    ok_prefetch = d1.get('prefetchOK') is True and (d1.get('prefetchKeys') or 0) > 0
    ok_readafter = d1.get('readAfter') is True
    # _curveNatureOf 必须给出三态之一，不能是 null（null = 计算失败）
    v = d2.get('verdict')
    ok_cnof = v in ('const', 'anim', 'none')

    print('  ① 分片模式生效      : %s' % ('✅' if ok_split else '❌ ' + str(d1)))
    print('  ② 单模型预取可用    : %s (%d 组)' % ('✅' if ok_prefetch else '❌',
                                              d1.get('prefetchKeys') or 0))
    print('  ③ 预取后 models 可读: %s' % ('✅' if ok_readafter else '❌'))
    print('  ④ _curveNatureOf 非 null: %s (verdict=%r)' % ('✅' if ok_cnof else '❌', v))
    allok = ok_split and ok_prefetch and ok_readafter and ok_cnof
    print('\n总判定: %s' % ('PASS' if allok else 'FAIL'))
    if not allok:
        raise SystemExit(1)
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass