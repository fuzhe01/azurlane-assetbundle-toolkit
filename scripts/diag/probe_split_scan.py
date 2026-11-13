"""用「二分/扫描 + 产品出口 __L2_HIT」反解屏幕坐标，找到 TouchDrag28 的可点区域。

## 为什么这么做
`localHit` 的换算链是：
```
localHit(sx,sy):
  lp = mdl.toLocal(PIXI.Point(sx-rect.left, sy-rect.top))
  pv = P2V(lp.x/ppu, lp.y/ppu) = {x: lp.x/ppu - cux/2, y: cuy/2 - lp.y/ppu}
  return hitAt(pv.x, pv.y)
```
`cux/cuy/ppu` 都是闭包变量，**外部读不到**（实测 ReferenceError）。
⇒ 只能用**黑盒反解**：扫屏幕格点，问 `__L2_HIT` 命中什么。

## 判据
① 扫出某个屏幕坐标命中 `TouchDrag28`（证明该区真的可点）
② 在该坐标真实拖动 ⇒ `touch_drag28` 变化
③ 阴性：别处拖动不变化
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
MODEL = os.environ.get('M', 'feiteliekaer_4')
PARAM = 'touch_drag28'
DRAW = 'TouchDrag28'


def jl(s, d=None):
    try:
        return json.loads(s) if isinstance(s, str) else (s if s is not None else d)
    except Exception:
        return d


def pv(pg, name=PARAM):
    return jl(pg.ev("(()=>{try{const c=window.__l2CoreRef();"
                    "const i=c.getParameterIndex('%s');"
                    "return JSON.stringify({v:i<0?null:+c.getParameterValueByIndex(i).toFixed(3)})}"
                    "catch(e){return JSON.stringify({err:String(e)})}}" % name), {}).get('v')


def scan(pg, step=8):
    """细网格扫 __L2_HIT，返回 {命中名: [(x,y), ...]}"""
    return jl(pg.ev("""(()=>{try{
      const w=document.querySelector('#l2wrap'); const r=w.getBoundingClientRect();
      const map={}; let n=0;
      for(let y=r.top+4; y<r.top+r.height-4; y+=%d){
        for(let x=r.left+4; x<r.left+r.width-4; x+=%d){
          let h=null; try{ h=window.__L2_HIT(x,y); }catch(e){}
          if(h){ n++; (map[h]=map[h]||[]).push([Math.round(x),Math.round(y)]); }
        }
      }
      const out={};
      for(const k of Object.keys(map)) out[k]={n:map[k].length, first:map[k][0]};
      return JSON.stringify({total:n, names:out, rect:[Math.round(r.left),Math.round(r.top),
        Math.round(r.width),Math.round(r.height)]});
    }catch(e){return JSON.stringify({err:String(e)})}})()""" % (step, step)), {})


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
    pg = cdp_helper.open_page(BASE + '?ship=' + MODEL, win=(1400, 1000), tag='scan')
    try:
        for _ in range(40):
            time.sleep(1.2)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
                break
        time.sleep(4.0)

        for grp in ('idle', 'idle17'):
            pg.ev("window.__l2play&&window.__l2play('idle')")
            time.sleep(0.8)
            pg.ev("window.__l2play&&window.__l2play('%s')" % grp)
            time.sleep(1.8)
            print()
            print('=== 组 %s：细网格扫描（步长 8px）===' % grp)
            s = scan(pg, 8)
            print('  画布 %s  总命中点 %s' % (s.get('rect'), s.get('total')))
            names = s.get('names') or {}
            for k in sorted(names, key=lambda x: -names[x]['n'])[:12]:
                print('    %-16s %4d 点  首点 %s' % (k, names[k]['n'], names[k]['first']))
            if DRAW in names:
                pt = names[DRAW]['first']
                print('  ★ %s 命中点 %s' % (DRAW, pt))
                b = pv(pg)
                drag(pg, pt[0], pt[1], 120)
                a = pv(pg)
                print('  拖动 +120：%s → %s  %s'
                      % (b, a, '★ 变了（分屏可拖）' if (isinstance(b, (int, float))
                         and isinstance(a, (int, float)) and abs(a - b) > 1e-3) else '没变'))
            else:
                print('  ✗ %s 在本组无命中点' % DRAW)
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
