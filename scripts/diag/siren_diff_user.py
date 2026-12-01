#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""连接**用户自己打开的** Edge CDP 窗口（端口 9222），读 SIREN 差分面板。

## 关键区别（之前的根本错误）
之前用 cdp_helper.open_page 起的是**我们自己的无头浏览器**，
用户在自己的浏览器里操作，两个实例互不相干 —— 永远读不到用户的操作。

本脚本直接连用户通过 open_siren_cdp.bat 打开的窗口（CDP 9222），
读的就是用户正在看的那个页面。

## 用法
  1) 用户双击 open_siren_cdp.bat（打开带 CDP 的 Edge）
  2) 在该窗口里进入 ougen_8 / idle8 / 打开差分面板
  3) 运行本脚本，它列出 page 让用户确认，然后按回车开始采样
  4) 用户拖分屏线，脚本读面板文字
"""
import json
import os
import sys
import time
import urllib.request

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.stdout.reconfigure(encoding='utf-8')

CDP = 'http://127.0.0.1:9222'
OUT = os.path.join(ROOT, '.diag', 'siren_diff_user.json')
DURATION = int(os.environ.get('DIFF_SEC', '20'))

# 轻量 CDP over websocket（复用项目已有依赖）
try:
    import websocket
except ImportError:
    print('需要 websocket-client：py -3 -m pip install websocket-client')
    sys.exit(1)


def list_pages():
    with urllib.request.urlopen(CDP + '/json/list', timeout=5) as r:
        return json.load(r)


class Page:
    def __init__(self, ws_url):
        self.ws = websocket.create_connection(ws_url, timeout=10)
        self.i = 0

    def ev(self, expr):
        self.i += 1
        self.ws.send(json.dumps({'id': self.i, 'method': 'Runtime.evaluate',
                                 'params': {'expression': expr, 'returnByValue': True,
                                            'awaitPromise': False}}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get('id') == self.i:
                r = msg.get('result', {}).get('result', {})
                if r.get('subtype') == 'error':
                    return 'ERR ' + str(r.get('description', ''))[:120]
                return r.get('value')


DIFF_PANEL = r"""
(function(){
  var best=null,bs=-1;
  var els=document.querySelectorAll('div,span,section');
  for(var i=0;i<els.length;i++){
    var e=els[i], t=(e.textContent||'').trim();
    if(t.indexOf('差分')<0 || t.length>1500) continue;
    var score=(t.indexOf('Param')>=0||t.indexOf('→')>=0?100:0)-t.length/10;
    if(score>bs){bs=score;best=e;}
  }
  return best?(best.textContent||'').trim():'NO_PANEL';
})()
"""


def main():
    pages = list_pages()
    print('=== CDP 9222 上的页面 ===')
    for i, p in enumerate(pages):
        print('  [%d] %s  —  %s' % (i, p.get('title', '')[:60], p.get('url', '')[:80]))
    if not pages:
        print('没有页面。请先运行 open_siren_cdp.bat')
        return

    # 选 SIREN 页（5180）
    hits = [p for p in pages if '5180' in p.get('url', '')]
    if not hits:
        print('没找到 SIREN 页面（5180）。请在那个窗口里打开 SIREN。')
        return
    page = hits[0]
    print('\n连接:', page.get('title'), page.get('url')[:70])
    pg = Page(page['webSocketDebuggerUrl'])

    txt = pg.ev(DIFF_PANEL) or ''
    print('差分面板:', txt[:250].replace('\n', ' | '))
    if 'NO_PANEL' in txt or 'ERR' in txt:
        print('❌ 面板没找到 —— 请在该窗口里打开 HUD「调试信息」并切到 idle8')
        return

    print('\n' + '=' * 64)
    input('确认面板就绪后按回车 —— 立即开始采样 >>> ')
    print('=' * 64)
    print('★ 开始采样 %d 秒 —— 现在拖分屏线！' % DURATION)

    t0 = time.time()
    frames = []
    while time.time() - t0 < DURATION:
        t = pg.ev(DIFF_PANEL) or ''
        ts = round(time.time() - t0, 2)
        if not frames or t != frames[-1][1]:
            frames.append([ts, t])
        time.sleep(0.15)
    print('★ 采样结束，%d 次面板变化' % len(frames))

    import re
    p0 = set(re.findall(r'Param\w+', frames[0][1])) if frames else set()
    p1 = set()
    for _, t in frames:
        p1 |= set(re.findall(r'Param\w+', t))
    print('新增参数:', sorted(p1 - p0) if p1 - p0 else '（无）')

    print('\n=== 面板变化（前 12 条）===')
    for ts, t in frames[:12]:
        print('[%.2fs] %s' % (ts, t[:200].replace('\n', ' | ')))

    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump({'frames': frames, 'new': sorted(p1 - p0)}, f, ensure_ascii=False, indent=1)
    print('\n已写:', OUT)


if __name__ == '__main__':
    main()