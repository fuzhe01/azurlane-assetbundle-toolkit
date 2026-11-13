"""feiteliekaoer_4 疑点排查：分屏线 / 残影 / 首播状态。

## 用户报的三个现象
① TD20/21 点击无效（游戏里会播 main_* 之类）
② 某些动作**第一次播**有残影、状态不对（怀疑不是初始/满好感状态）
③ `idle17` 应有可拖动的分屏线，但 ①必须缩小画面才看到右半边 ②拖动无效

## 本脚本只查（不改）
A. 哪些参数一改就显著改变 drawable 的 opacity/顶点 ⇒ 分屏线候选
   （重点看 ParamBox / ParamBox2 / FG / GL）
B. 首播 vs 二次播：同一动作连续播两次，逐 drawable 的 opacity 是否不同
   ⇒ 若有差异，说明首播前状态不干净（残影）
"""
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import cdp_helper  # noqa: E402

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8778/gallery_v2')
MODEL = 'feiteliekaer_4'

# 扫一遍：改单个参数，统计有多少 drawable 的 opacity 或顶点变化
JS_SCAN_PARAM = r"""(()=>{try{
  const c=window.__l2CoreRef&&window.__l2CoreRef();
  if(!c) return JSON.stringify({err:'no core'});
  const P=%r;
  const pi=c.getParameterIndex(P);
  if(pi<0) return JSON.stringify({err:'no param '+P});
  const snap=()=>{
    const n=c.getDrawableCount(); const o=new Float64Array(n), v=[];
    for(let i=0;i<n;i++){
      o[i]=c.getDrawableOpacity(i);
      try{ const p=c.getDrawableVertexPositions(i); v.push(p&&p.length? p.slice(0,Math.min(8,p.length)) : null); }
      catch(e){ v.push(null); }
    }
    return {o:o, v:v};
  };
  const lo=c.getParameterMinimumValue(pi), hi=c.getParameterMaximumValue(pi);
  const set=(x)=>{ c.setParameterValueByIndex(pi,x); try{c.update();}catch(e){} };
  set(lo); const A=snap();
  set(hi); const B=snap();
  set(c.getParameterDefaultValue(pi)); try{c.update();}catch(e){}
  let oDiff=0, vDiff=0;
  for(let i=0;i<A.o.length;i++){
    if(Math.abs(A.o[i]-B.o[i])>1e-3) oDiff++;
    const a=A.v[i], b=B.v[i];
    if(a&&b){ for(let k=0;k<Math.min(a.length,b.length);k++){ if(Math.abs(a[k]-b[k])>1e-4){ vDiff++; break; } } }
  }
  return JSON.stringify({param:P, lo:lo, hi:hi, drawables:A.o.length,
                         opacityChanged:oDiff, vertexChanged:vDiff});
}catch(e){return JSON.stringify({err:String(e)})}})()"""

# 逐 drawable 的 opacity 快照（用于首播/二播对比）
JS_SNAP = r"""(()=>{try{
  const c=window.__l2CoreRef&&window.__l2CoreRef();
  if(!c) return JSON.stringify({err:'no core'});
  const n=c.getDrawableCount(); const o=[];
  for(let i=0;i<n;i++){ try{ o.push(+c.getDrawableOpacity(i).toFixed(4)); }catch(e){ o.push(null); } }
  return JSON.stringify({n:n, o:o});
}catch(e){return JSON.stringify({err:String(e)})}})()"""

CAND_PARAMS = ['ParamBox', 'ParamBox2', 'FG', 'GL', 'l2d_hx', 'Param234', 'Param226',
               'Param227', 'Param228', 'Param229', 'Param37', 'Param75', 'Param26']


def jl(s, d=None):
    try:
        return json.loads(s) if isinstance(s, str) else (s if s is not None else d)
    except Exception:
        return d


def main():
    pg = cdp_helper.open_page(BASE + '?ship=' + MODEL, win=(1400, 1000), tag='f4')
    try:
        for _ in range(40):
            time.sleep(1.2)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
                break
        time.sleep(3.0)

        print('=== A. 参数效果扫描（分屏线候选）===')
        print('%-14s %8s %8s %10s %10s' % ('param', 'lo', 'hi', 'opacityΔ', 'vertexΔ'))
        cands = []
        for p in CAND_PARAMS:
            r = jl(pg.ev(JS_SCAN_PARAM % p), {})
            if r.get('err'):
                print('%-14s %s' % (p, r['err']))
                continue
            print('%-14s %8g %8g %10d %10d'
                  % (p, r['lo'], r['hi'], r['opacityChanged'], r['vertexChanged']))
            if r['opacityChanged'] > 0 or r['vertexChanged'] > 0:
                cands.append((p, r['opacityChanged'], r['vertexChanged']))

        print()
        print('有影响的参数：%s' % (cands or '（无）'))

        print()
        print('=== B. 首播 vs 二播（同一动作连播两次，逐 drawable opacity 对比）===')
        act = os.environ.get('ACT', 'touch_drag20')
        for seq in ('first', 'second'):
            pg.ev("window.__l2play&&window.__l2play('idle')")
            time.sleep(1.2)
            if seq == 'second':
                # 先完整播一次再重播
                pg.ev("window.__l2play&&window.__l2play(%r)" % act)
                time.sleep(2.5)
            before = jl(pg.ev(JS_SNAP), {})
            pg.ev("window.__l2play&&window.__l2play(%r)" % act)
            time.sleep(1.0)
            during = jl(pg.ev(JS_SNAP), {})
            ob, od = before.get('o') or [], during.get('o') or []
            diff = [(i, ob[i], od[i]) for i in range(min(len(ob), len(od)))
                    if ob[i] is not None and od[i] is not None and abs(ob[i] - od[i]) > 1e-3]
            print('  [%s] 播放前 opacity 非 0 的 drawable：%d / %d'
                  % (seq, sum(1 for x in ob if x and x > 1e-3), len(ob)))
            print('        播放后 opacity 变化的 drawable：%d' % len(diff))
            if diff[:6]:
                print('        样例：%s' % diff[:6])
            time.sleep(2.0)
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
