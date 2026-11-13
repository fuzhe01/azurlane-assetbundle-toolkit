"""feiteliekaer_4 点空白到底播不播 main_*：直接调产品出口验证。

## 已查实
- 空白分支已实现（index.html:14404-14456）
- 组名在播 idle 后是严格 'idle' ⇒ 门是放行的
- mainIdleGroups() 读 `definitions` 里的 main_N，用 wordsOf 的 cap 过滤

## 本探针
① 读 `__l2IdleAutoDiag()`（L2428-2440，含 pool / fired / why）
② 直接调 `__l2play('main_1')` 看能不能播（验证组存在且可播）
③ 模拟一次点空白（在模型外的空白坐标按下抬起），看组名变化 + pill 文案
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


def gname(pg):
    return str(pg.ev("(()=>{try{const d=(typeof window.__l2Type10Dbg==='function')"
                     "?window.__l2Type10Dbg():null;"
                     "return d?String(d.group||''):'?'}catch(e){return 'ERR'}})()") or '')


def pill(pg):
    return str(pg.ev("(()=>{const p=document.getElementById('l2Hit');"
                     "return p?(p.textContent||''):''})()") or '')


def main():
    pg = cdp_helper.open_page(BASE + '?ship=' + MODEL, win=(1400, 1000), tag='blank')
    try:
        for _ in range(40):
            time.sleep(1.2)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
                break
        time.sleep(3.0)

        print('=== ① 自动播诊断（__l2IdleAutoDiag）===')
        d = jl(pg.ev("(()=>{try{return JSON.stringify("
                     "(typeof window.__l2IdleAutoDiag==='function')"
                     "?window.__l2IdleAutoDiag():{no_exit:true})}catch(e){"
                     "return JSON.stringify({err:String(e)})}})()"), {})
        print('  %s' % json.dumps(d, ensure_ascii=False)[:600])

        print()
        print('=== ② 直接播 main_N（验证组是否存在/可播）===')
        for g in ('main_1', 'main_2', 'main_3'):
            pg.ev("window.__l2play&&window.__l2play('idle')")
            time.sleep(0.8)
            g0 = gname(pg)
            r = pg.ev("window.__l2play? String(window.__l2play('%s')) : 'NO_ENTRY'" % g)
            time.sleep(0.9)
            g1 = gname(pg)
            print('  %s → ret=%-6s 组: %s → %s  %s'
                  % (g, str(r)[:6], g0, g1, 'OK' if g1 == g else '× 未播'))

        print()
        print('=== ③ 真实点空白（画布左上角空白）===')
        pg.ev("window.__l2play&&window.__l2play('idle')")
        time.sleep(1.5)
        # 取 wrap 的边界，挑一个远离模型中心的角落
        box = jl(pg.ev("""(()=>{try{
          const w=document.querySelector('#l2wrap')||document.querySelector('canvas');
          if(!w) return JSON.stringify({err:'no wrap'});
          const r=w.getBoundingClientRect();
          return JSON.stringify({x:Math.round(r.left+8), y:Math.round(r.top+8),
                                 r:[Math.round(r.left),Math.round(r.top),
                                    Math.round(r.width),Math.round(r.height)]});
        }catch(e){return JSON.stringify({err:String(e)})}})()"""), {})
        print('  画布角: %s' % json.dumps(box, ensure_ascii=False))
        if box.get('x') is not None:
            g0 = gname(pg)
            x, y = box['x'], box['y']
            pg.cmd('Input.dispatchMouseEvent',
                   {'type': 'mousePressed', 'x': x, 'y': y, 'button': 'left',
                    'clickCount': 1, 'buttons': 1})
            time.sleep(0.06)
            pg.cmd('Input.dispatchMouseEvent',
                   {'type': 'mouseReleased', 'x': x, 'y': y, 'button': 'left',
                    'clickCount': 1, 'buttons': 1})
            time.sleep(1.0)
            g1 = gname(pg)
            print('  组: %s → %s' % (g0, g1))
            print('  pill：%s' % pill(pg))
            print('  ⇒ %s' % ('播了 main_*（OK）' if g1.startswith('main')
                              else ('组没变（%s）' % g1)))
            # 再点 6 次看是否随机
            got = set()
            for _ in range(6):
                pg.ev("window.__l2play&&window.__l2play('idle')")
                time.sleep(0.7)
                pg.cmd('Input.dispatchMouseEvent',
                       {'type': 'mousePressed', 'x': x, 'y': y, 'button': 'left',
                        'clickCount': 1, 'buttons': 1})
                time.sleep(0.05)
                pg.cmd('Input.dispatchMouseEvent',
                       {'type': 'mouseReleased', 'x': x, 'y': y, 'button': 'left',
                        'clickCount': 1, 'buttons': 1})
                time.sleep(0.9)
                g = gname(pg)
                got.add(g)
            print('  连点 6 次的组集合：%s' % sorted(got))
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
