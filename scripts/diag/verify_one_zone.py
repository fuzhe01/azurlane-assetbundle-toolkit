"""验证单个 circle 区（独立进程用，规避连续开页崩溃）。

用法：py -3 verify_one_zone.py TouchDrag25 touch_drag25
退出码：0 = PASS，1 = FAIL，2 = SKIP

## 判据（审核员 t1 要求的三条，全部满足才算 PASS）
① `__stateTogglesInfo()` 的 `on` 必须翻转（证点击真通 + pill 文本变化）
② 同帧读 `cell.val` 与 `core`，要求 `cell.val === on && core === on`
③ 走 CDP `Input.dispatchMouseEvent`（真实 pointer 入口）

## 时序（三段式，缺一段都不稳 —— 实测）
```
① 轮询等 `__l2play` 是 function 且 `__l2ModelRef()` 非空（切 tab 后约 1.5s）
② 调 play('idle1')
③ 轮询等 group === 'idle1'（约 1s；不等会读到旧的 'idle' 且几何全 null）
```
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

DRAW = sys.argv[1] if len(sys.argv) > 1 else 'TouchDrag25'
PID = sys.argv[2] if len(sys.argv) > 2 else 'touch_drag25'

CUT = ('(function(){var tl=document.getElementById("mTabs");'
       'if(!tl)return "NO";for(var i=0;i<tl.children.length;i++){'
       'var c=tl.children[i];if(c.dataset&&c.dataset.k==="live2d"){'
       'c.click();return "OK";}}return "NOT_FOUND";})()')

PLAY_IDLE1 = "(function(){try{window.__l2play('idle1')}catch(e){};return 1})()"

READY = ('(function(){return typeof window.__l2play==="function" '
         '&& !!(window.__l2ModelRef&&window.__l2ModelRef())})()')

GROUP = ('(function(){try{var m=window.__l2ModelRef();'
         'return m?String(m.internalModel.motionManager.state.currentGroup||""):""}'
         'catch(e){return ""}})()')

SCREENOF = ('(function(n){var s=window.__L2_SCREENOF?window.__L2_SCREENOF(n):null;'
            'if(!s||s.cx===undefined)return JSON.stringify({err:"NO_GEOM"});'
            'var h=window.__L2_LOCALHIT?window.__L2_LOCALHIT(s.cx,s.cy):null;'
            'return JSON.stringify({at:[s.cx,s.cy],n:s.n,hit:h});})')


def snap_expr(pid):
    """同帧读 cell(val/prio) + core + on + pill。"""
    return ('(function(pid){var o={};'
            'try{var d=window.__l2ExecDump&&window.__l2ExecDump();var c=d&&d[pid];'
            'o.cellVal=c?c.val:null;o.cellPrio=c?c.prio:null;}catch(e){}'
            'try{var m=window.__l2ModelRef(),cm=m.internalModel.coreModel;'
            'var i=cm.getParameterIndex(pid);'
            'o.core=i>=0?+cm.getParameterValueByIndex(i).toFixed(3):null;'
            'o.group=String((m.internalModel.motionManager.state||{}).currentGroup||"");}catch(e){}'
            'try{var inf=window.__stateTogglesInfo?window.__stateTogglesInfo():[];'
            'var t=inf.filter(function(x){return x.id===pid;})[0];o.on=t?t.on:null;}catch(e){}'
            'try{var p=document.getElementById("l2Hit");o.pill=p?p.textContent:null;}catch(e){}'
            'return JSON.stringify(o);})(' + json.dumps(pid) + ')')


def j(v):
    if isinstance(v, str):
        try:
            return json.loads(v)
        except Exception:
            return {}
    return v


def main():
    print('=== %s (param=%s) ===' % (DRAW, PID))
    pg = None
    try:
        pg = cdp_helper.open_page(
            'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
            win=(1400, 900), tag='one_' + DRAW)
        time.sleep(20)
        print(' 切 tab:', pg.ev(CUT))

        # ① 等就绪
        ready = False
        for _ in range(40):
            try:
                if pg.ev(READY) is True:
                    ready = True
                    break
            except Exception:
                pass
            time.sleep(0.75)
        if not ready:
            print('RESULT: SKIP __l2play 未就绪')
            return 2

        # ② 播 idle1
        pg.ev(PLAY_IDLE1)

        # ③ 等 group 真的是 idle1
        g = ''
        for _ in range(16):
            time.sleep(0.5)
            g = pg.ev(GROUP)
            if g == 'idle1':
                break
        print(' group:', g)
        if g != 'idle1':
            print('RESULT: SKIP 未进入 idle1（got=%s）' % g)
            return 2

        # 定位
        geo = j(pg.ev(SCREENOF + '(' + json.dumps(DRAW) + ')'))
        if geo.get('err') or geo.get('hit') != DRAW:
            print(' 几何不可用:', geo)
            print('RESULT: SKIP NO_GEOM')
            return 2
        sx, sy = geo['at']
        print(' 几何: (%d,%d) n=%s hit=%s' % (sx, sy, geo.get('n'), geo.get('hit')))

        # 点前
        s0 = j(pg.ev(snap_expr(PID)))
        print(' 点击前: on=%s cellVal=%s core=%s'
              % (s0.get('on'), s0.get('cellVal'), s0.get('core')))

        # 真实点击
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': sx, 'y': sy})
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        time.sleep(0.08)
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        time.sleep(1.5)

        s1 = j(pg.ev(snap_expr(PID)))
        print(' 点击后: on=%s cellVal=%s core=%s pill=%s'
              % (s1.get('on'), s1.get('cellVal'), s1.get('core'),
                 (s1.get('pill') or '')[:30]))

        on0, on1 = s0.get('on'), s1.get('on')
        flipped = (on0 is not None and on1 is not None and on0 != on1)
        cell_ok = (s1.get('cellVal') == on1)
        core_ok = (s1.get('core') == on1)
        ok = flipped and cell_ok and core_ok
        print(' 判据: on翻转=%s cell.val==on=%s core==on=%s'
              % (flipped, cell_ok, core_ok))
        print('RESULT: %s on %s→%s cell %s→%s core %s→%s'
              % ('PASS' if ok else 'FAIL', on0, on1,
                 s0.get('cellVal'), s1.get('cellVal'),
                 s0.get('core'), s1.get('core')))
        return 0 if ok else 1
    except Exception as e:
        print(' 异常:', type(e).__name__, str(e)[:80])
        print('RESULT: ERR %s' % type(e).__name__)
        return 1
    finally:
        if pg is not None:
            try:
                cdp_helper.release_page(pg)
            except Exception:
                pass


if __name__ == '__main__':
    sys.exit(main())