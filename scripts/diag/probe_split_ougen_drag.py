#!/usr/bin/env python3
"""ougen_8 分屏线「能否拖动」基线取证（只读，不改页面）。

判据全部读**载荷本身**：
  阳性 = 按住分屏线横移，Param373 连续随指针变化（多帧递进，非跳变）
  阴性1 = 同一次按下，其它 TouchDrag 参数（touch_drag*）不被写
  阴性2 = 不按时 Param373 由 idle8 曲线驱动（有非零、随时间变化）

运行：py -3 scripts/diag/probe_split_ougen_drag.py
输出：stdout JSON + .diag/split_ougen_baseline.json
"""
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper  # noqa: E402

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=ougen_8'

PV = """(()=>{try{
  const m=window.__l2ModelRef(); const c=m.internalModel.coreModel;
  const i=c.getParameterIndex('Param373');
  return JSON.stringify({i:i, v:i<0?null:+c.getParameterValueByIndex(i).toFixed(4)});
}catch(e){return JSON.stringify({err:String(e)})}})()"""

DBG = """(()=>{try{ return JSON.stringify(window.__l2SplitDbg(__CY__||300)); }
        catch(e){ return JSON.stringify({err:String(e)}) }})()"""


def jl(s, d=None):
    try:
        return json.loads(s)
    except Exception:
        return d


def pv(pg, name='Param373'):
    js = ("(()=>{try{const c=window.__l2ModelRef().internalModel.coreModel;"
          "const i=c.getParameterIndex('%s');"
          "return JSON.stringify({i:i,v:i<0?null:+c.getParameterValueByIndex(i).toFixed(4)})}"
          "}catch(e){return JSON.stringify({err:String(e)})}})()" % name)
    return jl(pg.ev(js), {})


def main():
    pg = cdp_helper.open_page(URL, win=(1400, 1000), tag='splitougen')
    t0 = time.time()
    ok = None
    while time.time() - t0 < 45:
        ok = pg.ev("String(window.__l2ShipParamOk===true)")
        if ok == 'true':
            break
        time.sleep(0.5)
    print('__l2ShipParamOk =', ok)
    time.sleep(2.0)

    out = {'shipParamOk': ok}

    # ---- 1. 标定/命中链路自检 ----
    dbg = jl(pg.ev(DBG.replace('__CY__', '400')), [])
    out['splitDbg'] = dbg
    print('splitDbg =', json.dumps(dbg, ensure_ascii=False)[:900])

    # ---- 2. 现状 Param373（阴性2 前置）----
    out['p0'] = pv(pg)
    print('Param373 before =', out['p0'])

    # ---- 3. 找分屏线屏幕坐标 ----
    hit = pg.ev("""(()=>{try{
      const r=document.querySelector('canvas')?document.querySelector('canvas').getBoundingClientRect():null;
      const cy=Math.round(r.top+r.height*0.55);
      const h=window.__splitHitAt(Math.round(r.left+r.width*0.5), cy);
      // 扫一遍找线
      let found=null, bestD=1e9;
      for(let x=Math.round(r.left+20); x<r.left+r.width-20; x+=4){
        const q=window.__splitHitAt(x, cy);
        if(q){ const d=Math.abs(x-q.sx); if(d<bestD){ bestD=d; found={x:x, q:q}; } }
      }
      return JSON.stringify({rect:{l:Math.round(r.left),t:Math.round(r.top),w:Math.round(r.width),h:Math.round(r.height)},
        cy:cy, atCenter:h, found:found});
    }catch(e){return JSON.stringify({err:String(e)})}})()""")
    out['probe'] = jl(hit, {})
    print('probe =', json.dumps(out['probe'], ensure_ascii=False)[:900])

    pr = out['probe'] or {}
    fx = (pr.get('found') or {}).get('x')
    cy = pr.get('cy')
    if not fx:
        out['verdict'] = 'NO_SPLIT_HIT'
        print('\n!! __splitHitAt 扫不到分屏线 —— 命中链路已断')
        _dump(out)
        return out

    # ---- 4. 真实指针拖动（CDP 输入，走产品 pointerdown/move/up）----
    # 打开写拦截：统计本次拖动里被写的参数
    pg.ev("""(()=>{try{
      const c=window.__l2ModelRef().internalModel.coreModel;
      if(!c.__sw){ window.__splitWrites={}; const o=c.setParameterValueById.bind(c);
        c.setParameterValueById=function(id,v){ var s=String(id);
          var r=window.__splitWrites[s]||(window.__splitWrites[s]={n:0,first:null,last:null});
          const f=+Number(v).toFixed(4); if(r.first===null) r.first=f; r.last=f; r.n++;
          return o(id,v); }; c.__sw=true; }
      window.__splitWrites={}; return 'ok';
    }catch(e){return 'ERR '+e}})()""")

    samples = []
    pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': fx, 'y': cy,
                                        'button': 'none', 'buttons': 0})
    time.sleep(0.05)
    pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': fx, 'y': cy,
                                        'button': 'left', 'clickCount': 1, 'buttons': 1})
    time.sleep(0.10)
    samples.append({'dx': 0, **pv(pg)})
    dxs = [-40, -80, -120, -160, -200, -160, -100, -40, 0, 40, 80, 120]
    for dx in dxs:
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': fx + dx, 'y': cy,
                                            'button': 'left', 'buttons': 1})
        time.sleep(0.06)
        samples.append({'dx': dx, **pv(pg)})
    pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': fx + dxs[-1], 'y': cy,
                                        'button': 'left', 'clickCount': 1, 'buttons': 1})
    time.sleep(0.3)
    out['samples'] = samples
    print('\n拖动采样（dx 相对起点 → Param373）:')
    for s in samples:
        print('   dx=%5s  v=%s' % (s.get('dx'), s.get('v')))

    writes = jl(pg.ev("JSON.stringify(window.__splitWrites||{})"), {})
    out['writes'] = writes
    print('\n本次拖动被写的参数:')
    for k, v in sorted(writes.items(), key=lambda kv: -kv[1]['n'])[:20]:
        print('   %-24s n=%-4s first=%s last=%s' % (k, v['n'], v['first'], v['last']))

    # ---- 5. 阴性2：松手后 idle 曲线是否还在驱动 Param373 ----
    pg.ev("try{window.__l2DragClear&&window.__l2DragClear()}catch(e){}")
    pg.ev("try{window.__l2play&&window.__l2play('idle8')}catch(e){}")
    idle = []
    for _ in range(10):
        time.sleep(0.35)
        idle.append(pv(pg).get('v'))
    out['idleSamples'] = idle
    print('\nidle8 播放中 Param373（约 3.5s）:', idle)

    # ---- 判据 ----
    vs = [s.get('v') for s in samples if isinstance(s.get('v'), (int, float))]
    distinct = len(set(round(x, 3) for x in vs))
    span = (max(vs) - min(vs)) if vs else 0
    mono = 0
    for a, b in zip(vs, vs[1:]):
        if abs(b - a) > 1e-6:
            mono += 1
    touch_written = {k: v for k, v in writes.items() if 'touch_drag' in k.lower()}
    idle_var = (max([x for x in idle if isinstance(x, (int, float))] or [0]) -
                min([x for x in idle if isinstance(x, (int, float))] or [0])) if idle else 0

    out['judge'] = {
        'distinctValues': distinct,
        'span': round(span, 3),
        'changedSteps': mono,
        'touchDragWrites': {k: v['n'] for k, v in touch_written.items()},
        'idleSpan': round(idle_var, 3),
    }
    print('\n判据:', json.dumps(out['judge'], ensure_ascii=False))
    _dump(out)
    return out


def _dump(out):
    p = os.path.join(ROOT, '.diag', 'split_ougen_baseline.json')
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8') as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
        print('\n写出:', p)
    except Exception as e:
        print('写文件失败:', e)


if __name__ == '__main__':
    main()
