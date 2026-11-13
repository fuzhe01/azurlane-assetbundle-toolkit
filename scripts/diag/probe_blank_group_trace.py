"""查：点空白已进分支（pill 显示「空白 → main_N」）但组名没变成 main_N 的情况。

## 实测现象（verify_touchpart_negctl ①）
```
(0.02,0.02) → 组=main_1   pill=空白 → main_1     ✅
(0.98,0.02) → 组=main_3   pill=空白 → main_3     ✅
(0.02,0.98) → 组=idle     pill=空白 → main_3     ❌ pill 说播了，组名却是 idle
(0.98,0.98) → 组=idle     pill=空白 → main_3     ❌
```
⇒ `play('main_3')` 可能返回 true（所以写了 pill），但随后立刻被某处切回 idle
⇒ 或者读组名时刚好在动作结束/被打断的瞬间

## 本探针：逐帧追踪组名变化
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
MODEL = os.environ.get('M', 'feiteliekaer_4')


def jl(s, d=None):
    try:
        return json.loads(s) if isinstance(s, str) else (s if s is not None else d)
    except Exception:
        return d


def main():
    pg = cdp_helper.open_page(BASE + '?ship=' + MODEL, win=(1400, 1000), tag='gt')
    try:
        for _ in range(40):
            time.sleep(1.2)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
                break
        time.sleep(3.0)
        pg.ev("window.__l2play&&window.__l2play('idle')")
        time.sleep(1.5)

        box = jl(pg.ev("""(()=>{const w=document.querySelector('#l2wrap')||document.querySelector('canvas');
          const r=w.getBoundingClientRect();
          return JSON.stringify({l:Math.round(r.left),t:Math.round(r.top),
            w:Math.round(r.width),h:Math.round(r.height)})})()"""), {})

        # 在页面里装高频组名采样器
        pg.ev("""(()=>{window.__gt=[];if(window.__gtT)clearInterval(window.__gtT);
          window.__gtT=setInterval(()=>{try{
            const d=window.__l2Type10Dbg?window.__l2Type10Dbg():null;
            window.__gt.push({t:Math.round(performance.now()),
                              g:d?String(d.group||''):'?'});
            if(window.__gt.length>600) clearInterval(window.__gtT);
          }catch(e){}},40);return 'ok'})()""")

        for name, fx, fy in (('左下角', 0.02, 0.98), ('右下角', 0.98, 0.98),
                             ('左上角', 0.02, 0.02)):
            x = int(box['l'] + box['w'] * fx)
            y = int(box['t'] + box['h'] * fy)
            pg.ev("window.__l2play&&window.__l2play('idle')")
            time.sleep(0.9)
            pg.ev("window.__gt=[]")
            print()
            print('=== %s (%d,%d) ===' % (name, x, y))
            # 先看点击前 localHit / GetTouchPart
            pre = pg.ev("""(()=>{try{
              window.__l2SetPointer(%d,%d);
              const lh=(typeof localHit==='function')?localHit(%d,%d):null;
              return JSON.stringify({localHit:lh,
                touchPart:String(window.__l2GetTouchPart?window.__l2GetTouchPart():'?')});
            }catch(e){return JSON.stringify({err:String(e)})}})()""" % (x, y, x, y))
            print('  点击前: %s' % str(pre)[:150])

            pg.cmd('Input.dispatchMouseEvent',
                   {'type': 'mousePressed', 'x': x, 'y': y, 'button': 'left',
                    'clickCount': 1, 'buttons': 1})
            time.sleep(0.05)
            pg.cmd('Input.dispatchMouseEvent',
                   {'type': 'mouseReleased', 'x': x, 'y': y, 'button': 'left',
                    'clickCount': 1, 'buttons': 1})
            time.sleep(2.0)

            tr = jl(pg.ev("JSON.stringify(window.__gt||[])"), [])
            # 只打印组名变化的帧
            prev = None
            shown = 0
            for s in tr:
                g = s.get('g')
                if g != prev:
                    print('    t=%-6s 组=%s' % (s.get('t'), g))
                    prev = g
                    shown += 1
                    if shown > 12:
                        print('    ...（共 %d 帧，%d 次变化）' % (len(tr), shown))
                        break
            if not tr:
                print('    （无采样）')

            # pill 与最终组
            print('    pill: %s' % pg.ev("(()=>{const p=document.getElementById('l2Hit');"
                                          "return p?(p.textContent||''):''})()"))
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
