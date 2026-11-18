"""verify_split_drag_live.py — 分屏线「真能拖」的活体验收。

## 关键事实（2026-11-18 实测，三次误判后确认）
```
1. `__splitScreenX(id, val, clientY)` **只有在该状态确实有分屏线时才非 null**。
   `idle` 下 `Param373=0` ⇒ 线在 x=1459（画布 292..1341 之外）⇒ 点不到。
   `idle8` 才是注释里说的"有斜分屏线"的状态。
2. `splitHitAt(cx, cy)` 吃的是 **clientX/clientY**（含 canvas 偏移 r.left/r.top），
   不是相对 canvas 的坐标。传相对坐标会偏掉 r.left(292px) ⇒ 永远 0 命中。
3. `splitCalib` 需要 `splitMaskOf(item.id)` 找到「被该参数驱动、且被别的件当遮罩用」的件。
   ougen_8 的 `Param373` 驱动 [632,633,816,817]，其中 **633 被 25 个件当遮罩**
   （与 feiteliekaer_4 的 FanMeng 同构）⇒ 标定能成立。
```

## 判据
```
D1 定位     __splitScreenX 在当前状态下返回**落在画布内**的 x
D2 命中     __splitHitAt(该 x, 该 y) 返回非 null
D3 生效     拖动后参数值变化
D4 保持     松手后不回弹
D5 阴性     远离该 x 的位置 __splitHitAt 必须 null
```

## 用法
```
py -3 scripts/diag/verify_split_drag_live.py --ship ougen_8 --param Param373 --clip idle8
py -3 scripts/diag/verify_split_drag_live.py --ship feiteliekaer_4 --param touch_drag28 --clip idle17
```
"""
import argparse
import json
import os
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.path.insert(0, ROOT)
sys.stdout.reconfigure(encoding='utf-8')

import cdp_helper  # noqa: E402

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8777/gallery_v2')

PROBE = r"""(function(cfg){
  try{
    const cm=window.__l2ModelRef().internalModel.coreModel;
    const cv=document.querySelector('#l2wrap canvas')||document.querySelector('canvas');
    const cr=cv.getBoundingClientRect();
    const i=cm.getParameterIndex(cfg.param);
    if(i<0) return JSON.stringify({err:'no-param', param:cfg.param});
    const v=+cm.getParameterValueByIndex(i).toFixed(3);
    const cy=Math.min(cr.top+cr.height-40, Math.max(cr.top+40, cr.top+cfg.relY));
    let sx=null; try{ sx=window.__splitScreenX(cfg.param, v, cy); }catch(e){}
    const inCanvas = sx!==null && sx>=cr.left && sx<=cr.left+cr.width;
    let cx=null, cyy=null, hit=null;
    if(sx!==null){
      const cand=[[sx,cy],[sx-6,cy],[sx+6,cy],[sx,cy-30],[sx,cy+30]];
      for(let k=0;k<cand.length;k++){
        let h=null; try{ h=window.__splitHitAt(cand[k][0], cand[k][1]); }catch(e){}
        if(h){ cx=cand[k][0]; cyy=cand[k][1]; hit=h; break; }
      }
    }
    let far=null; try{ far=window.__splitHitAt(cr.left+40, cy); }catch(e){}
    let curG=null; try{ curG=window.__l2ModelRef().internalModel.motionManager.state.currentGroup; }catch(e){}
    return JSON.stringify({
      group:curG, param:cfg.param, v:v, lo:cm.getParameterMinimumValue(i), hi:cm.getParameterMaximumValue(i),
      canvas:[+cr.left.toFixed(0),+cr.top.toFixed(0),+cr.width.toFixed(0),+cr.height.toFixed(0)],
      sx: sx===null?null:+sx.toFixed(1), inCanvas:inCanvas,
      probeY:+cy.toFixed(0), hitX: cx===null?null:+cx.toFixed(1), hitY: cyy===null?null:+cyy.toFixed(1),
      hitId: hit?hit.id:null, hitV0: hit?hit.v0:null,
      farHit: far?far.id:null
    });
  }catch(e){ return JSON.stringify({err:String(e)}); }
})(%s)"""


def wait_ready(pg):
    for _ in range(60):
        time.sleep(0.8)
        if pg.ev("(function(){try{return (typeof window.GALLERY==='object'&&typeof window.__l2CoreRef==='function'&&window.__l2CoreRef())?'y':'n';}catch(e){return 'n'}})()") == 'y':
            time.sleep(2.5)
            return True
    return False


def mouse(pg, kind, x, y, buttons=0):
    pg.cmd('Input.dispatchMouseEvent', {
        'type': kind, 'x': x, 'y': y, 'button': 'left',
        'buttons': buttons, 'clickCount': 1,
    })


def probe(pg, param, relY=300):
    return json.loads(pg.ev(PROBE % json.dumps({'param': param, 'relY': relY})))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ship', default='ougen_8')
    ap.add_argument('--param', default='Param373')
    ap.add_argument('--clip', default='idle8', help='先播这个动作（分屏线只在该状态存在）')
    ap.add_argument('--relY', type=int, default=300, help='探测用的 y（相对 canvas 顶部）')
    ap.add_argument('--drag', type=int, default=100)
    a = ap.parse_args()

    print('=== 分屏线活体验收  %s / %s / clip=%s ===' % (a.ship, a.param, a.clip))
    pg = cdp_helper.open_page(BASE + '/index.html?ship=' + a.ship, win=(1400, 1000), tag='sd')
    ok = {}
    try:
        if not wait_ready(pg):
            print('❌ 页面未就绪')
            return 1
        if a.clip:
            r = pg.ev("(function(){try{return String(window.__l2play&&window.__l2play(%s));}catch(e){return 'e'}})()" % json.dumps(a.clip))
            print('play %s => %s' % (a.clip, r))
            time.sleep(2.2)

        d = probe(pg, a.param, a.relY)
        if d.get('err'):
            print('❌ 探测失败: %s' % d['err'])
            return 1
        print('状态 group=%s  %s=%.3f (值域 %s..%s)  画布=%s' % (
            d['group'], d['param'], d['v'], d['lo'], d['hi'], d['canvas']))
        print('__splitScreenX = %s   在画布内=%s' % (d['sx'], d['inCanvas']))
        ok['D1'] = bool(d['inCanvas'])
        print('D1 线在画布内: %s' % ('✅' if ok['D1'] else '❌（该状态下线在画布外，点不到）'))
        if not ok['D1']:
            print('   ⇒ 换一个状态再试（用 --clip 指定）')
            return 1

        ok['D2'] = d['hitId'] is not None
        print('D2 __splitHitAt 命中: %s  %s' % ('✅' if ok['D2'] else '❌',
              '(%s, %s) -> %s' % (d['hitX'], d['hitY'], d['hitId'])))
        ok['D5'] = (d['farHit'] is None)
        print('D5 阴性（远离处）: %s  farHit=%s' % ('✅' if ok['D5'] else '❌', d['farHit']))
        if not ok['D2']:
            return 1

        # 拖动
        x0, y0 = d['hitX'], d['hitY']
        v0 = d['v']
        mouse(pg, 'mousePressed', x0, y0, 1)
        time.sleep(0.15)
        for k in range(8):
            mouse(pg, 'mouseMoved', x0 + a.drag * (k + 1) / 8.0, y0, 1)
            time.sleep(0.07)
        vmid = probe(pg, a.param, a.relY)['v']
        mouse(pg, 'mouseReleased', x0 + a.drag, y0, 0)
        time.sleep(0.5)
        v1 = probe(pg, a.param, a.relY)['v']
        print('拖动: v0=%.3f → 拖动中=%.3f → 松手后=%.3f' % (v0, vmid, v1))
        ok['D3'] = abs(vmid - v0) > 1e-6
        ok['D4'] = abs(v1 - vmid) < 1e-6
        print('D3 拖动生效: %s' % ('✅' if ok['D3'] else '❌'))
        print('D4 松手保持: %s' % ('✅' if ok['D4'] else '❌'))

        print()
        print('--- 结论 ---')
        for k in ('D1', 'D2', 'D3', 'D4', 'D5'):
            print('  %s %s' % ('✅' if ok.get(k) else '❌', k))
        passed = all(ok.get(k) for k in ('D1', 'D2', 'D3', 'D4', 'D5'))
        print('  ⇒ %s' % ('全部通过：分屏线真能拖' if passed else '有未通过项'))
        return 0 if passed else 1
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
