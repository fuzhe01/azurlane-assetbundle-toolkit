#!/usr/bin/env python3
"""终局探针：ougen_8 分屏线「能否拖」的阳性/阴性判据（轻量，不做全画布扫描）。

阶段：
  S1 播 idle8 → 读 Param373 与 __splitHitAt 的 sx（线是否落进画布）
  S2 在 sx 处真实 pointerdown → 分段 mouseMoved → 逐段读 Param373（连续性）
  S3 松手，检查本次拖动里除 Param373 外被写了哪些参数（阴性1：touch_drag* 不应被触发）
  S4 播 idle1（回到普通待机），读 Param373（阴性2：idle 曲线是否仍能驱动它）

只读（不改页面）。输出 .diag/split_ougen_live.json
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
D = os.path.join(ROOT, '.diag')

ONE = r"""(()=>{try{
  const c=window.__l2ModelRef().internalModel.coreModel;
  const i=c.getParameterIndex('Param373');
  const v=+c.getParameterValueByIndex(i).toFixed(4);
  const d=window.__l2SplitDbg(__CY__)||[];
  const row=d[1]||{};
  const r=document.querySelector('canvas').getBoundingClientRect();
  return JSON.stringify({v:v, sx:(row.sx!==undefined?+row.sx.toFixed(1):null),
    band:row.band, cw:Math.round(r.width), ch:Math.round(r.height),
    idles:(function(){try{return (window.__l2IdleGroups&&window.__l2IdleGroups())||null}catch(e){return null}})()});
}catch(e){return JSON.stringify({err:String(e)})}})()"""

INST = """(()=>{try{
  const c=window.__l2ModelRef().internalModel.coreModel;
  if(!c.__sw){ const o=c.setParameterValueById.bind(c);
    c.setParameterValueById=function(id,v){ const s=String(id);
      const r=window.__splitWrites[s]||(window.__splitWrites[s]={n:0,first:null,last:null});
      const f=+Number(v).toFixed(4); if(r.first===null)r.first=f; r.last=f; r.n++;
      return o(id,v); };
    c.__sw=true; }
  window.__splitWrites={}; return 'ok';
}catch(e){return 'ERR '+e}})()"""


def one(pg, cy):
    raw = pg.ev(ONE.replace('__CY__', str(int(cy))))
    try:
        return json.loads(raw)
    except Exception:
        return {'raw': raw}


def open_ok(tag):
    for attempt in range(4):
        try:
            pg = cdp_helper.open_page(URL, win=(1400, 1000), tag=tag + str(attempt))
            t0 = time.time()
            while time.time() - t0 < 45:
                if pg.ev("String(window.__l2ShipParamOk===true)") == 'true':
                    time.sleep(2.5)
                    return pg
                time.sleep(0.5)
            raise RuntimeError('模型未就位')
        except Exception as e:  # noqa: BLE001
            print('  开页 %d 失败: %s' % (attempt + 1, str(e)[:110]))
            time.sleep(2.5)
    raise RuntimeError('开页失败')


def main():
    pg = open_ok('spllive')
    CY = 500            # 线在该行处的屏幕 y（与 splitDbg 的 cy 一致）
    out = {'cy': CY}

    # S0 默认态
    s0 = one(pg, CY)
    out['S0_default'] = s0
    print('S0 默认态:', json.dumps(s0, ensure_ascii=False))

    # S1 播 idle8
    pg.ev("String(window.__l2play&&window.__l2play('idle8'))")
    time.sleep(3.2)
    s1 = one(pg, CY)
    out['S1_idle8'] = s1
    print('S1 idle8 后:', json.dumps(s1, ensure_ascii=False))

    x0 = s1.get('sx')
    if not isinstance(x0, (int, float)) or not (0 < x0 < s1.get('cw', 0)):
        print('\n!! sx 不落在画布内 ⇒ 该配置下窄带命中必然为空')
        out['verdict'] = 'SX_OUTSIDE_CANVAS'
        _dump(out)
        return out
    x0 = int(round(x0))

    # S2 真实拖动
    pg.ev(INST)
    time.sleep(0.2)
    samples = []
    pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': x0, 'y': CY,
                                        'button': 'none', 'buttons': 0})
    time.sleep(0.06)
    pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': x0, 'y': CY,
                                        'button': 'left', 'clickCount': 1, 'buttons': 1})
    time.sleep(0.12)
    samples.append({'dx': 0, **one(pg, CY)})
    for dx in (-20, -40, -60, -80, -100, -120, -100, -60, -20, 20, 60):
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': x0 + dx, 'y': CY,
                                            'button': 'left', 'buttons': 1})
        time.sleep(0.07)
        samples.append({'dx': dx, **one(pg, CY)})
    pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': x0 + 60, 'y': CY,
                                        'button': 'left', 'clickCount': 1, 'buttons': 1})
    time.sleep(0.3)
    out['S2_drag'] = samples
    print('\nS2 拖动采样（dx → Param373 / sx）:')
    for s in samples:
        print('   dx=%-5s v=%-9s sx=%s' % (s.get('dx'), s.get('v'), s.get('sx')))

    w = json.loads(pg.ev("JSON.stringify(window.__splitWrites||{})") or '{}')
    out['S2_writes'] = {k: v['n'] for k, v in w.items()}
    print('\nS2 本次拖动被写的参数（前 10）:')
    for k, v in sorted(w.items(), key=lambda kv: -kv[1]['n'])[:10]:
        print('   %-24s n=%-4s first=%s last=%s' % (k, v['n'], v['first'], v['last']))

    # S4 阴性2：普通待机是否仍驱动 Param373
    pg.ev("String(window.__l2play&&window.__l2play('idle1'))")
    time.sleep(2.5)
    s4a = one(pg, CY)
    time.sleep(1.5)
    s4b = one(pg, CY)
    out['S4_idle1'] = [s4a, s4b]
    print('\nS4 idle1 播放中 Param373:', s4a.get('v'), '->', s4b.get('v'))

    # 判据
    vs = [s.get('v') for s in samples if isinstance(s.get('v'), (int, float))]
    distinct = len(set(round(x, 3) for x in vs))
    span = round(max(vs) - min(vs), 3) if vs else 0
    steps = sum(1 for a, b in zip(vs, vs[1:]) if abs(b - a) > 1e-6)
    touch = {k: v['n'] for k, v in w.items() if 'ouchrag' in k.lower() or 'touch_drag' in k.lower()}
    out['judge'] = {'distinct': distinct, 'span': span, 'steps': steps,
                    'touchDragWrites': touch,
                    'idle1Drives': (s4a.get('v') != s4b.get('v'))}
    print('\n判据:', json.dumps(out['judge'], ensure_ascii=False))
    _dump(out)
    return out


def _dump(out):
    p = os.path.join(D, 'split_ougen_live.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print('写出:', p)


if __name__ == '__main__':
    main()
