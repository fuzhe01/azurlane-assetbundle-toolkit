"""验证 `__l2GetTouchPart()` 在空白处的返回值 —— 疑为空白分支的直接拦截者。

## 代码（index.html:14425-14430）
```js
try{
  if(typeof window.__l2GetTouchPart==='function'){
    _isTouchPart=(window.__l2GetTouchPart()>0);
  }
}catch(e){}
if(_isTouchPart) return;          // ★ 三位之一 ⇒ 不播 main
```

⚠️ 关键：`__l2GetTouchPart()` **不带坐标参数**，它是「当前鼠标悬停在哪」，
不是「点击点在哪」。若它读的是**上一次**指针位置或恒返回某值，空白点击就会被误拦。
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
    pg = cdp_helper.open_page(BASE + '?ship=' + MODEL, win=(1400, 1000), tag='tp')
    try:
        for _ in range(40):
            time.sleep(1.2)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
                break
        time.sleep(3.0)
        pg.ev("window.__l2play&&window.__l2play('idle')")
        time.sleep(1.5)

        print('=== __l2GetTouchPart 出口是否注册 ===')
        print('  typeof = %s' % pg.ev("typeof window.__l2GetTouchPart"))

        print()
        print('=== 在不同位置调用（看它是否随指针变化）===')
        box = jl(pg.ev("""(()=>{try{
          const w=document.querySelector('#l2wrap')||document.querySelector('canvas');
          const r=w.getBoundingClientRect();
          return JSON.stringify({l:Math.round(r.left),t:Math.round(r.top),
            w:Math.round(r.width),h:Math.round(r.height)});
        }catch(e){return JSON.stringify({err:String(e)})}})()"""), {})
        pts = []
        if box.get('w'):
            for fx, fy, nm in ((0.02, 0.02, '左上角'), (0.5, 0.5, '正中'),
                               (0.5, 0.35, '头部区'), (0.98, 0.98, '右下角')):
                pts.append((nm, int(box['l'] + box['w'] * fx), int(box['t'] + box['h'] * fy)))

        for nm, x, y in pts:
            # 先移动指针到该点（模拟 hover），再读
            pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': x, 'y': y})
            time.sleep(0.25)
            v = pg.ev("(()=>{try{return String(window.__l2GetTouchPart? window.__l2GetTouchPart():'no-fn')}catch(e){return 'ERR'}})()")
            lh = jl(pg.ev("(()=>{try{const r=(typeof localHit==='function')?localHit(%d,%d):null;"
                          "return JSON.stringify({hit:r})}catch(e){return JSON.stringify({err:String(e)})}})()"
                         % (x, y)), {})
            print('  %-6s (%4d,%4d)  __l2GetTouchPart()=%-6s  localHit=%s'
                  % (nm, x, y, str(v), json.dumps(lh, ensure_ascii=False)[:60]))

        print()
        print('=== 不移动指针，直接读（刚进页面时）===')
        print('  __l2GetTouchPart() = %s'
              % pg.ev("(()=>{try{return String(window.__l2GetTouchPart?window.__l2GetTouchPart():'no-fn')}catch(e){return 'ERR'}})()"))

        print()
        print('=== 源码里的实现（:6581 附近，供核对）===')
        r = pg.ev("""(()=>{try{
          return 'see index.html ~6581';
        }catch(e){return String(e)}})()""")
        print('  %s' % r)
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
