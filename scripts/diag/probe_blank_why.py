"""定位：点空白为什么没进 `if(!name)` 分支。

## 已确证
- 池子有内容：pool = [main_2, main_1, main_3]
- main_N 可播：play('main_1') → 组变成 main_1
- 真实点空白：组没变，pill 仍是默认文案「点击角色部位可触发对应动作」

⇒ 说明**根本没执行到** index.html:14404 的 `if(!name){ ... }`
   ⇒ 要么 `name` 有值（判定为命中某区）
   ⇒ 要么在到达 L14404 之前就 return 了

## 本探针
① 读 `localHit(x,y)` 在空白坐标返回什么
② 用产品诊断出口看点击链路走到哪一步（__l2ClickRule / __l2NoArea / pill）
③ 逐行对照：L14010 的 clickArmed 门、L14062 stateFind、L14078 costumeHitAt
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
    pg = cdp_helper.open_page(BASE + '?ship=' + MODEL, win=(1400, 1000), tag='blank2')
    try:
        for _ in range(40):
            time.sleep(1.2)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
                break
        time.sleep(3.0)
        pg.ev("window.__l2play&&window.__l2play('idle')")
        time.sleep(1.5)

        # 画布角坐标
        box = jl(pg.ev("""(()=>{try{
          const w=document.querySelector('#l2wrap')||document.querySelector('canvas');
          const r=w.getBoundingClientRect();
          return JSON.stringify({l:Math.round(r.left),t:Math.round(r.top),
            w:Math.round(r.width),h:Math.round(r.height)});
        }catch(e){return JSON.stringify({err:String(e)})}})()"""), {})
        print('画布: %s' % json.dumps(box, ensure_ascii=False))

        # 多点采样：看 localHit 在不同位置返回什么
        print()
        print('=== localHit 采样（找真正「空」的位置）===')
        pts = []
        if box.get('w'):
            for fx, fy, name in ((0.02, 0.02, '左上角'), (0.98, 0.02, '右上角'),
                                 (0.02, 0.98, '左下角'), (0.98, 0.98, '右下角'),
                                 (0.5, 0.02, '上中'), (0.5, 0.98, '下中'),
                                 (0.02, 0.5, '左中'), (0.98, 0.5, '右中')):
                pts.append((name, int(box['l'] + box['w'] * fx), int(box['t'] + box['h'] * fy)))
        for name, x, y in pts:
            r = jl(pg.ev("""(()=>{try{
              const f=window.__l2LocalHitAll||window.__l2LocalHit||null;
              const r=(typeof localHit==='function')?localHit(%d,%d):null;
              return JSON.stringify({hit:r});
            }catch(e){return JSON.stringify({err:String(e)})}})()""" % (x, y)), {})
            print('  %-6s (%4d,%4d) → %s' % (name, x, y, json.dumps(r, ensure_ascii=False)[:100]))

        # 用产品出口做一次点击，看链路标记
        print()
        print('=== 点左上角，看链路标记 ===')
        if pts:
            name, x, y = pts[0]
            pg.ev("try{ window.__l2ClickRule=null; window.__l2ArmedBlocked=0; "
                  "window.__l2Deferred=0; }catch(e){}")
            pg.cmd('Input.dispatchMouseEvent',
                   {'type': 'mousePressed', 'x': x, 'y': y, 'button': 'left',
                    'clickCount': 1, 'buttons': 1})
            time.sleep(0.06)
            pg.cmd('Input.dispatchMouseEvent',
                   {'type': 'mouseReleased', 'x': x, 'y': y, 'button': 'left',
                    'clickCount': 1, 'buttons': 1})
            time.sleep(0.9)
            d = jl(pg.ev("""(()=>{try{return JSON.stringify({
              clickRule:window.__l2ClickRule||null,
              armedBlocked:window.__l2ArmedBlocked||0,
              deferred:window.__l2Deferred||0,
              pill:(document.getElementById('l2Hit')||{}).textContent||'',
              idleAuto:(typeof window.__l2IdleAutoDiag==='function')
                       ?window.__l2IdleAutoDiag():null
            })}catch(e){return JSON.stringify({err:String(e)})}})()"""), {})
            print('  %s' % json.dumps(d, ensure_ascii=False)[:700])

        # 直接把 name 置空验证空白分支本身是否可用（绕过 localHit）
        print()
        print('=== 直接验证空白分支：临时把 localHit 改成返回 null ===')
        r = pg.ev("""(()=>{try{
          const g0=(function(){try{const d=window.__l2Type10Dbg();return String(d.group||'')}catch(e){return '?'}})();
          return JSON.stringify({before:g0, note:'需在页面内改 localHit，探针不做'});
        }catch(e){return JSON.stringify({err:String(e)})}})()""")
        print('  %s' % str(r)[:200])
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
