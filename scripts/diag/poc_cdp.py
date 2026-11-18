# -*- coding: utf-8 -*-
"""极简 CDP 页面对象：按**任意** URL 打开，不写死 `gallery_v2`。

为什么要单独写：`cdp_helper.open_page` 内部走 `gallery_ui_shots.Page`，
而那里的 tab 过滤器是

    m = [t for t in tabs if 'gallery_v2' in t.get('url', '') ...]

⇒ 任何非 gallery_v2 的页面（本 PoC）永远匹配不到，报 `no CDP tab`。
本模块把那一条改成「任意 http(s) tab 都接受」，其余（profile 隔离、
chrome_tree.launch 的 Job Object 兜底、禁缓存）全部沿用项目既有做法。
"""
import json
import os
import subprocess
import threading
import time
import urllib.request

ROOT = r"D:\azurlane-assetbundle-toolkit"
import sys  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import websocket  # noqa: E402
import chrome_tree  # noqa: E402
import paths as P  # noqa: E402

CHROME = P.CHROME


class PocPage:
    def __init__(self, port, profile, url, win=(1200, 900), gpu=True):
        flags = [CHROME, '--headless=new',
                 '--remote-debugging-port=%d' % port, '--remote-allow-origins=*',
                 '--user-data-dir=%s' % profile, '--no-first-run',
                 '--no-default-browser-check', '--disable-background-timer-throttling']
        if not gpu:
            flags += ['--enable-unsafe-swiftshader', '--use-angle=swiftshader']
        flags += ['--window-size=%d,%d' % (win[0], win[1]), url]
        self.proc = chrome_tree.launch(
            flags, profile=profile, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.profile = profile

        ws = None
        for _ in range(120):
            try:
                tabs = json.load(urllib.request.urlopen(
                    'http://127.0.0.1:%d/json' % port, timeout=3))
                cand = [t for t in tabs
                        if t.get('webSocketDebuggerUrl')
                        and str(t.get('url', '')).startswith(('http://', 'https://'))]
                if cand:
                    ws = cand[0]['webSocketDebuggerUrl']
                    break
            except Exception:
                pass
            time.sleep(0.5)
        if not ws:
            raise RuntimeError('no CDP tab for %s' % url)

        self.ws = websocket.create_connection(ws, timeout=180, max_size=None)
        self._id = 0
        self._lock = threading.Lock()
        self.cmd('Page.enable')
        self.cmd('Runtime.enable')
        try:
            self.cmd('Network.enable')
            self.cmd('Network.setCacheDisabled', {'cacheDisabled': True})
        except Exception:
            pass
        # headless=new 的页面可见性常被判成后台 ⇒ rAF 停摆（项目已记 §137 同族）
        try:
            self.cmd('Emulation.setFocusEmulationEnabled', {'enabled': True})
        except Exception:
            pass

    def cmd(self, method, params=None):
        with self._lock:
            self._id += 1
            mid = self._id
            self.ws.send(json.dumps({'id': mid, 'method': method,
                                     'params': params or {}}))
            while True:
                msg = json.loads(self.ws.recv())
                if msg.get('id') == mid:
                    if 'error' in msg:
                        raise RuntimeError('%s: %s' % (method, msg['error']))
                    return msg.get('result', {})

    def ev(self, expr, await_promise=False):
        r = self.cmd('Runtime.evaluate', {
            'expression': expr,
            'awaitPromise': await_promise,
            'returnByValue': True,
            'userGesture': True,
        })
        if 'exceptionDetails' in r:
            d = r['exceptionDetails']
            return 'ERR: %s' % (d.get('text') or d.get('exception', {}).get('description', ''))
        return r.get('result', {}).get('value')

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass
        try:
            chrome_tree.kill_tree(self.proc.pid, profile=self.profile)
        except Exception:
            pass


def open_poc_page(url, win=(1200, 900), tag='poc', tries=3, gpu=True):
    last = None
    for i in range(tries):
        port = 9510 + (os.getpid() + i * 7) % 380
        profile = os.path.join(ROOT, '.diag', 'chrome_%s_%d' % (tag, port))
        try:
            return PocPage(port, profile, url, win, gpu=gpu)
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.5)
    raise RuntimeError('PoC CDP 打开失败（重试 %d 次）: %s' % (tries, last))
