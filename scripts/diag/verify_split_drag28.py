"""在 TouchDrag28 的**真实屏幕坐标**上拖动，验证分屏线能否被拖动。

## 之前为什么测不出来（探针错误，不是产品问题）
我一直在画布中心 (816,434) 拖 —— 那里不是 TouchDrag28 的位置。
`hitAll` 用**模型局部坐标**判命中，而屏幕→局部的换算由 `mdl.toLocal` 完成；
TouchDrag28 的局部中心是 (49.15, 472.6)（远离模型主体的停车位），
换算到屏幕是 (327, 192)。

## 判据
① 在正确坐标按下时 `localHit` 必须命中 `TouchDrag28`
② 水平拖动后 `touch_drag28` 必须变化（`range:[-30,30]`、`offset_x:-50`）
③ 阴性对照：在画布空白处拖，`touch_drag28` 不得变化
"""
import io
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper  # noqa: E402

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8778/gallery_v2')
MODEL = 'feiteliekaer_4'
PARAM = 'touch_drag28'
DRAW = 'TouchDrag28'


def jl(s, d=None):
    try:
        return json.loads(s) if isinstance(s, str) else (s if s is not None else d)
    except Exception:
        return d


def pv(pg):
    return jl(pg.ev("(()=>{try{const c=window.__l2CoreRef();"
                    "const i=c.getParameterIndex('%s');"
                    "return JSON.stringify({v:i<0?null:+c.getParameterValueByIndex(i).toFixed(3)})}"
                    "catch(e){return JSON.stringify({err:String(e)})}}" % PARAM), {}).get('v')


def center_of(pg, draw):
    """产品口径：局部中心 → 屏幕坐标（与 localHit 的换算互逆）。"""
    return jl(pg.ev("""(()=>{try{
      const c=window.__l2CoreRef(); const m=window.__l2ModelRef();
      const ix=c.getDrawableIndex('%s');
      if(ix<0) return JSON.stringify({err:'no drawable'});
      const p=c.getDrawableVertexPositions(ix);
      if(!p||!p.length) return JSON.stringify({err:'no verts'});
      let cx=0, cy=0; for(let k=0;k+1<p.length;k+=2){ cx+=p[k]; cy+=p[k+1]; }
      cx/=p.length/2; cy/=p.length/2;
      const pt=m.toGlobal(new PIXI.Point(cx,cy));
      const w=document.querySelector('#l2wrap'); const r=w.getBoundingClientRect();
      return JSON.stringify({lx:+cx.toFixed(2), ly:+cy.toFixed(2),
        x:Math.round(r.left+pt.x), y:Math.round(r.top+pt.y)});
    }catch(e){return JSON.stringify({err:String(e)})}})()""" % draw), {})


def hit_at(pg, x, y):
    # `localHit` 是闭包内函数，探针作用域不可见（实测 'no-fn'）
    # 用产品自己注册的出口 `__L2_HIT`（index.html:6536，指向同一个 hitAt）
    return pg.ev("(()=>{try{return String((window.__L2_HIT?window.__L2_HIT(%d,%d):'no-exit'))}"
                 "catch(e){return 'ERR'}})()" % (x, y))


def drag(pg, x, y, dx, steps=24):
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mousePressed', 'x': x, 'y': y, 'button': 'left',
            'clickCount': 1, 'buttons': 1})
    time.sleep(0.08)
    for k in range(1, steps + 1):
        pg.cmd('Input.dispatchMouseEvent',
               {'type': 'mouseMoved', 'x': x + dx * k // steps, 'y': y,
                'button': 'left', 'buttons': 1})
        time.sleep(0.02)
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mouseReleased', 'x': x + dx, 'y': y, 'button': 'left',
            'clickCount': 1, 'buttons': 1})
    time.sleep(0.9)


def main():
    pg = cdp_helper.open_page(BASE + '?ship=' + MODEL, win=(1400, 1000), tag='sd28')
    rows = []
    try:
        for _ in range(40):
            time.sleep(1.2)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
                break
        time.sleep(3.5)

        for grp in ('idle', 'idle17'):
            pg.ev("window.__l2play&&window.__l2play('idle')")
            time.sleep(0.8)
            pg.ev("window.__l2play&&window.__l2play('%s')" % grp)
            time.sleep(1.8)
            print()
            print('=== 组 %s ===' % grp)
            c = center_of(pg, DRAW)
            print('  TouchDrag28 屏幕坐标: %s' % json.dumps(c, ensure_ascii=False))
            if c.get('x') is None:
                rows.append({'grp': grp, 'skip': 'no-center', 'detail': c})
                continue
            x, y = c['x'], c['y']

            h = hit_at(pg, x, y)
            print('  localHit(%d,%d) = %s' % (x, y, h))
            rows.append({'grp': grp, 'kind': 'hit', 'hit': h, 'at': [x, y]})

            for label, dx in (('右+150', 150), ('左-150', -150)):
                b = pv(pg)
                drag(pg, x, y, dx)
                a = pv(pg)
                changed = (isinstance(b, (int, float)) and isinstance(a, (int, float))
                           and abs(a - b) > 1e-3)
                print('  %-8s %s → %s  %s' % (label, b, a, '★ 变了' if changed else '没变'))
                rows.append({'grp': grp, 'kind': 'drag', 'label': label,
                             'before': b, 'after': a, 'changed': changed})
                pg.ev("window.__l2play&&window.__l2play('%s')" % grp)
                time.sleep(1.3)

            # 阴性：画布空白处拖
            box = jl(pg.ev("""(()=>{const w=document.querySelector('#l2wrap');
                const r=w.getBoundingClientRect();
                return JSON.stringify({l:Math.round(r.left),t:Math.round(r.top),
                  w:Math.round(r.width),h:Math.round(r.height)})})()"""), {})
            bx = box['l'] + 20
            by = box['t'] + 20
            b = pv(pg)
            drag(pg, bx, by, 150)
            a = pv(pg)
            ch = (isinstance(b, (int, float)) and isinstance(a, (int, float))
                  and abs(a - b) > 1e-3)
            print('  阴性(空白处) %s → %s  %s' % (b, a, '★ 变了(异常)' if ch else '没变(正确)'))
            rows.append({'grp': grp, 'kind': 'negctl', 'before': b, 'after': a,
                         'changed': ch})

        print()
        print('=' * 70)
        pos = [r for r in rows if r.get('kind') == 'drag']
        neg = [r for r in rows if r.get('kind') == 'negctl']
        hits = [r for r in rows if r.get('kind') == 'hit']
        print('  ① localHit 命中 TouchDrag28: %s'
              % '; '.join('%s=%s' % (r['grp'], r['hit']) for r in hits))
        print('  ② 拖动后参数变化: %d/%d'
              % (sum(1 for r in pos if r['changed']), len(pos)))
        print('  ③ 阴性未变化: %d/%d'
              % (sum(1 for r in neg if not r['changed']), len(neg)))
        out = os.path.join(ROOT, '.diag', 'split_drag28.json')
        json.dump(rows, io.open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('  落盘: %s' % out)
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
