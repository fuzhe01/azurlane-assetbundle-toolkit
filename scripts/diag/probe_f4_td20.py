"""TD20/21 实测：按住 0.3s 到底会不会播？播什么？

## 真源要求（live2ddrag.lua:1006-1021，DRAG_TIME_ACTION=1）
```lua
if slot0._active then                                    -- 按住
    if num and |parameterValue - num| < |num|*0.25 then  -- 参数接近 num
        triggerActionTime += Time.deltaTime
        if time < triggerActionTime and not l2dIsPlaying then  -- 到点
            onEventCallback(EVENT_ACTION_APPLY)          -- 播
```
数据：`{action:"touch_drag20", num:1, time:0.3, type:1}`、`range:[0,1]`、`drag_direct:1`

⇒ 若 `rangeAbs=0`、`dragDirect=1`，`num=1` 在 `range=[0,1]` 内合法。
⇒ 页面 `_type1Judge` 需要：①参数≈num ②按住时长 ≥ time。

## 本探针做三件事（都走产品入口）
① 读该 draw 的 `__l2ActionFor` 返回（type/num/time/param 是否都在）
② 用 `__l2FireTrigger(draw, heldMs)` 传不同 heldMs，看门槛
③ 用**真实鼠标**按住 0.5s 再抬起，看播放组变化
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


def jl(s, d=None):
    try:
        return json.loads(s) if isinstance(s, str) else (s if s is not None else d)
    except Exception:
        return d


def group(pg):
    # 用产品自带出口 `__l2Type10Dbg()` 的 group 字段（它无条件定义，且读的是 mm.state）
    r = pg.ev("(()=>{try{"
              "const d=(typeof window.__l2Type10Dbg==='function')?window.__l2Type10Dbg():null;"
              "return d&&d.group!==undefined? String(d.group):'(no exit)'}catch(e){return 'ERR'}})()")
    return str(r or '')


def main():
    pg = cdp_helper.open_page(BASE + '?ship=' + MODEL, win=(1400, 1000), tag='f4t20')
    try:
        for _ in range(40):
            time.sleep(1.2)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
                break
        time.sleep(3.0)

        for draw in ('TouchDrag20', 'TouchDrag21'):
            print('=' * 88)
            print('### %s' % draw)

            am = jl(pg.ev("window.__l2ActionFor? window.__l2ActionFor('%s') : null" % draw), {})
            print('  __l2ActionFor → %s' % json.dumps(am, ensure_ascii=False)[:300])

            # 该 draw 的全部行
            rows = jl(pg.ev("""(()=>{try{
              const d=%r.toLowerCase();
              return JSON.stringify(((window.__l2Rows&&window.__l2Rows())||[])
                .filter(r=>String(r.draw||'').toLowerCase()===d));
            }catch(e){return JSON.stringify({err:String(e)})}})()""" % draw), [])
            for r in (rows if isinstance(rows, list) else []):
                print('  行: kind=%-7s type=%-4s param=%-8s action=%-14s num=%-5s time=%-5s at=%s'
                      % (r.get('kind'), r.get('type'), r.get('param'),
                         r.get('action'), r.get('num'), r.get('time'),
                         json.dumps(r.get('at') or {}, ensure_ascii=False)[:80]))

            # ② heldMs 门槛
            print('  --- __l2FireTrigger 门槛测试 ---')
            pg.ev("window.__l2play&&window.__l2play('idle')")
            time.sleep(1.2)
            for held in (0, 100, 400, 2000):
                g0 = group(pg)
                r = pg.ev("window.__l2FireTrigger? window.__l2FireTrigger('%s', %d) : 'NO_ENTRY'"
                          % (draw, held))
                time.sleep(0.6)
                g1 = group(pg)
                print('    heldMs=%-5d → %-8s  组: %s → %s'
                      % (held, str(r)[:90], g0, g1))
                pg.ev("window.__l2play&&window.__l2play('idle')")
                time.sleep(0.8)

            # ③ 真实鼠标按住 0.5s
            print('  --- 真实鼠标按住 0.5s ---')
            so = jl(pg.ev("""(()=>{try{
              const a=(window.__l2Areas&&window.__l2Areas())||[];
              const w=%r.toLowerCase();
              const x=a.find(o=>String(o.draw||o.name||'').toLowerCase()===w);
              return JSON.stringify(x? {cx:x.cx,cy:x.cy} : {err:'no area'});
            }catch(e){return JSON.stringify({err:String(e)})}})()""" % draw), {})
            print('    区中心: %s' % json.dumps(so, ensure_ascii=False))
            if so.get('cx') is not None:
                x, y = so['cx'], so['cy']
                g0 = group(pg)
                pg.cmd('Input.dispatchMouseEvent',
                       {'type': 'mousePressed', 'x': x, 'y': y, 'button': 'left',
                        'clickCount': 1, 'buttons': 1})
                time.sleep(0.55)                       # 超过 time=0.3
                gmid = group(pg)
                pg.cmd('Input.dispatchMouseEvent',
                       {'type': 'mouseReleased', 'x': x, 'y': y, 'button': 'left',
                        'clickCount': 1, 'buttons': 1})
                time.sleep(1.0)
                g1 = group(pg)
                print('    按住中组: %s  抬起后组: %s（起始 %s）' % (gmid, g1, g0))
                print('    ⇒ %s' % ('有反应（组变了）' if (gmid != g0 or g1 != g0) else '★ 无反应'))
            print()
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
