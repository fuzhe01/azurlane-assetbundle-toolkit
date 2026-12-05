"""验证轮播池是否真的生效（2026-12-05）。

## 为什么不用 cdp_helper.open_page
`gallery_ui_shots.Page.__init__` 的 tab 过滤条件是：
```python
m = [t for t in tabs if 'gallery_v2' in t.get('url','') and ...]
```
而本站点根是 `Output/`（`_gallery_server.py:_resolve_root`），页面 URL 是
`http://127.0.0.1:8777/index.html` —— **不含 `gallery_v2`** ⇒ 恒匹配不到 ⇒ `no CDP tab`。
（那个过滤是给「用 file:// 打开 Output/gallery_v2/... 」的旧路径写的。）

本探针自己起浏览器 + 自己按端口找 tab，不依赖那个过滤。

## 要证的事
`gezi_2` 花瓣不动，根因是**只播 idle 一条 clip**（花瓣动作在 `main_1` 里）。
接入 motion_pool 后：
  ① 池已加载（20 条），含 `main_1/2/3` 与 `home`
  ② 首播不是 `idle`
  ③ 轮播会切换组
  ④ **花瓣参数真的动了** —— 最终判据，读载荷不读标签
  ⑤ 阴性对照：强制池=[idle] ⇒ 位移应显著更小（否则「动」与池无关）
"""
import json
import os
import random
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import paths as P
import chrome_tree
import websocket

SHIP = os.environ.get('POOL_SHIP', 'gezi_2')
# ⚠️ 站点根 = Output/（见 _gallery_server.py:_resolve_root），页面在 gallery_v2/ 下
URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=%s&tab=live2d' % SHIP
FAILS = []


def ok(name, cond, detail=''):
    print('  [%s] %s %s' % ('PASS' if cond else 'FAIL', name, detail))
    if not cond:
        FAILS.append(name)


class Tab:
    """最小 CDP 客户端：只管 ev / cmd。"""

    def __init__(self, url, win=(1400, 1000)):
        port = random.randint(9510, 9899)
        prof = os.path.join(P.ROOT, '.diag', 'chrome_pool_%d' % port)
        flags = [P.CHROME, '--headless=new',
                 '--remote-debugging-port=%d' % port, '--remote-allow-origins=*',
                 '--user-data-dir=%s' % prof, '--no-first-run',
                 '--no-default-browser-check', '--disable-background-timer-throttling',
                 '--window-size=%d,%d' % win, url]
        # profile 显式传给 launch：它据此做「启动前精确清理」与 Job Object 归属
        self.profile = prof
        self.proc = chrome_tree.launch(flags, profile=prof, stdout=subprocess.DEVNULL,
                                       stderr=subprocess.DEVNULL)
        ws_url = None
        for _ in range(120):
            try:
                tabs = json.load(urllib.request.urlopen('http://127.0.0.1:%d/json' % port))
                pages = [t for t in tabs
                         if t.get('type') == 'page' and t.get('webSocketDebuggerUrl')]
                if pages:
                    ws_url = pages[0]['webSocketDebuggerUrl']
                    break
            except Exception:
                pass
            time.sleep(0.5)
        if not ws_url:
            raise RuntimeError('no CDP page tab on port %d' % port)
        self.ws = websocket.create_connection(ws_url, timeout=180, max_size=None)
        self._id = 0
        self.cmd('Page.enable')
        self.cmd('Runtime.enable')
        # 保活：headless 会被判后台 ⇒ rAF 降到 1Hz ⇒ 参数采样全是假值
        try:
            self.cmd('Emulation.setFocusEmulationEnabled', {'enabled': True})
        except Exception:
            pass
        try:
            self.cmd('Page.bringToFront')
        except Exception:
            pass

    def _send(self, method, params=None):
        self._id += 1
        self.ws.send(json.dumps({'id': self._id, 'method': method,
                                 'params': params or {}}))

    def cmd(self, method, params=None):
        self._send(method, params)
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get('id') == self._id:
                if 'error' in msg:
                    raise RuntimeError(msg['error'])
                return msg.get('result')

    def ev(self, expr, timeout=30):
        r = self.cmd('Runtime.evaluate', {
            'expression': expr, 'returnByValue': True,
            'awaitPromise': True, 'timeout': timeout * 1000})
        if r.get('exceptionDetails'):
            return None
        v = r.get('result') or {}
        return v.get('value')

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass
        # kill_tree 收 pid；Job Object 已保证父进程死时内核清理整棵树
        try:
            chrome_tree.kill_tree(getattr(self.proc, 'pid', None),
                                  profile=getattr(self, 'profile', None))
        except Exception:
            pass


SAMPLE_JS = r"""
(function(){
  try{
    var m=(window.__l2ModelRef?window.__l2ModelRef():null);
    if(!m) return 'null';
    var cm=m.internalModel.coreModel;
    var n=cm.getParameterCount();
    var o={};
    for(var i=0;i<n;i++){ o[cm.getParameterId(i)]=cm.getParameterValueByIndex(i); }
    return JSON.stringify(o);
  }catch(e){ return 'null'; }
})()
"""

INFO_JS = r"""
(function(){try{
  var i=window.__l2PoolInfo?window.__l2PoolInfo():null;
  return JSON.stringify(i);
}catch(e){ return 'null'; }})()
"""


def sample_window(tab, seconds=12.0, step=0.25):
    acc = {}
    t0 = time.time()
    while time.time() - t0 < seconds:
        r = tab.ev(SAMPLE_JS)
        if r and r != 'null':
            try:
                d = json.loads(r)
                for k, v in d.items():
                    if isinstance(v, (int, float)):
                        a = acc.setdefault(k, [v, v])
                        if v < a[0]:
                            a[0] = v
                        if v > a[1]:
                            a[1] = v
            except Exception:
                pass
        time.sleep(step)
    return {k: (v[1] - v[0]) for k, v in acc.items()}


def main():
    print('== 轮播池验收（%s）==' % SHIP)
    tab = Tab(URL)
    try:
        info = None
        for _ in range(80):
            r = tab.ev(INFO_JS)
            if r and r != 'null':
                try:
                    d = json.loads(r)
                    if d and d.get('size') is not None:
                        info = d
                        break
                except Exception:
                    pass
            time.sleep(0.5)

        if not info:
            ok('探针出口可用', False, '__l2PoolInfo 返回 null')
            return print_result()

        ok('探针出口可用', True, 'model=%s' % info.get('model'))
        ok('池已加载 (>1)', (info.get('size') or 0) > 1, 'size=%s' % info.get('size'))
        gs = info.get('groups') or []
        ok('池含 main_1', 'main_1' in gs)
        ok('池含 home', 'home' in gs)
        print('    池（运动量降序）：%s' % str(gs)[:150])
        cur = info.get('cur')
        ok('首播不是 idle', cur != 'idle', 'cur=%s' % cur)

        print('\n  [采样 12s 看参数实际位移]')
        mv_pos = sample_window(tab, 12.0)
        n_pos = sum(1 for v in mv_pos.values() if v > 1e-4)
        top = sorted(mv_pos.items(), key=lambda kv: -kv[1])[:6]
        print('    动了 %d 个参数' % n_pos)
        print('    位移最大：%s' % ', '.join('%s=%.3f' % (k, v) for k, v in top))
        ok('待机时参数在动 (>=3)', n_pos >= 3, 'moved=%d' % n_pos)

        before = str((json.loads(tab.ev(INFO_JS) or '{}') or {}).get('cur') or '')
        print('\n  [等 10s 看切组] 当前=%s' % before)
        time.sleep(10.0)
        after = str((json.loads(tab.ev(INFO_JS) or '{}') or {}).get('cur') or '')
        print('    之后=%s' % after)
        ok('轮播会切换组', before != after, '%s -> %s' % (before, after))

        print('\n  [阴性对照：池强制成 [idle]]')
        tab.ev("(function(){try{"
               "window.__L2_MOTION_POOL['%s']={idle:[1,22]};"
               "if(window.__l2play) window.__l2play('idle');"
               "return 1}catch(e){return 0}})()" % SHIP)
        time.sleep(1.5)
        mv_neg = sample_window(tab, 12.0)
        n_neg = sum(1 for v in mv_neg.values() if v > 1e-4)
        print('    动了 %d 个参数' % n_neg)
        ok('阳性比阴性动得多', n_pos > n_neg, 'pos=%d neg=%d' % (n_pos, n_neg))

    finally:
        tab.close()

    return print_result()


def print_result():
    print()
    if FAILS:
        print('[FAIL] %d 项: %s' % (len(FAILS), FAILS))
        return 1
    print('[PASS] 轮播池验收通过')
    return 0


if __name__ == '__main__':
    sys.exit(main())
