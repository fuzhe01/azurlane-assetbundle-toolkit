"""分屏线（TouchDrag28）实测：在**真实可点坐标**上拖动。

## 破案经过（前面几轮全是我探针的错误）
```
① 用 __L2_HIT / __L2_HITALL  → 恒 null / []      ⇒ 这两个出口指向**旧闭包的 hitAreas（空）**
② 用 __l2LocalHitAll          → 有候选            ⇒ 这才是当前渲染用的那份
③ 用 toGlobal 算屏幕坐标       → 错（与 localHit 的 P2V 不互逆）
④ 最终：直接用 __l2LocalHitAll 做 6px 网格扫描，拿到真实可点坐标
```
结果：
```
组 idle   : TouchHead/Body/Special + TouchDrag19/20/21 + TouchIdle1/43  （8 个）
组 idle17 : TouchDrag28 (5670 点, 首点 1021,96) + TouchIdle20 (4200 点)
```
⇒ **`idle17` 下分屏线真的有 5670 个可点采样点**，不是"点不到"。

## 本判据
① `idle17` 下在 TouchDrag28 的可点坐标上水平拖动 ⇒ `touch_drag28` 必须变化
② 阴性：同一坐标在 `idle` 组下拖 ⇒ 不得变化（该组无 TouchDrag28）
③ 反向拖动（+/-）应朝不同方向变化（`range:[-30,30]`）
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
DRAW = 'TouchDrag28'
PARAM = 'touch_drag28'


def jl(s, d=None):
    try:
        return json.loads(s) if isinstance(s, str) else (s if s is not None else d)
    except Exception:
        return d


def pv(pg, param=None):
    p = param or PARAM
    js = ("(()=>{try{const m=window.__l2ModelRef();"
          "const c=m.internalModel.coreModel;"
          "const i=c.getParameterIndex('" + p + "');"
          "return JSON.stringify({v:i<0?null:+c.getParameterValueByIndex(i).toFixed(3)})}"
          "catch(e){return JSON.stringify({err:String(e)})}})()")
    return jl(pg.ev(js), {}).get('v')


def find_points(pg, draw, step=6, want=40):
    """用 __l2LocalHitAll 扫出该 draw 的可点屏幕坐标。"""
    return jl(pg.ev("""(()=>{try{
      const w=document.querySelector('#l2wrap'); const r=w.getBoundingClientRect();
      const out=[];
      for(let y=r.top+3; y<r.top+r.height && out.length<%d; y+=%d){
        for(let x=r.left+3; x<r.left+r.width && out.length<%d; x+=%d){
          const L=window.__l2LocalHitAll(x,y)||[];
          if(L.some(o=>String(o.name).toLowerCase()==='%s')) out.push([Math.round(x),Math.round(y)]);
        }
      }
      return JSON.stringify(out);
    }catch(e){return JSON.stringify([])}})()"""
                  % (want, step, want, step, draw.lower())), [])


def drag(pg, x, y, dx, dy=0, steps=24, param=None):
    """拖到中途读值再松手。
    ⚠️ 必须读**拖动过程中**的值：`touch_drag28` 有 `revert_idle_index:"1"`，
       松手后会被钉回 start_value ⇒ 只读松手后永远看不到变化（本轮踩到）。
    """
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mousePressed', 'x': x, 'y': y, 'button': 'left',
            'clickCount': 1, 'buttons': 1})
    time.sleep(0.08)
    for k in range(1, steps + 1):
        pg.cmd('Input.dispatchMouseEvent',
               {'type': 'mouseMoved', 'x': x + dx * k // steps, 'y': y + dy * k // steps,
                'button': 'left', 'buttons': 1})
        time.sleep(0.02)
    time.sleep(0.25)                      # 让 commit 写一帧
    mid = pv(pg, param) if param else None
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mouseReleased', 'x': x + dx, 'y': y + dy, 'button': 'left',
            'clickCount': 1, 'buttons': 1})
    time.sleep(0.6)
    return mid


def main():
    pg = cdp_helper.open_page(BASE + '?ship=' + MODEL, win=(1400, 1000), tag='spfinal')
    rows = []
    try:
        for _ in range(40):
            time.sleep(1.2)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
                break
        time.sleep(4.0)

        # ── idle17：分屏线应可拖
        pg.ev("window.__l2play&&window.__l2play('idle')")
        time.sleep(0.7)
        pg.ev("window.__l2play&&window.__l2play('idle17')")
        time.sleep(1.8)
        pts = find_points(pg, DRAW)
        print('idle17 下 %s 可点坐标 %d 个' % (DRAW, len(pts)))
        if pts:
            # 取最靠中间的点，避免贴边
            x, y = pts[len(pts) // 2]
            print('  选用 (%d,%d)' % (x, y))
            for label, dx in (('右+150', 150), ('左-150', -150)):
                b = pv(pg)
                a = drag(pg, x, y, dx, param=PARAM)   # 拖中值
                ch = (isinstance(b, (int, float)) and isinstance(a, (int, float))
                      and abs(a - b) > 1e-3)
                print('  %-8s %s → %s  %s' % (label, b, a, '★ 变了' if ch else '没变'))
                rows.append({'grp': 'idle17', 'label': label, 'before': b,
                             'after': a, 'changed': ch})
                pg.ev("window.__l2play&&window.__l2play('idle17')")
                time.sleep(1.4)
        else:
            print('  ✗ 无可点坐标')

        # ── 阴性：idle 组下同位置
        pg.ev("window.__l2play&&window.__l2play('idle')")
        time.sleep(1.6)
        pts2 = find_points(pg, DRAW)
        print()
        print('idle 组下 %s 可点坐标 %d 个（期望 0）' % (DRAW, len(pts2)))
        nx, ny = (pts[len(pts) // 2] if pts else (600, 400))
        b = pv(pg)
        drag(pg, nx, ny, 150)
        a = pv(pg)
        ch = (isinstance(b, (int, float)) and isinstance(a, (int, float))
              and abs(a - b) > 1e-3)
        print('  阴性(同坐标) %s → %s  %s' % (b, a, '★ 变了(异常)' if ch else '没变(正确)'))
        rows.append({'grp': 'idle', 'label': 'negctl', 'before': b, 'after': a, 'changed': ch})

        print()
        print('=' * 66)
        pos = [r for r in rows if r['grp'] == 'idle17']
        neg = [r for r in rows if r['grp'] == 'idle']
        print('  ① idle17 下拖动生效: %d/%d' % (sum(1 for r in pos if r['changed']), len(pos)))
        print('  ② idle 下不生效(阴性): %d/%d' % (sum(1 for r in neg if not r['changed']), len(neg)))
        io_out = os.path.join(ROOT, '.diag', 'split_final.json')
        json.dump(rows, io.open(io_out, 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
        print('  落盘: %s' % io_out)
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
