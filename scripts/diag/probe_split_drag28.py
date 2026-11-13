"""实测 `feiteliekaer_4` 的 `TouchDrag28`（分屏线）能否被拖动。

## 用户描述（关键背景）
「idle17 应该有可拖动的分屏线，拖动分屏线可以控制画面中分屏线左右两侧画面的占比和大小」
「必须缩小画面才能看到分屏出的右面画面，以及分屏线拖动无效」

## 已确证的数据
```
TouchDrag28  { kind:'drag', param:'touch_drag28', dragAxis:'x',
               range:[-30,30], offset_x:-50, start_value:-30, revert:-1,
               parts_data:{parts:[-30,0,30]}, id:40314328 }
idle17 播放时  touch_drag28 = -30（左侧极值）, Param75 = 30, ParamBox2 = 17
```
⇒ 分屏参数是 `touch_drag28`（不是 Param75——后者由 motion 曲线设成固定值 30）
⇒ `-30` 把画面推到一侧，符合"必须缩小才能看到右半边"

## 本探针
① 用**真实鼠标**水平拖动（不用 `__l2Areas`，那个出口不存在，之前的探针是假结果）
② 逐帧观察 `touch_drag28` 是否变化
③ 若变化 ⇒ 拖动有效，问题在别处（如画面越界）；若不变 ⇒ 拖动路径没接上
"""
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


def jl(s, d=None):
    try:
        return json.loads(s) if isinstance(s, str) else (s if s is not None else d)
    except Exception:
        return d


def pv(pg, name=PARAM):
    return jl(pg.ev("(()=>{try{const c=window.__l2CoreRef();"
                    "const i=c.getParameterIndex('%s');"
                    "return JSON.stringify({v:i<0?null:+c.getParameterValueByIndex(i).toFixed(3),"
                    "i:i})}catch(e){return JSON.stringify({err:String(e)})}})()" % name), {})


def drag(pg, x, y, dx, steps=20, step_ms=20):
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mousePressed', 'x': x, 'y': y, 'button': 'left',
            'clickCount': 1, 'buttons': 1})
    time.sleep(0.06)
    for k in range(1, steps + 1):
        pg.cmd('Input.dispatchMouseEvent',
               {'type': 'mouseMoved', 'x': x + dx * k // steps, 'y': y,
                'button': 'left', 'buttons': 1})
        time.sleep(step_ms / 1000.0)
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mouseReleased', 'x': x + dx, 'y': y, 'button': 'left',
            'clickCount': 1, 'buttons': 1})
    time.sleep(0.8)


def main():
    pg = cdp_helper.open_page(BASE + '?ship=' + MODEL, win=(1400, 1000), tag='d28')
    try:
        for _ in range(40):
            time.sleep(1.2)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
                break
        time.sleep(3.0)

        box = jl(pg.ev("""(()=>{const w=document.querySelector('#l2wrap');
            const r=w.getBoundingClientRect();
            return JSON.stringify({l:Math.round(r.left),t:Math.round(r.top),
              w:Math.round(r.width),h:Math.round(r.height)})})()"""), {})
        print('画布: %s' % json.dumps(box, ensure_ascii=False))
        L, T, W, H = box['l'], box['t'], box['w'], box['h']

        for grp in ('idle17', 'idle'):
            pg.ev("window.__l2play&&window.__l2play('idle')")
            time.sleep(0.8)
            pg.ev("window.__l2play&&window.__l2play('%s')" % grp)
            time.sleep(1.6)
            print()
            print('=== 组 %s ===' % grp)
            print('  拖动前 touch_drag28 = %s' % pv(pg))

            for label, fx, fy, dx in (
                    ('中心→右+200', 0.5, 0.5, 200),
                    ('中心→左-200', 0.5, 0.5, -200),
                    ('上部→右+200', 0.5, 0.3, 200),
            ):
                x = L + int(W * fx)
                y = T + int(H * fy)
                before = pv(pg)
                drag(pg, x, y, dx)
                after = pv(pg)
                changed = (before.get('v') is not None and after.get('v') is not None
                           and abs(after['v'] - before['v']) > 1e-3)
                print('  %-14s (%d,%d)+%+d  %s → %s  %s'
                      % (label, x, y, dx, before.get('v'), after.get('v'),
                         '★ 变了' if changed else '没变'))
                # 复位
                pg.ev("window.__l2play&&window.__l2play('%s')" % grp)
                time.sleep(1.2)
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
