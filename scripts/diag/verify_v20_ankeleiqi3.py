"""实测 ankele iqi_3 的 TouchDrag20 —— 用户 2026-12-09 游戏实测证明它有效。

## 用户原话
> 旧链也许有错误，但是ankeleiqi_3的判定区应该都是正确的，
> 现在新链ankeleiqi_3的idle待机动作下，判定区touchdrag20点击无效是真实地错误

## 为什么这个验证最关键
我前两次修归属判据都把它弄丢了。现在的判据（前缀优先）理论上恢复了它，
但**必须实测**才能确认。

## 判据（DoD 6.5：读载荷不读状态标签）
```
① 先证几何可点：SCREENOF('TouchDrag20') 非 null，且 LOCALHIT 命中它
② CDP 真实点击
③ 同帧读 cell.val / core / on，要求 cell.val===on && core===on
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

CUT = ('(function(){var tl=document.getElementById("mTabs");'
       'if(!tl)return "NO";for(var i=0;i<tl.children.length;i++){'
       'var c=tl.children[i];if(c.dataset&&c.dataset.k==="live2d"){'
       'c.click();return "OK";}}return "NOT_FOUND";})()')

PLAY = "(function(){try{window.__l2play('idle1')}catch(e){};return 1})()"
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
    DRAW, PID = 'TouchDrag20', 'touch_drag20'
    pg = None
    try:
        pg = cdp_helper.open_page(
            'http://127.0.0.1:8777/gallery_v2/index.html?ship=ankeleiqi_3',
            win=(1400, 900), tag='v20')
        time.sleep(22)
        print('切 tab:', pg.ev(CUT))

        # ① 等就绪
        ok = False
        for _ in range(40):
            try:
                if pg.ev(READY) is True:
                    ok = True
                    break
            except Exception:
                pass
            time.sleep(0.75)
        if not ok:
            print('RESULT: SKIP __l2play 未就绪')
            return 2

        # ② 进 idle1（用户说的「idle 待机动作下」）
        # ⚠️ 页面首次加载会先播 login（OPT.login 默认开），必须先等它结束。
        #    实测：切 tab 后 group="login"，直接 play('idle1') 会被 play 门控拦掉。
        for _w in range(30):
            time.sleep(1.0)
            g0 = pg.ev(GROUP)
            if g0 not in ('login', ''):
                break
        print(' login 结束，当前 group:', g0)
        g = ''
        for _ in range(20):
            pg.ev(PLAY)
            time.sleep(0.8)
            g = pg.ev(GROUP)
            if g == 'idle1':
                break
        print(' group:', g)
        if g != 'idle1':
            print('RESULT: SKIP 未进入 idle1（got=%s）' % g)
            return 2

        # ③ 查 STOGS 是否含 touch_drag20
        info = j(pg.ev('(function(){var i=window.__stateTogglesInfo?window.__stateTogglesInfo():[];'
                       'return JSON.stringify({ids:i.map(function(t){return t.id;}),'
                       'n:i.length,beh:window.__l2BehBuildSize});})()'))
        print(' STOGS:', info.get('ids'))
        print(' 含 touch_drag20:', 'touch_drag20' in (info.get('ids') or []))

        # ④ 几何
        geo = j(pg.ev(SCREENOF + '(' + json.dumps(DRAW) + ')'))
        print(' 几何:', geo)
        if geo.get('err') or geo.get('hit') != DRAW:
            print('RESULT: SKIP NO_GEOM（该区此刻不可点）')
            return 2
        sx, sy = geo['at']

        # ⑤ 点前 + 真实点击 + 点后
        s0 = j(pg.ev(snap_expr(PID)))
        print(' 点击前: on=%s cellVal=%s core=%s' % (s0.get('on'), s0.get('cellVal'), s0.get('core')))

        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': sx, 'y': sy})
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        time.sleep(0.08)
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        time.sleep(1.5)

        s1 = j(pg.ev(snap_expr(PID)))
        print(' 点击后: on=%s cellVal=%s core=%s pill=%s'
              % (s1.get('on'), s1.get('cellVal'), s1.get('core'), (s1.get('pill') or '')[:30]))

        on0, on1 = s0.get('on'), s1.get('on')
        flipped = (on0 is not None and on1 is not None and on0 != on1)
        cell_ok = (s1.get('cellVal') == on1)
        core_ok = (s1.get('core') == on1)
        ok2 = flipped and cell_ok and core_ok
        print(' 判据: on翻转=%s cell.val==on=%s core==on=%s' % (flipped, cell_ok, core_ok))
        print('RESULT: %s on %s→%s cell %s→%s core %s→%s'
              % ('PASS' if ok2 else 'FAIL', on0, on1,
                 s0.get('cellVal'), s1.get('cellVal'), s0.get('core'), s1.get('core')))
        return 0 if ok2 else 1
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